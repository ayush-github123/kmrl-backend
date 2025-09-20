"""
Custom permissions for KMRL Accounts App
"""

from rest_framework import permissions
from django.contrib.auth.models import AnonymousUser


class IsOwnerOrAdmin(permissions.BasePermission):
    """
    Permission that allows users to edit their own profile or admins to edit any profile
    """
    
    def has_object_permission(self, request, view, obj):
        # Read permissions for authenticated users
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # Write permissions only for owner or admin
        return (
            obj == request.user or 
            request.user.is_superuser or 
            request.user.has_role('ADMIN')
        )


class CanManageUsers(permissions.BasePermission):
    """
    Permission for user management operations
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_superuser or
            request.user.has_role('ADMIN') or
            request.user.has_role('SUPERVISOR')
        )


class IsSupervisorOrAdmin(permissions.BasePermission):
    """
    Permission for supervisor level operations
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_superuser or
            request.user.has_role('ADMIN') or
            request.user.has_role('SUPERVISOR')
        )


class CanApproveMaintenance(permissions.BasePermission):
    """
    Permission for maintenance approval operations
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_superuser or
            request.user.has_role('ADMIN') or
            request.user.department.can_approve_maintenance or
            any(role.can_manage_maintenance for role in request.user.get_active_roles())
        )


class CanIssueCertificates(permissions.BasePermission):
    """
    Permission for issuing fitness certificates
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_superuser or
            request.user.has_role('ADMIN') or
            request.user.department.has_fitness_authority or
            any(role.can_issue_certificates for role in request.user.get_active_roles())
        )


class CanManageBranding(permissions.BasePermission):
    """
    Permission for branding contract management
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_superuser or
            request.user.has_role('ADMIN') or
            any(role.can_manage_branding for role in request.user.get_active_roles())
        )


class CanCreateInductionPlans(permissions.BasePermission):
    """
    Permission for creating train induction plans
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_superuser or
            request.user.has_role('ADMIN') or
            request.user.has_role('PLANNER') or
            any(role.can_create_induction_plans for role in request.user.get_active_roles())
        )


class CanApproveInductionPlans(permissions.BasePermission):
    """
    Permission for approving train induction plans
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_superuser or
            request.user.has_role('ADMIN') or
            request.user.has_role('SUPERVISOR') or
            any(role.can_approve_induction_plans for role in request.user.get_active_roles())
        )


class CanOverrideDecisions(permissions.BasePermission):
    """
    Permission for overriding system decisions
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_superuser or
            request.user.has_role('ADMIN') or
            any(role.can_override_decisions for role in request.user.get_active_roles())
        )


class CanViewAllData(permissions.BasePermission):
    """
    Permission for viewing all system data
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_superuser or
            request.user.has_role('ADMIN') or
            any(role.can_view_all_data for role in request.user.get_active_roles())
        )


class CanExportData(permissions.BasePermission):
    """
    Permission for exporting system data
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_superuser or
            request.user.has_role('ADMIN') or
            any(role.can_export_data for role in request.user.get_active_roles())
        )


class CanConfigureSystem(permissions.BasePermission):
    """
    Permission for system configuration
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_superuser or
            request.user.has_role('ADMIN') or
            any(role.can_configure_system for role in request.user.get_active_roles())
        )


class IsDepartmentMember(permissions.BasePermission):
    """
    Permission to check if user belongs to specific department
    """
    
    def has_object_permission(self, request, view, obj):
        if isinstance(request.user, AnonymousUser):
            return False
        
        # Check if object has department attribute
        if hasattr(obj, 'department'):
            return (
                request.user.department == obj.department or
                request.user.is_superuser or
                request.user.has_role('ADMIN')
            )
        
        return False


class IsTrainsetOwner(permissions.BasePermission):
    """
    Permission for trainset-related operations based on department
    """
    
    def has_object_permission(self, request, view, obj):
        if isinstance(request.user, AnonymousUser):
            return False
        
        # Superusers and admins can access all trainsets
        if request.user.is_superuser or request.user.has_role('ADMIN'):
            return True
        
        # Check if user's department has relevant permissions
        user_dept = request.user.department
        
        # Rolling-Stock department has full access
        if user_dept.code == 'RS':  # Rolling-Stock department code
            return True
        
        # Operations department has operational access
        if user_dept.code == 'OPS' and request.method in permissions.SAFE_METHODS:
            return True
        
        # Maintenance department has maintenance access
        if user_dept.code == 'MAINT' and user_dept.can_approve_maintenance:
            return True
        
        return False


class HasShiftAccess(permissions.BasePermission):
    """
    Permission based on shift timing and user shift type
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        # Superusers and admins always have access
        if request.user.is_superuser or request.user.has_role('ADMIN'):
            return True
        
        # On-call users always have access
        if request.user.shift_type == 'ON_CALL':
            return True
        
        # For time-sensitive operations, check current time vs user shift
        from django.utils import timezone
        current_hour = timezone.now().hour
        
        # Day shift: 6 AM to 6 PM
        if request.user.shift_type == 'DAY' and 6 <= current_hour < 18:
            return True
        
        # Night shift: 6 PM to 6 AM
        if request.user.shift_type == 'NIGHT' and (current_hour >= 18 or current_hour < 6):
            return True
        
        # Rotating shift users have access during their current shift
        # (This would require additional logic to track current shift)
        if request.user.shift_type == 'ROTATING':
            return True
        
        return False


class IsActiveUser(permissions.BasePermission):
    """
    Permission to ensure user account is active and not locked
    """
    
    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        
        return (
            request.user.is_active and 
            not request.user.is_account_locked
        )