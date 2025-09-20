"""
User Management Models for KMRL Train Induction System
Handles multi-departmental access control and user management
"""
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.db import models
from django.utils import timezone
from django.core.validators import RegexValidator
from common.models import BaseModel, StatusMixin, AuditMixin
import uuid

class UserManager(BaseUserManager):
    """
    Custom user manager for KMRL users
    """
    def create_user(self, email, employee_id, password=None, **extra_fields):
        if not email:
            raise ValueError('Users must have an email address')
        if not employee_id:
            raise ValueError('Users must have an employee ID')
        email = self.normalize_email(email)
        user = self.model(
            email=email,
            employee_id=employee_id,
            **extra_fields
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, employee_id, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True')

        return self.create_user(email, employee_id, password, **extra_fields)

class Department(BaseModel):
    """
    KMRL Departments (Rolling-Stock, Signalling, Telecom, Operations, etc.)
    """
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=10, unique=True)
    description = models.TextField(blank=True)
    head_of_department = models.ForeignKey(
        'User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='departments_headed'
    )
    parent_department = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='sub_departments'
    )
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=15, blank=True)
    
    # Operational settings
    has_fitness_authority = models.BooleanField(
        default=False,
        help_text="Can issue fitness certificates"
    )
    can_approve_maintenance = models.BooleanField(
        default=False,
        help_text="Can approve maintenance activities"
    )
    priority_level = models.IntegerField(
        default=1,
        help_text="Department priority for decision making"
    )

    class Meta:
        db_table = 'departments'
        verbose_name = 'Department'
        verbose_name_plural = 'Departments'
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"

    @property
    def full_name(self):
        """Get full department name including parent"""
        if self.parent_department:
            return f"{self.parent_department.name} - {self.name}"
        return self.name

class Role(BaseModel):
    """
    User roles within the system
    """
    class RoleType(models.TextChoices):
        SUPERVISOR = 'SUPERVISOR', 'Supervisor'
        OPERATOR = 'OPERATOR', 'Operator'
        MAINTENANCE_STAFF = 'MAINTENANCE', 'Maintenance Staff'
        INSPECTOR = 'INSPECTOR', 'Inspector'
        ADMIN = 'ADMIN', 'System Administrator'
        VIEWER = 'VIEWER', 'Viewer (Read-only)'
        PLANNER = 'PLANNER', 'Operations Planner'
        APPROVER = 'APPROVER', 'Approver'

    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    role_type = models.CharField(
        max_length=20,
        choices=RoleType.choices
    )
    description = models.TextField(blank=True)
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name='roles',
        null=True,
        blank=True
    )
    
    # Permissions
    can_create_induction_plans = models.BooleanField(default=False)
    can_approve_induction_plans = models.BooleanField(default=False)
    can_override_decisions = models.BooleanField(default=False)
    can_manage_maintenance = models.BooleanField(default=False)
    can_issue_certificates = models.BooleanField(default=False)
    can_manage_branding = models.BooleanField(default=False)
    can_view_all_data = models.BooleanField(default=False)
    can_export_data = models.BooleanField(default=False)
    can_manage_users = models.BooleanField(default=False)
    can_configure_system = models.BooleanField(default=False)

    class Meta:
        db_table = 'roles'
        verbose_name = 'Role'
        verbose_name_plural = 'Roles'
        ordering = ['department', 'name']

    def __str__(self):
        dept_str = f" ({self.department.code})" if self.department else ""
        return f"{self.name}{dept_str}"

