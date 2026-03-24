from django.contrib import admin
from django.urls import path
from django.shortcuts import render, redirect
from django.contrib import messages
from django.utils.html import format_html
from .models import Group, GroupMember, Purchase


# ── Group ─────────────────────────────────────────────────────────────────────

@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = [
        'group_id', 'group_name', 'premium_badge', 'deleted_badge',
        'total_seats', 'used_seats_display', 'created_at', 'deleted_at',
    ]
    search_fields = ['group_id', 'group_name']
    readonly_fields = ['group_token', 'created_at', 'updated_at']
    list_filter = ['is_premium', 'is_deleted']
    ordering = ['-created_at']
    actions = ['grant_premium', 'revoke_premium', 'mark_deleted', 'restore_group']

    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path('factory-reset/', self.admin_site.admin_view(self.factory_reset_view), name='api_factory_reset'),
        ]
        return custom + urls

    def factory_reset_view(self, request):
        if not request.user.is_superuser:
            messages.error(request, 'Only superusers can perform a factory reset.')
            return redirect('admin:index')

        if request.method == 'POST' and request.POST.get('confirm') == 'RESET':
            Purchase.objects.all().delete()
            GroupMember.objects.all().delete()
            Group.objects.all().delete()
            messages.success(request, 'Factory reset complete. All data has been deleted.')
            return redirect('admin:index')

        return render(request, 'admin/factory_reset.html', {
            'title': 'Factory Reset',
            'opts': Group._meta,
        })

    @admin.display(description='Premium', boolean=False)
    def premium_badge(self, obj):
        if obj.is_premium:
            return format_html('<span style="color:#28a745;font-weight:bold;">✔ Premium</span>')
        return format_html('<span style="color:#6c757d;">Free</span>')

    @admin.display(description='Used seats')
    def used_seats_display(self, obj):
        used = obj.members.count()
        return f'{used} / {obj.total_seats}'

    @admin.action(description='Grant Premium to selected groups')
    def grant_premium(self, request, queryset):
        updated = queryset.update(is_premium=True)
        self.message_user(request, f'{updated} group(s) marked as Premium.')

    @admin.action(description='Revoke Premium from selected groups')
    def revoke_premium(self, request, queryset):
        updated = queryset.update(is_premium=False)
        self.message_user(request, f'{updated} group(s) reverted to Free.')

    @admin.display(description='Deleted')
    def deleted_badge(self, obj):
        if obj.is_deleted:
            return format_html('<span style="color:#ba2121;font-weight:bold;">✖ Deleted</span>')
        return format_html('<span style="color:#6c757d;">—</span>')

    @admin.action(description='Mark selected groups as deleted')
    def mark_deleted(self, request, queryset):
        from django.utils import timezone
        updated = queryset.update(is_deleted=True, deleted_at=timezone.now())
        self.message_user(request, f'{updated} group(s) marked as deleted.')

    @admin.action(description='Restore selected groups')
    def restore_group(self, request, queryset):
        updated = queryset.update(is_deleted=False, deleted_at=None)
        self.message_user(request, f'{updated} group(s) restored.')


# ── GroupMember ───────────────────────────────────────────────────────────────

@admin.register(GroupMember)
class GroupMemberAdmin(admin.ModelAdmin):
    list_display = ['username', 'role_badge', 'group', 'uid', 'added_at']
    list_filter = ['role']
    search_fields = ['username', 'uid', 'group__group_id']
    ordering = ['-added_at']
    readonly_fields = ['added_at']

    @admin.display(description='Role')
    def role_badge(self, obj):
        colors = {'ADMIN': '#dc3545', 'MANAGER': '#fd7e14', 'CONTRIBUTOR': '#0d6efd'}
        color = colors.get(obj.role, '#6c757d')
        return format_html(
            '<span style="color:{};font-weight:bold;">{}</span>', color, obj.role
        )


# ── Purchase ──────────────────────────────────────────────────────────────────

@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ['group', 'sku_badge', 'seats_added', 'is_premium_upgrade', 'verified_at']
    list_filter = ['sku', 'is_premium_upgrade']
    search_fields = ['group__group_id', 'purchase_token']
    readonly_fields = ['purchase_token', 'verified_at']
    ordering = ['-verified_at']

    @admin.display(description='SKU')
    def sku_badge(self, obj):
        labels = {
            'pro_upgrade_lifetime': ('Pro Lifetime', '#28a745'),
            'seats_add_3':  ('+3 Seats', '#17a2b8'),
            'seats_add_10': ('+10 Seats', '#007bff'),
            'seats_add_25': ('+25 Seats', '#6610f2'),
        }
        label, color = labels.get(obj.sku, (obj.sku, '#6c757d'))
        return format_html('<span style="color:{};font-weight:bold;">{}</span>', color, label)
