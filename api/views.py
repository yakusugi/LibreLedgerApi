import os
import requests as http_requests
from decouple import config
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from .models import Group, GroupMember, Purchase
from .auth import GroupTokenAuthentication
from .serializers import (
    RegisterGroupSerializer,
    AddMemberSerializer,
    VerifyPurchaseSerializer,
    GroupMemberSerializer,
)

PACKAGE_NAME = 'com.libreledger'

SKU_SEAT_MAP = {
    'seats_add_3': 3,
    'seats_add_10': 10,
    'seats_add_25': 25,
}


# ── Group Registration ────────────────────────────────────────────────────────

class RegisterGroupView(APIView):
    """
    POST /api/groups/register
    No auth required — called when admin creates a new group.
    Idempotent: returns existing token if group already registered.
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterGroupSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)

        data = serializer.validated_data
        group_id = data['groupId']
        group_name = data['groupName']
        admin_uid = data['adminUid']
        admin_username = data['adminUsername']

        group, created = Group.objects.get_or_create(
            group_id=group_id,
            defaults={
                'group_name': group_name,
                'group_token': Group.generate_token(),
                'total_seats': 3,
            }
        )

        # Register admin as the first member
        if created:
            GroupMember.objects.get_or_create(
                group=group,
                uid=admin_uid,
                defaults={'username': admin_username, 'role': 'ADMIN'}
            )

        return Response({
            'groupId': group.group_id,
            'groupToken': group.group_token,
            'totalSeats': group.total_seats,
            'isPremium': group.is_premium,
            'created': created,
        }, status=201 if created else 200)


# ── Seats ─────────────────────────────────────────────────────────────────────

class GroupSeatsView(APIView):
    """GET /api/groups/{group_id}/seats"""
    authentication_classes = [GroupTokenAuthentication]

    def get(self, request, group_id):
        group = request.user
        if group.group_id != group_id:
            return Response({'error': 'Forbidden'}, status=403)

        used = group.members.count()
        return Response({
            'groupId': group.group_id,
            'totalSeats': group.total_seats,
            'usedSeats': used,
            'availableSeats': max(0, group.total_seats - used),
            'isPremium': group.is_premium,
        })


# ── Members ───────────────────────────────────────────────────────────────────

class GroupMembersView(APIView):
    """
    GET  /api/groups/{group_id}/members  — list all members with public keys
    POST /api/groups/{group_id}/members  — add or update a member (QR join flow)
    """
    authentication_classes = [GroupTokenAuthentication]

    # FIX: GET was missing entirely. The QR join flow requires other members
    # to fetch the newly joined member's public key for E2E encryption.
    # Without this endpoint there was no way to retrieve the member list
    # or their public keys after joining.
    def get(self, request, group_id):
        group = request.user
        if group.group_id != group_id:
            return Response({'error': 'Forbidden'}, status=403)

        members = group.members.all().order_by('added_at')
        serializer = GroupMemberSerializer(members, many=True)
        return Response({
            'groupId': group.group_id,
            'members': serializer.data,
            'usedSeats': members.count(),
            'totalSeats': group.total_seats,
        })

    def post(self, request, group_id):
        group = request.user
        if group.group_id != group_id:
            return Response({'error': 'Forbidden'}, status=403)

        serializer = AddMemberSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)

        data = serializer.validated_data
        uid = data['uid']
        username = data['username']
        role = data['role'].upper()
        device_id = data.get('deviceId')
        # FIX: publicKey was not extracted from the validated data.
        # It was accepted by the serializer (after that fix) but never
        # passed through to the database write below.
        public_key = data.get('publicKey')

        existing = group.members.filter(uid=uid).first()
        current_count = group.members.count()

        # Seat check — only for genuinely new members
        if not existing and current_count >= group.total_seats:
            return Response({
                'error': 'seat_limit_reached',
                'message': (
                    f'Seat limit reached ({current_count}/{group.total_seats}). '
                    f'Purchase more seats to add members.'
                ),
                'totalSeats': group.total_seats,
                'usedSeats': current_count,
            }, status=402)

        member, created = GroupMember.objects.update_or_create(
            group=group,
            uid=uid,
            defaults={
                'username': username,
                'role': role,
                'device_id': device_id,
                # FIX: public_key was never included in the defaults dict.
                # This was the root cause of QR code joining appearing to
                # succeed (HTTP 201) while silently discarding the public key,
                # breaking E2E encryption for all subsequent transactions.
                'public_key': public_key,
            }
        )

        return Response({
            'uid': member.uid,
            'username': member.username,
            'role': member.role,
            'publicKey': member.public_key,
            'created': created,
            'usedSeats': group.members.count(),
            'totalSeats': group.total_seats,
        }, status=201 if created else 200)


class GroupMemberDetailView(APIView):
    """DELETE /api/groups/{group_id}/members/{uid}"""
    authentication_classes = [GroupTokenAuthentication]

    def delete(self, request, group_id, uid):
        group = request.user
        if group.group_id != group_id:
            return Response({'error': 'Forbidden'}, status=403)

        deleted, _ = group.members.filter(uid=uid).delete()
        if deleted == 0:
            return Response({'error': 'Member not found'}, status=404)

        return Response({
            'deleted': True,
            'uid': uid,
            'usedSeats': group.members.count(),
            'totalSeats': group.total_seats,
        })


# ── Purchase Verification ─────────────────────────────────────────────────────

class VerifyPurchaseView(APIView):
    """POST /api/purchases/verify"""
    authentication_classes = [GroupTokenAuthentication]

    def post(self, request):
        group = request.user

        serializer = VerifyPurchaseSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)

        data = serializer.validated_data
        purchase_token = data['purchaseToken']
        sku = data['sku']

        # Reject duplicate tokens
        if Purchase.objects.filter(purchase_token=purchase_token).exists():
            return Response({'error': 'Purchase already applied'}, status=409)

        # Verify with Google Play
        if not _verify_play_purchase(purchase_token, sku):
            return Response({'error': 'Google Play verification failed'}, status=400)

        seats_to_add = SKU_SEAT_MAP.get(sku, 0)
        is_premium_upgrade = (sku == 'pro_upgrade_lifetime')

        Purchase.objects.create(
            group=group,
            purchase_token=purchase_token,
            sku=sku,
            seats_added=seats_to_add,
            is_premium_upgrade=is_premium_upgrade,
        )

        if seats_to_add > 0:
            group.total_seats += seats_to_add
            group.save(update_fields=['total_seats', 'updated_at'])

        if is_premium_upgrade:
            group.is_premium = True
            group.save(update_fields=['is_premium', 'updated_at'])

        return Response({
            'verified': True,
            'sku': sku,
            'seatsAdded': seats_to_add,
            'isPremium': group.is_premium,
            'totalSeats': group.total_seats,
        })


# ── Delete Group (Factory Reset) ─────────────────────────────────────────────

class DeleteGroupView(APIView):
    """DELETE /api/groups/{group_id}/  — soft delete"""
    authentication_classes = [GroupTokenAuthentication]

    def delete(self, request, group_id):
        group = request.user
        if group.group_id != group_id:
            return Response({'error': 'Forbidden'}, status=403)
        group.is_deleted = True
        group.deleted_at = timezone.now()
        group.save(update_fields=['is_deleted', 'deleted_at', 'updated_at'])
        return Response(status=204)


# ── Internal helpers ──────────────────────────────────────────────────────────

def _verify_play_purchase(purchase_token: str, sku: str) -> bool:
    """Verify a Google Play purchase via the Android Publisher API."""

    skip = config('SKIP_PLAY_VERIFY', default='0') == '1'
    if skip:
        return True  # Dev mode only — never enable in production

    sa_path = config('GOOGLE_SERVICE_ACCOUNT_JSON', default='')
    if not sa_path or not os.path.exists(sa_path):
        return False

    try:
        from google.oauth2 import service_account
        from google.auth.transport.requests import Request as GoogleRequest

        credentials = service_account.Credentials.from_service_account_file(
            sa_path,
            scopes=['https://www.googleapis.com/auth/androidpublisher']
        )
        credentials.refresh(GoogleRequest())

        url = (
            f'https://androidpublisher.googleapis.com/androidpublisher/v3/'
            f'applications/{PACKAGE_NAME}/purchases/products/{sku}/tokens/{purchase_token}'
        )
        resp = http_requests.get(
            url,
            headers={'Authorization': f'Bearer {credentials.token}'},
            timeout=10
        )
        data = resp.json()
        # purchaseState 0 = purchased and valid
        return data.get('purchaseState') == 0

    except Exception:
        return False