class User(AbstractBaseUser, PermissionsMixin, BaseModel, StatusMixin, AuditMixin):
    """
    Custom user model for KMRL staff
    """
    class ShiftType(models.TextChoices):
        DAY = 'DAY', 'Day Shift'
        NIGHT = 'NIGHT', 'Night Shift'
        ROTATING = 'ROTATING', 'Rotating Shift'
        ON_CALL = 'ON_CALL', 'On Call'

    # Basic Information
    employee_id = models.CharField(
        max_length=20,
        unique=True,
        validators=[RegexValidator(r'^[A-Z0-9]+$', 'Employee ID must be alphanumeric')]
    )
    email = models.EmailField(unique=True)
    
    # Personal Information
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    phone_number = models.CharField(
        max_length=15,
        validators=[RegexValidator(r'^\+?1?\d{9,15}$', 'Invalid phone number')]
    )
    alternate_phone = models.CharField(max_length=15, blank=True)
    
    # Work Information
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='employees',
        null=True,
        blank=True
    )
    roles = models.ManyToManyField(
        Role,
        through='UserRole',
        through_fields=('user', 'role'),
        related_name='users'
    )
    supervisor = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subordinates'
    )
    
    # Employment Details
    joining_date = models.DateField(null=True, blank=True)
    designation = models.CharField(max_length=100, null=True, blank=True)
    grade = models.CharField(max_length=20,null=True, blank=True)
    shift_type = models.CharField(
        max_length=20,
        choices=ShiftType.choices,
        default=ShiftType.DAY,
        null=True, 
        blank=True
    )
    
    # System Access
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    failed_login_attempts = models.PositiveIntegerField(default=0)
    account_locked_until = models.DateTimeField(null=True, blank=True)
    password_changed_at = models.DateTimeField(auto_now_add=True)
    must_change_password = models.BooleanField(default=True)
    
    # Notification Preferences
    receive_email_notifications = models.BooleanField(default=True)
    receive_sms_notifications = models.BooleanField(default=True)
    receive_whatsapp_notifications = models.BooleanField(default=False)
    notification_categories = models.JSONField(
        default=list,
        blank=True,
        help_text="List of notification categories user wants to receive"
    )

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['employee_id', 'first_name', 'last_name']

    class Meta:
        db_table = 'users'
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['first_name', 'last_name']
        indexes = [
            models.Index(fields=['employee_id']),
            models.Index(fields=['department']),
            models.Index(fields=['is_active']),
        ]

    # Fix E304: Add related_name to avoid clashes with Django's auth.User
    groups = models.ManyToManyField(
        'auth.Group',
        verbose_name='groups',
        blank=True,
        help_text='The groups this user belongs to.',
        related_name='kmrl_users'
    )
    
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        verbose_name='user permissions',
        blank=True,
        help_text='Specific permissions for this user.',
        related_name='kmrl_users'
    )

    def __str__(self):
        return f"{self.get_full_name()} ({self.employee_id})"

    def get_full_name(self):
        """Return full name"""
        middle = f" {self.middle_name}" if self.middle_name else ""
        return f"{self.first_name}{middle} {self.last_name}"

    def get_short_name(self):
        """Return short name"""
        return self.first_name

    @property
    def is_account_locked(self):
        """Check if account is locked"""
        if self.account_locked_until:
            return timezone.now() < self.account_locked_until
        return False

    def lock_account(self, duration_minutes=30):
        """Lock account for specified duration"""
        self.account_locked_until = timezone.now() + timezone.timedelta(minutes=duration_minutes)
        self.save(update_fields=['account_locked_until'])

    def unlock_account(self):
        """Unlock account"""
        self.account_locked_until = None
        self.failed_login_attempts = 0
        self.save(update_fields=['account_locked_until', 'failed_login_attempts'])

    def record_failed_login(self):
        """Record failed login attempt"""
        self.failed_login_attempts += 1
        if self.failed_login_attempts >= 5:
            self.lock_account(30)  # Lock for 30 minutes after 5 failed attempts
        self.save(update_fields=['failed_login_attempts'])

    def reset_failed_logins(self):
        """Reset failed login counter"""
        self.failed_login_attempts = 0
        self.save(update_fields=['failed_login_attempts'])

    def has_role(self, role_code):
        """Check if user has specific role"""
        return self.user_roles.filter(role__code=role_code, is_active=True).exists()

    def has_permission_for_department(self, department_code):
        """Check if user has permission for specific department"""
        return (
            self.department.code == department_code or
            self.user_roles.filter(
                role__department__code=department_code,
                is_active=True
            ).exists()
        )

    def get_active_roles(self):
        """Get all active roles for user"""
        now = timezone.now()
        return self.roles.filter(
            user_assignments__user=self,
            user_assignments__is_active=True,
            user_assignments__valid_from__lte=now,
            user_assignments__valid_until__gte=now
        )


