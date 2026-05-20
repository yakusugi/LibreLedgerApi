from rest_framework import serializers
from .models import Group, GroupMember


class RegisterGroupSerializer(serializers.Serializer):
    groupId = serializers.CharField(max_length=100)
    groupName = serializers.CharField(max_length=255, required=False, default='My Business')
    adminUid = serializers.CharField(max_length=100)
    adminUsername = serializers.CharField(max_length=255, required=False, default='Admin')


class AddMemberSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=100)
    username = serializers.CharField(max_length=255)
    role = serializers.ChoiceField(
        choices=['ADMIN', 'MANAGER', 'CONTRIBUTOR'],
        default='CONTRIBUTOR'
    )
    deviceId = serializers.CharField(max_length=255, required=False, allow_blank=True)
    # FIX: publicKey was missing from this serializer. The Android app sends it
    # during QR code joining for E2E encryption but it was silently dropped.
    publicKey = serializers.CharField(required=False, allow_blank=True, allow_null=True)


class VerifyPurchaseSerializer(serializers.Serializer):
    purchaseToken = serializers.CharField(max_length=512)
    sku = serializers.ChoiceField(choices=[
        'seats_add_3',
        'seats_add_10',
        'seats_add_25',
        'pro_upgrade_lifetime',
    ])


class GroupMemberSerializer(serializers.ModelSerializer):
    # FIX: public_key was missing from the serializer response fields.
    # Without it, other group members could never retrieve a newly joined
    # member's public key after they joined via QR code.
    class Meta:
        model = GroupMember
        fields = ['uid', 'username', 'role', 'device_id', 'public_key', 'added_at']
