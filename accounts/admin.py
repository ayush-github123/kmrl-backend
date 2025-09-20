"""
Django admin configuration for KMRL Accounts App
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from django.urls import reverse
from django.utils import timezone
from .models import (
    User, Department, Role, UserRole, UserSession, 
    UserPreferences, UserActivity
)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'code', 'parent_department', 'head_of_department',
        'employee_count', 'has_fitness_authority', 'can_approve_maintenance',
        'is_active', 'created_at'
    ]
    list_filter = ['has_fitness_authority', 'can_approve_maintenance', 'is_active', 'created_at']
    search_fields = ['name', 'code', 'description']
    ordering = ['name']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'code', 'description', 'parent_department', 'head_of_department')
        }),
        ('Contact Information', {
            'fields': ('contact_email', 'contact_phone')
        }),
        ('Permissions', {
            'fields': ('has_fitness_authority', 'can_approve_maintenance', 'priority_level')
        }),
        ('Status', {
            'fields': ('is_active', 'created_at', 'updated_at')
        }),
    )
    
    def employee_count(self, obj):
        return obj.employees.filter(is_active=True).count()
    employee_count.short_description = 'Active Employees'


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'code', 'role_type', 'department', 'user_count',
        'is_active', 'created_at'
    ]
    list_filter = ['role_type', 'department', 'is_active', 'created_at']
    search_fields = ['name', 'code', 'description']
    ordering = ['department', 'name']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'code', 'role_type', 'department', 'description')
        }),
        ('Induction Planning Permissions', {
            'fields': ('can_create_induction_plans', 'can_approve_induction_plans', 'can_override_decisions')
        }),
        ('Operational Permissions', {
            'fields': ('can_manage_maintenance', 'can_issue_certificates', 'can_manage_branding')
        }),
        ('System Permissions', {
            'fields': ('can_view_all_data', 'can_export_data', 'can_manage_users', 'can_configure_system')
        }),
        ('Status', {
            'fields': ('is_active', 'created_at', 'updated_at')
        }),
    )
    
    def user_count(self, obj):
        return obj.user_assignments.filter(
            is_active=True,
            valid_from__lte=timezone.now(),
            valid_until__gte=timezone.now()
        ).count()
    user_count.short_description = 'Active Users'


class UserRoleInline(admin.TabularInline):
    model = UserRole
    fk_name = 'user'
    extra = 0
    readonly_fields = ['created_at']
    fields = ['role', 'valid_from', 'valid_until', 'assigned_by', 'is_active', 'created_at']


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = [
        'employee_id', 'get_full_name', 'email', 'department',
        'designation', 'shift_type', 'is_active', 'is_staff',
        'account_status', 'last_login'
    ]
    list_filter = [
        'is_active', 'is_staff', 'is_superuser', 'department',
        'shift_type', 'must_change_password', 'created_at'
    ]
    search_fields = ['employee_id', 'email', 'first_name', 'last_name']
    ordering = ['first_name', 'last_name']
    readonly_fields = [
        'last_login', 'last_login_ip', 'password_changed_at',
        'failed_login_attempts', 'account_locked_until', 'created_at', 'updated_at'
    ]
    inlines = [UserRoleInline]
    
    fieldsets = (
        ('Authentication', {
            'fields': ('employee_id', 'email', 'password')
        }),
        ('Personal Information', {
            'fields': ('first_name', 'last_name', 'middle_name', 'phone_number', 'alternate_phone')
        }),
        ('Work Information', {
            'fields': ('department', 'supervisor', 'joining_date', 'designation', 'grade', 'shift_type')
        }),
        ('System Access', {
            'fields': (
                'is_active', 'is_staff', 'is_superuser', 'must_change_password',
                'last_login', 'last_login_ip', 'password_changed_at'
            )
        }),
        ('Account Security', {
            'fields': ('failed_login_attempts', 'account_locked_until')
        }),
        ('Notification Preferences', {
            'fields': (
                'receive_email_notifications', 'receive_sms_notifications',
                'receive_whatsapp_notifications', 'notification_categories'
            )
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )
    
    add_fieldsets = (
        ('Authentication', {
            'fields': ('employee_id', 'email', 'password1', 'password2')
        }),
        ('Personal Information', {
            'fields': ('first_name', 'last_name', 'middle_name', 'phone_number')
        }),
        ('Work Information', {
            'fields': ('department', 'supervisor', 'joining_date', 'designation', 'shift_type')
        }),
        ('Permissions', {
            'fields': ('is_staff', 'is_superuser')
        }),
    )
    
    def account_status(self, obj):
        if not obj.is_active:
            return format_html('<span style="color: red;">Inactive</span>')
        elif obj.is_account_locked:
            return format_html('<span style="color: orange;">Locked</span>')
        elif obj.must_change_password:
            return format_html('<span style="color: blue;">Must Change Password</span>')
        else:
            return format_html('<span style="color: green;">Active</span>')
    account_status.short_description = 'Account Status'
    
    def get_full_name(self, obj):
        return obj.get_full_name()
    get_full_name.short_description = 'Full Name'
    
    actions = ['unlock_accounts', 'force_password_reset', 'deactivate_users']
    
    def unlock_accounts(self, request, queryset):
        count = 0
        for user in queryset:
            if user.is_account_locked:
                user.unlock_account()
                count += 1
        self.message_user(request, f'Unlocked {count} accounts.')
    unlock_accounts.short_description = 'Unlock selected accounts'
    
    def force_password_reset(self, request, queryset):
        count = queryset.update(must_change_password=True)
        self.message_user(request, f'Forced password reset for {count} users.')
    force_password_reset.short_description = 'Force password reset for selected users'
    
    def deactivate_users(self, request, queryset):
        count = queryset.update(is_active=False)
        self.message_user(request, f'Deactivated {count} users.')
    deactivate_users.short_description = 'Deactivate selected users'


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = [
        'user', 'role', 'valid_from', 'valid_until', 'assigned_by',
        'is_currently_valid', 'is_active', 'created_at'
    ]
    list_filter = ['role', 'is_active', 'valid_from', 'valid_until']
    search_fields = ['user__first_name', 'user__last_name', 'user__employee_id', 'role__name']
    ordering = ['-valid_from']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Role Assignment', {
            'fields': ('user', 'role', 'assigned_by')
        }),
        ('Validity Period', {
            'fields': ('valid_from', 'valid_until')
        }),
        ('Details', {
            'fields': ('assignment_reason', 'is_active')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )
    
    def is_currently_valid(self, obj):
        if obj.is_currently_valid:
            return format_html('<span style="color: green;">✓ Valid</span>')
        else:
            return format_html('<span style="color: red;">✗ Invalid</span>')
    is_currently_valid.short_description = 'Currently Valid'


@admin.register(UserSession)
class UserSessionAdmin(admin.ModelAdmin):
    list_display = [
        'user', 'ip_address', 'location', 'login_time',
        'logout_time', 'session_duration', 'is_active'
    ]
    list_filter = ['is_active', 'login_time', 'logout_time']
    search_fields = ['user__first_name', 'user__last_name', 'user__employee_id', 'ip_address']
    ordering = ['-login_time']
    readonly_fields = ['session_duration', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Session Information', {
            'fields': ('user', 'session_key', 'is_active')
        }),
        ('Access Details', {
            'fields': ('ip_address', 'location', 'user_agent')
        }),
        ('Timing', {
            'fields': ('login_time', 'logout_time', 'session_duration')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )
    
    def session_duration(self, obj):
        duration = obj.duration
        hours, remainder = divmod(int(duration.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    session_duration.short_description = 'Duration'


@admin.register(UserPreferences)
class UserPreferencesAdmin(admin.ModelAdmin):
    list_display = [
        'user', 'theme', 'language', 'timezone',
        'default_dashboard', 'dashboard_refresh_interval'
    ]
    list_filter = ['theme', 'language', 'timezone']
    search_fields = ['user__first_name', 'user__last_name', 'user__employee_id']
    ordering = ['user__first_name', 'user__last_name']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('User', {
            'fields': ('user',)
        }),
        ('Dashboard Preferences', {
            'fields': ('default_dashboard', 'dashboard_refresh_interval', 'show_quick_stats')
        }),
        ('Display Preferences', {
            'fields': ('theme', 'language', 'timezone', 'date_format', 'time_format')
        }),
        ('Operational Preferences', {
            'fields': ('default_depot', 'favorite_trainsets', 'quick_filters')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(UserActivity)
class UserActivityAdmin(admin.ModelAdmin):
    list_display = [
        'user', 'activity_type', 'activity_description',
        'affected_object_type', 'ip_address', 'created_at'
    ]
    list_filter = ['activity_type', 'affected_object_type', 'created_at']
    search_fields = [
        'user__first_name', 'user__last_name', 'user__employee_id',
        'activity_description', 'affected_object_id'
    ]
    ordering = ['-created_at']
    readonly_fields = ['created_at']
    
    fieldsets = (
        ('Activity Information', {
            'fields': ('user', 'activity_type', 'activity_description')
        }),
        ('Affected Object', {
            'fields': ('affected_object_type', 'affected_object_id')
        }),
        ('Access Information', {
            'fields': ('ip_address', 'user_agent')
        }),
        ('Additional Data', {
            'fields': ('additional_data',)
        }),
        ('Timestamp', {
            'fields': ('created_at',)
        }),
    )
    
    def has_add_permission(self, request):
        return False  # Don't allow manual creation of activity logs
    
    def has_change_permission(self, request, obj=None):
        return False  # Don't allow editing of activity logs
    
    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser  # Only superusers can delete activity logs


# Admin site customization
admin.site.site_header = "KMRL Train Induction System Administration"
admin.site.site_title = "KMRL Admin"
admin.site.index_title = "System Administration"