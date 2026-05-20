import secrets
from django.db import models


class Group(models.Model):
    group_id = models.CharField(max_length=100, unique=True, db_index=True)
    group_name = models.CharField(max_length=255)
    group_token = models.CharField(max_length=128, unique=True)
    total_seats = models.IntegerField(default=3)
    is_premium = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Required for DRF's IsAuthenticated permission check
    is_authenticated = True

    class Meta:
        db_table = 'groups'

    def __str__(self):
        return f"{self.group_name} ({self.group_id})"

    @staticmethod
    def generate_token():
        return secrets.token_hex(32)  # 64-char hex string


class GroupMember(models.Model):
    ROLE_CHOICES = [
        ('ADMIN', 'Admin'),
        ('MANAGER', 'Manager'),
        ('CONTRIBUTOR', 'Contributor'),
    ]

    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='members')
    uid = models.CharField(max_length=100, db_index=True)
    username = models.CharField(max_length=255)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='CONTRIBUTOR')
    device_id = models.CharField(max_length=255, blank=True, null=True)
    # FIX: public_key was added in migration 0004 but was missing from the model.
    # Without this field the Android app's publicKey sent during QR join is silently
    # dropped and other members can never retrieve it for E2E encryption.
    public_key = models.TextField(blank=True, null=True)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'group_members'
        unique_together = ('group', 'uid')

    def __str__(self):
        return f"{self.username} ({self.role}) in {self.group.group_id}"


class Purchase(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='purchases')
    purchase_token = models.CharField(max_length=512, unique=True)
    sku = models.CharField(max_length=100)
    seats_added = models.IntegerField(default=0)
    is_premium_upgrade = models.BooleanField(default=False)
    verified_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'purchases'

    def __str__(self):
        return f"{self.sku} for {self.group.group_id}"