class UserRole(BaseModel, StatusMixin):
    """
    Through model for User-Role relationship with validity periods
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='user_roles'
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
        related_name='user_assignments'
    )
    valid_from = models.DateTimeField(default=timezone.now)
    valid_until = models.DateTimeField()
    assigned_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='role_assignments_made'
    )
    assignment_reason = models.TextField(blank=True)

    class Meta:
        db_table = 'user_roles'
        verbose_name = 'User Role Assignment'
        verbose_name_plural = 'User Role Assignments'
        unique_together = [['user', 'role', 'valid_from']]
        ordering = ['-valid_from']

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.role.name}"

    @property
    def is_currently_valid(self):
        """Check if role assignment is currently valid"""
        now = timezone.now()
        return self.valid_from <= now <= self.valid_until and self.is_active

class UserSession(BaseModel):
    """
    Track user sessions for security auditing
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='sessions'
    )
    session_key = models.CharField(max_length=40, unique=True)
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField()
    login_time = models.DateTimeField(auto_now_add=True)
    logout_time = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    location = models.CharField(max_length=100, blank=True)  # Derived from IP
    expires_at = models.DateTimeField(null=True, blank=True)

    
    class Meta:
        db_table = 'user_sessions'
        verbose_name = 'User Session'
        verbose_name_plural = 'User Sessions'
        ordering = ['-login_time']

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.login_time}"

    @property
    def duration(self):
        """Get session duration"""
        end_time = self.logout_time or timezone.now()
        return end_time - self.login_time

class UserPreferences(BaseModel):
    """
    User preferences and settings
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='preferences'
    )
    
    # Dashboard Preferences
    default_dashboard = models.CharField(max_length=50, default='main')
    dashboard_refresh_interval = models.PositiveIntegerField(default=30)  # seconds
    show_quick_stats = models.BooleanField(default=True)
    
    # Display Preferences
    theme = models.CharField(
        max_length=20,
        choices=[('light', 'Light'), ('dark', 'Dark'), ('auto', 'Auto')],
        default='light'
    )
    language = models.CharField(max_length=10, default='en')
    timezone = models.CharField(max_length=50, default='Asia/Kolkata')
    date_format = models.CharField(max_length=20, default='DD/MM/YYYY')
    time_format = models.CharField(max_length=10, default='24h')
    
    # Operational Preferences
    # default_depot = models.ForeignKey(
    #     'depot_management.Depot',
    #     on_delete=models.SET_NULL,
    #     null=True,
    #     blank=True
    # )
    default_depot_id = models.CharField(max_length=50, blank=True, null=True, help_text="Depot identifier when depot_management app is available")
    favorite_trainsets = models.JSONField(default=list, blank=True)
    quick_filters = models.JSONField(default=dict, blank=True)
    
    class Meta:
        db_table = 'user_preferences'
        verbose_name = 'User Preferences'
        verbose_name_plural = 'User Preferences'

    def __str__(self):
        return f"{self.user.get_full_name()} Preferences"

class UserActivity(BaseModel):
    """
    Track user activities for audit and analytics
    """
    class ActivityType(models.TextChoices):
        LOGIN = 'LOGIN', 'User Login'
        LOGOUT = 'LOGOUT', 'User Logout'
        CREATE = 'CREATE', 'Create Record'
        UPDATE = 'UPDATE', 'Update Record'
        DELETE = 'DELETE', 'Delete Record'
        VIEW = 'VIEW', 'View Record'
        EXPORT = 'EXPORT', 'Export Data'
        APPROVE = 'APPROVE', 'Approve Action'
        REJECT = 'REJECT', 'Reject Action'
        OVERRIDE = 'OVERRIDE', 'Override Decision'

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='activities'
    )
    activity_type = models.CharField(
        max_length=20,
        choices=ActivityType.choices
    )
    activity_description = models.TextField()
    affected_object_type = models.CharField(max_length=100, blank=True)
    affected_object_id = models.CharField(max_length=100, blank=True)
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField(blank=True)
    additional_data = models.JSONField(default=dict, blank=True)
    
    class Meta:
        db_table = 'user_activities'
        verbose_name = 'User Activity'
        verbose_name_plural = 'User Activities'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'activity_type']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.activity_type} - {self.created_at}"
