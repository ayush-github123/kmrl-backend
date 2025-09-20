"""
Serializers for KMRL Accounts App
"""

from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from .models import (
    User, Department, Role, UserRole, UserSession, 
    UserPreferences, UserActivity
)


class DepartmentSerializer(serializers.ModelSerializer):
    """Serializer for Department model"""
    
    head_of_department_name = serializers.CharField(
        source='head_of_department.get_full_name',
        read_only=True
    )
    employee_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Department
        fields = [
            'id', 'name', 'code', 'description', 'head_of_department',
            'head_of_department_name', 'parent_department', 'contact_email',
            'contact_phone', 'has_fitness_authority', 'can_approve_maintenance',
            'priority_level', 'employee_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_employee_count(self, obj):
        """Get count of employees in department"""
        return obj.employees.filter(is_active=True).count()


class RoleSerializer(serializers.ModelSerializer):
    """Serializer for Role model"""
    
    department_name = serializers.CharField(
        source='department.name',
        read_only=True
    )
    user_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Role
        fields = [
            'id', 'name', 'code', 'role_type', 'description', 'department',
            'department_name', 'can_create_induction_plans', 'can_approve_induction_plans',
            'can_override_decisions', 'can_manage_maintenance', 'can_issue_certificates',
            'can_manage_branding', 'can_view_all_data', 'can_export_data',
            'can_manage_users', 'can_configure_system', 'user_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_user_count(self, obj):
        """Get count of users with this role"""
        return obj.user_assignments.filter(
            is_active=True,
            valid_from__lte=timezone.now(),
            valid_until__gte=timezone.now()
        ).count()


class UserRoleSerializer(serializers.ModelSerializer):
    """Serializer for UserRole model"""
    
    role_name = serializers.CharField(source='role.name', read_only=True)
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    assigned_by_name = serializers.CharField(source='assigned_by.get_full_name', read_only=True)
    
    class Meta:
        model = UserRole
        fields = [
            'id', 'user', 'user_name', 'role', 'role_name',
            'valid_from', 'valid_until', 'assigned_by', 'assigned_by_name',
            'assignment_reason', 'is_active', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
    
    def validate(self, data):
        """Validate user role assignment"""
        if data['valid_from'] >= data['valid_until']:
            raise serializers.ValidationError(
                "Valid from date must be before valid until date"
            )
        return data


class UserPreferencesSerializer(serializers.ModelSerializer):
    """Serializer for UserPreferences model"""
    
    class Meta:
        model = UserPreferences
        fields = [
            'id', 'default_dashboard', 'dashboard_refresh_interval', 'show_quick_stats',
            'theme', 'language', 'timezone', 'date_format', 'time_format',
            'default_depot_id', 'favorite_trainsets', 'quick_filters'
        ]
        read_only_fields = ['id']


class UserActivitySerializer(serializers.ModelSerializer):
    """Serializer for UserActivity model"""
    
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    
    class Meta:
        model = UserActivity
        fields = [
            'id', 'user', 'user_name', 'activity_type', 'activity_description',
            'affected_object_type', 'affected_object_id', 'ip_address',
            'user_agent', 'additional_data', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class UserListSerializer(serializers.ModelSerializer):
    """Minimal user serializer for lists"""
    
    full_name = serializers.CharField(source='get_full_name', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    active_roles = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'employee_id', 'email', 'full_name', 'first_name', 'last_name',
            'department', 'department_name', 'designation', 'is_active',
            'active_roles', 'last_login', 'created_at'
        ]
    
    def get_active_roles(self, obj):
        """Get active roles for user"""
        return list(obj.get_active_roles().values_list('name', flat=True))


class UserDetailSerializer(serializers.ModelSerializer):
    """Detailed user serializer"""
    
    full_name = serializers.CharField(source='get_full_name', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    supervisor_name = serializers.CharField(source='supervisor.get_full_name', read_only=True)
    active_roles = UserRoleSerializer(source='user_roles', many=True, read_only=True)
    preferences = UserPreferencesSerializer(read_only=True)
    is_locked = serializers.BooleanField(source='is_account_locked', read_only=True)
    
    class Meta:
        model = User
        fields = [
            'id', 'employee_id', 'email', 'full_name', 'first_name', 'last_name',
            'middle_name', 'phone_number', 'alternate_phone', 'department',
            'department_name', 'supervisor', 'supervisor_name', 'joining_date',
            'designation', 'grade', 'shift_type', 'is_active', 'is_staff',
            'last_login', 'last_login_ip', 'failed_login_attempts', 'is_locked',
            'account_locked_until', 'must_change_password', 'receive_email_notifications',
            'receive_sms_notifications', 'receive_whatsapp_notifications',
            'notification_categories', 'active_roles', 'preferences',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'last_login', 'last_login_ip', 'failed_login_attempts',
            'account_locked_until', 'created_at', 'updated_at'
        ]


class UserCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating users (admin use)"""
    
    password = serializers.CharField(
        write_only=True,
        validators=[validate_password],
        style={'input_type': 'password'}
    )
    password_confirm = serializers.CharField(
        write_only=True,
        style={'input_type': 'password'}
    )
    employee_id = serializers.CharField(
        validators=[
            UniqueValidator(
                queryset=User.objects.all(),
                message="Employee ID already exists"
            )
        ]
    )
    email = serializers.EmailField(
        validators=[
            UniqueValidator(
                queryset=User.objects.all(),
                message="Email already exists"
            )
        ]
    )
    
    class Meta:
        model = User
        fields = [
            'employee_id', 'email', 'password', 'password_confirm',
            'first_name', 'last_name', 'middle_name', 'phone_number',
            'alternate_phone', 'department', 'supervisor', 'joining_date',
            'designation', 'grade', 'shift_type', 'receive_email_notifications',
            'receive_sms_notifications', 'receive_whatsapp_notifications'
        ]
    
    def validate(self, data):
        """Validate user creation data"""
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError("Passwords do not match")
        
        # Remove password_confirm as it's not needed for creation
        data.pop('password_confirm')
        return data
    
    def create(self, validated_data):
        """Create user with encrypted password"""
        password = validated_data.pop('password')
        user = User.objects.create_user(
            password=password,
            **validated_data
        )
        return user


class UserRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for user self-registration"""
    
    password = serializers.CharField(
        write_only=True,
        validators=[validate_password],
        style={'input_type': 'password'},
        help_text="Password must be at least 8 characters long and contain letters and numbers"
    )
    password_confirm = serializers.CharField(
        write_only=True,
        style={'input_type': 'password'},
        help_text="Confirm your password"
    )
    employee_id = serializers.CharField(
        validators=[
            UniqueValidator(
                queryset=User.objects.all(),
                message="Employee ID already exists"
            )
        ],
        help_text="Your KMRL Employee ID"
    )
    email = serializers.EmailField(
        validators=[
            UniqueValidator(
                queryset=User.objects.all(),
                message="Email already exists"
            )
        ],
        help_text="Your official KMRL email address"
    )
    
    # Make department optional for registration (can be assigned later by admin)
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.filter(is_active=True),
        required=False,
        allow_null=True,
        help_text="Select your department (optional)"
    )
    
    # Optional registration fields
    terms_accepted = serializers.BooleanField(
        write_only=True,
        help_text="Accept terms and conditions"
    )
    privacy_accepted = serializers.BooleanField(
        write_only=True,
        help_text="Accept privacy policy"
    )
    
    class Meta:
        model = User
        fields = [
            'employee_id', 'email', 'password', 'password_confirm',
            'first_name', 'last_name', 'middle_name', 'phone_number',
            'alternate_phone', 'department', 'designation', 'grade',
            'shift_type', 'receive_email_notifications', 'receive_sms_notifications',
            'receive_whatsapp_notifications', 'terms_accepted', 'privacy_accepted'
        ]
        extra_kwargs = {
            'first_name': {'required': True, 'help_text': 'Your first name'},
            'last_name': {'required': True, 'help_text': 'Your last name'},
            'phone_number': {'required': True, 'help_text': 'Your mobile number'},
        }
    
    def validate_employee_id(self, value):
        """Validate employee ID format"""
        import re
        if not re.match(r'^[A-Z0-9]{4,20}$', value):
            raise serializers.ValidationError(
                "Employee ID must be 4-20 characters long and contain only uppercase letters and numbers"
            )
        return value
    
    def validate_email(self, value):
        """Validate email domain (optional - for KMRL specific domains)"""
        # You can add domain validation if KMRL has specific email domains
        # allowed_domains = ['kmrl.co.in', 'kochimetro.org']
        # domain = value.split('@')[1].lower()
        # if domain not in allowed_domains:
        #     raise serializers.ValidationError(
        #         f"Email must be from an authorized domain: {', '.join(allowed_domains)}"
        #     )
        return value
    
    def validate(self, data):
        """Validate registration data"""
        # Password confirmation
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError("Passwords do not match")
        
        # Terms and privacy acceptance
        if not data.get('terms_accepted', False):
            raise serializers.ValidationError("You must accept the terms and conditions")
        
        if not data.get('privacy_accepted', False):
            raise serializers.ValidationError("You must accept the privacy policy")
        
        # Remove fields not needed for user creation
        data.pop('password_confirm')
        data.pop('terms_accepted')
        data.pop('privacy_accepted')
        
        return data
    
    def create(self, validated_data):
        """Create user account with default settings"""
        password = validated_data.pop('password')
        
        # Create user with default settings for self-registration
        user = User.objects.create_user(
            password=password,
            is_active=True,  # Can be set to False if email verification is required
            must_change_password=False,  # Since they just set their password
            **validated_data
        )
        
        # Create default preferences
        UserPreferences.objects.create(user=user)
        
        return user


class UserUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating users"""
    
    class Meta:
        model = User
        fields = [
            'first_name', 'last_name', 'middle_name', 'phone_number',
            'alternate_phone', 'department', 'supervisor', 'designation',
            'grade', 'shift_type', 'is_active', 'receive_email_notifications',
            'receive_sms_notifications', 'receive_whatsapp_notifications',
            'notification_categories'
        ]
    
    def validate_department(self, value):
        """Validate department change"""
        user = self.instance
        if user and user.department != value:
            # Log department change
            return value
        return value


class UserSessionSerializer(serializers.ModelSerializer):
    """Serializer for UserSession model"""
    
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    session_duration = serializers.SerializerMethodField()
    
    class Meta:
        model = UserSession
        fields = [
            'id', 'user', 'user_name', 'session_key', 'ip_address',
            'user_agent', 'login_time', 'logout_time', 'expires_at', 'is_active',
            'location', 'session_duration'
        ]
        read_only_fields = ['id', 'login_time']
    
    def get_session_duration(self, obj):
        """Get session duration in minutes"""
        duration = obj.duration
        return int(duration.total_seconds() / 60)


class PasswordResetSerializer(serializers.Serializer):
    """Serializer for password reset"""
    
    employee_id = serializers.CharField()
    email = serializers.EmailField()
    
    def validate(self, data):
        """Validate password reset data"""
        try:
            user = User.objects.get(
                employee_id=data['employee_id'],
                email=data['email'],
                is_active=True
            )
            data['user'] = user
        except User.DoesNotExist:
            raise serializers.ValidationError(
                "No active user found with provided employee ID and email"
            )
        return data

class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=64)
    new_password = serializers.CharField(min_length=8, write_only=True)
    confirm_password = serializers.CharField(min_length=8, write_only=True)
    
    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError("Passwords do not match")
        
        # Additional password validation
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError
        
        try:
            validate_password(attrs['new_password'])
        except ValidationError as e:
            raise serializers.ValidationError({'new_password': e.messages})
        
        return attrs

class ProfileUpdateSerializer(serializers.ModelSerializer):
    """Serializer for user profile self-update"""
    
    class Meta:
        model = User
        fields = [
            'first_name', 'last_name', 'middle_name', 'phone_number',
            'alternate_phone', 'receive_email_notifications',
            'receive_sms_notifications', 'receive_whatsapp_notifications',
            'notification_categories'
        ]
    
    def update(self, instance, validated_data):
        """Update user profile"""
        # Log profile update
        if hasattr(instance, 'add_audit_entry'):
            instance.add_audit_entry(
                action='PROFILE_UPDATE',
                user=instance,
                details={'fields_updated': list(validated_data.keys())}
            )
        
        return super().update(instance, validated_data)


class PasswordChangeSerializer(serializers.Serializer):
    """Serializer for password change"""
    
    old_password = serializers.CharField(
        write_only=True,
        style={'input_type': 'password'}
    )
    new_password = serializers.CharField(
        write_only=True,
        validators=[validate_password],
        style={'input_type': 'password'}
    )
    new_password_confirm = serializers.CharField(
        write_only=True,
        style={'input_type': 'password'}
    )
    
    def validate_old_password(self, value):
        """Validate old password"""
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("Old password is incorrect")
        return value
    
    def validate(self, data):
        """Validate password change data"""
        if data['new_password'] != data['new_password_confirm']:
            raise serializers.ValidationError("New passwords do not match")
        return data
    
    def save(self, **kwargs):
        """Change user password"""
        user = self.context['request'].user
        user.set_password(self.validated_data['new_password'])
        user.password_changed_at = timezone.now()
        user.must_change_password = False
        user.save(update_fields=['password', 'password_changed_at', 'must_change_password'])
        return user


class LoginSerializer(serializers.Serializer):
    """Serializer for user login"""
    
    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True,
        style={'input_type': 'password'}
    )
    
    def validate(self, data):
        """Validate login credentials"""
        email = data.get('email')
        password = data.get('password')

        if email and password:
            user = authenticate(
                request=self.context.get('request'),
                username=email,
                password=password
            )

            if not user:
                raise serializers.ValidationError("Invalid email or password")

            if user.is_account_locked:
                raise serializers.ValidationError(
                    f"Account is locked until {user.account_locked_until}"
                )

            if not user.is_active:
                raise serializers.ValidationError("Account is deactivated")

            data['user'] = user
            return data

        raise serializers.ValidationError("Must include email and password")