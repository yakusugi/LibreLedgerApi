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


class VerifyPurchaseSerializer(serializers.Serializer):
    purchaseToken = serializers.CharField(max_length=512)
    sku = serializers.ChoiceField(choices=[
        'seats_add_3',
        'seats_add_10',
        'seats_add_25',
        'pro_upgrade_lifetime',
    ])


class GroupMemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = GroupMember
        fields = ['uid', 'username', 'role', 'device_id', 'added_at']
