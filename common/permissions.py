"""
Common permissions for KMRL Train Induction System
"""

from rest_framework import permissions
from rest_framework.permissions import BasePermission, SAFE_METHODS
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied


class IsOwnerOrReadOnly(BasePermission):
    """
    Custom permission to only allow owners of an object to edit it.
    Read-only access is allowed for any authenticated user.
    """

    def has_permission(self, request, view):
        """
        Check if user is authenticated
        """
        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        """
        Read permissions for any authenticated user.
        Write permissions only to the owner of the object.
        """
        # Read permissions for any authenticated user
        if request.method in SAFE_METHODS:
            return True

        # Write permissions only to the owner of the object
        if hasattr(obj, 'created_by'):
            return obj.created_by == request.user
        elif hasattr(obj, 'owner'):
            return obj.owner == request.user
        elif hasattr(obj, 'user'):
            return obj.user == request.user
        
        # Default to allowing if no owner field found (for backwards compatibility)
        return True


class DepartmentPermission(BasePermission):
    """
    Permission class that checks if user belongs to the same department
    or has appropriate role-based access
    """

    def has_permission(self, request, view):
        """
        Check if user is authenticated and has appropriate permissions
        """
        if not request.user or not request.user.is_authenticated:
            return False

        # Allow access to staff and superusers
        if request.user.is_staff or request.user.is_superuser:
            return True

        # Allow access to users with appropriate roles
        user_groups = request.user.groups.values_list('name', flat=True)
        allowed_roles = [
            'Fleet Manager', 'Maintenance Manager', 'Operations Manager',
            'Rolling Stock Manager', 'Signalling Manager', 'Telecom Manager',
            'Supervisor', 'Senior Operator', 'Operator'
        ]
        
        return any(role in user_groups for role in allowed_roles)

    def has_object_permission(self, request, view, obj):
        """
        Object-level permission checking
        """
        if not self.has_permission(request, view):
            return False

        # Allow staff and superusers full access
        if request.user.is_staff or request.user.is_superuser:
            return True

        # Check if object has department field
        if hasattr(obj, 'department'):
            return obj.department == request.user.department
        
        # Check if object has issuing_department field (for certificate categories)
        if hasattr(obj, 'issuing_department'):
            return obj.issuing_department == request.user.department

        # For objects without department, allow access based on general permission
        return True


class IsOperatorOrSupervisor(BasePermission):
    """
    Permission class that allows access to operators and supervisors
    """
    
    def has_permission(self, request, view):
        """
        Check if user is authenticated and has operator or supervisor role
        """
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Allow access to staff users
        if request.user.is_staff or request.user.is_superuser:
            return True
        
        # Check if user belongs to operator or supervisor groups
        user_groups = request.user.groups.values_list('name', flat=True)
        allowed_roles = ['Operator', 'Supervisor', 'Fleet Manager', 'Maintenance Manager']
        
        return any(role in user_groups for role in allowed_roles)
    
    def has_object_permission(self, request, view, obj):
        """
        Check object-level permissions
        """
        return self.has_permission(request, view)


class IsSupervisorOrReadOnly(BasePermission):
    """
    Permission class that allows read-only access to authenticated users
    but requires supervisor role for write operations
    """

    def has_permission(self, request, view):
        """
        Check if user has appropriate permissions based on request method
        """
        if not request.user or not request.user.is_authenticated:
            return False

        # Allow read-only methods for any authenticated user
        if request.method in SAFE_METHODS:
            return True

        # Allow write methods only for supervisors, staff, or superusers
        if request.user.is_staff or request.user.is_superuser:
            return True

        user_groups = request.user.groups.values_list('name', flat=True)
        supervisor_roles = ['Supervisor', 'Fleet Manager', 'Maintenance Manager', 'Operations Manager']
        
        return any(role in user_groups for role in supervisor_roles)

    def has_object_permission(self, request, view, obj):
        """
        Object-level permission: same logic as has_permission
        """
        return self.has_permission(request, view)


class IsMaintenanceStaff(BasePermission):
    """
    Permission for maintenance-related operations
    """

    def has_permission(self, request, view):
        """
        Check if user has maintenance-related permissions
        """
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_staff or request.user.is_superuser:
            return True

        user_groups = request.user.groups.values_list('name', flat=True)
        maintenance_roles = [
            'Maintenance Manager', 'Maintenance Supervisor', 'Technician',
            'Rolling Stock Manager', 'Signalling Manager', 'Telecom Manager'
        ]
        
        return any(role in user_groups for role in maintenance_roles)


class IsFleetManager(BasePermission):
    """
    Permission for fleet management operations
    """

    def has_permission(self, request, view):
        """
        Check if user has fleet management permissions
        """
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_staff or request.user.is_superuser:
            return True

        user_groups = request.user.groups.values_list('name', flat=True)
        fleet_roles = ['Fleet Manager', 'Operations Manager', 'Supervisor']
        
        return any(role in user_groups for role in fleet_roles)


class IsInspector(BasePermission):
    """
    Permission for inspection-related operations
    """

    def has_permission(self, request, view):
        """
        Check if user has inspection permissions
        """
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_staff or request.user.is_superuser:
            return True

        # Check if user has inspector qualification
        if hasattr(request.user, 'qualifications'):
            inspector_qualifications = [
                'ROLLING_STOCK_INSPECTOR', 'SIGNALLING_INSPECTOR', 
                'TELECOM_INSPECTOR', 'SAFETY_INSPECTOR'
            ]
            user_qualifications = request.user.qualifications.values_list('code', flat=True)
            if any(qual in user_qualifications for qual in inspector_qualifications):
                return True

        # Check group-based permissions
        user_groups = request.user.groups.values_list('name', flat=True)
        inspector_roles = [
            'Inspector', 'Senior Inspector', 'Lead Inspector',
            'Rolling Stock Manager', 'Signalling Manager', 'Telecom Manager'
        ]
        
        return any(role in user_groups for role in inspector_roles)


class CanIssueCompliance(BasePermission):
    """
    Permission for compliance-related operations (issuing, suspending, revoking certificates)
    """

    def has_permission(self, request, view):
        """
        Check if user can perform compliance operations
        """
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_staff or request.user.is_superuser:
            return True

        user_groups = request.user.groups.values_list('name', flat=True)
        compliance_roles = [
            'Compliance Officer', 'Fleet Manager', 'Operations Manager',
            'Rolling Stock Manager', 'Signalling Manager', 'Telecom Manager'
        ]
        
        return any(role in user_groups for role in compliance_roles)


class CanScheduleInspections(BasePermission):
    """
    Permission for scheduling inspections
    """

    def has_permission(self, request, view):
        """
        Check if user can schedule inspections
        """
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_staff or request.user.is_superuser:
            return True

        user_groups = request.user.groups.values_list('name', flat=True)
        scheduling_roles = [
            'Scheduler', 'Planning Manager', 'Operations Manager',
            'Maintenance Manager', 'Fleet Manager', 'Supervisor'
        ]
        
        return any(role in user_groups for role in scheduling_roles)


class CanManageTrainsets(BasePermission):
    """
    Permission for trainset management operations
    """

    def has_permission(self, request, view):
        """
        Check if user can manage trainsets
        """
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_staff or request.user.is_superuser:
            return True

        user_groups = request.user.groups.values_list('name', flat=True)
        trainset_roles = [
            'Fleet Manager', 'Operations Manager', 'Supervisor',
            'Rolling Stock Manager', 'Maintenance Manager'
        ]
        
        return any(role in user_groups for role in trainset_roles)


class RoleBasedPermission(BasePermission):
    """
    Generic role-based permission that can be configured with specific roles
    """
    
    def __init__(self, required_roles=None, allow_staff=True):
        """
        Initialize with required roles
        
        Args:
            required_roles (list): List of role names that have permission
            allow_staff (bool): Whether to allow staff users automatically
        """
        self.required_roles = required_roles or []
        self.allow_staff = allow_staff
        super().__init__()

    def has_permission(self, request, view):
        """
        Check if user has required role
        """
        if not request.user or not request.user.is_authenticated:
            return False

        if self.allow_staff and (request.user.is_staff or request.user.is_superuser):
            return True

        if not self.required_roles:
            return True  # No specific roles required

        user_groups = request.user.groups.values_list('name', flat=True)
        return any(role in user_groups for role in self.required_roles)


class DepartmentBasedPermission(BasePermission):
    """
    Permission that checks if user belongs to specific departments
    """
    
    def __init__(self, required_departments=None):
        """
        Initialize with required departments
        
        Args:
            required_departments (list): List of department names that have permission
        """
        self.required_departments = required_departments or []
        super().__init__()

    def has_permission(self, request, view):
        """
        Check if user belongs to required department
        """
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_staff or request.user.is_superuser:
            return True

        if not self.required_departments:
            return True  # No specific departments required

        if hasattr(request.user, 'department'):
            return request.user.department.name in self.required_departments

        return False


class TimeBasedPermission(BasePermission):
    """
    Permission that checks if current time is within allowed hours
    """
    
    def __init__(self, start_hour=0, end_hour=24):
        """
        Initialize with time constraints
        
        Args:
            start_hour (int): Start hour (0-23)
            end_hour (int): End hour (0-24)
        """
        self.start_hour = start_hour
        self.end_hour = end_hour
        super().__init__()

    def has_permission(self, request, view):
        """
        Check if current time is within allowed hours
        """
        if not request.user or not request.user.is_authenticated:
            return False

        # Always allow staff and superusers
        if request.user.is_staff or request.user.is_superuser:
            return True

        # Check time constraints
        from django.utils import timezone
        now = timezone.localtime()
        current_hour = now.hour
        
        return self.start_hour <= current_hour < self.end_hour


# Permission factory functions for common use cases
def create_role_permission(*roles):
    """
    Factory function to create role-based permission
    """
    class CustomRolePermission(BasePermission):
        def has_permission(self, request, view):
            if not request.user or not request.user.is_authenticated:
                return False
            
            if request.user.is_staff or request.user.is_superuser:
                return True
            
            user_groups = request.user.groups.values_list('name', flat=True)
            return any(role in user_groups for role in roles)
    
    return CustomRolePermission


def create_department_permission(*departments):
    """
    Factory function to create department-based permission
    """
    class CustomDepartmentPermission(BasePermission):
        def has_permission(self, request, view):
            if not request.user or not request.user.is_authenticated:
                return False
            
            if request.user.is_staff or request.user.is_superuser:
                return True
            
            if hasattr(request.user, 'department'):
                return request.user.department.name in departments
            
            return False
    
    return CustomDepartmentPermission


# Common permission combinations
FleetOperationsPermission = create_role_permission(
    'Fleet Manager', 'Operations Manager', 'Supervisor'
)

MaintenancePermission = create_role_permission(
    'Maintenance Manager', 'Maintenance Supervisor', 'Technician'
)

InspectionPermission = create_role_permission(
    'Inspector', 'Senior Inspector', 'Lead Inspector'
)

CompliancePermission = create_role_permission(
    'Compliance Officer', 'Fleet Manager', 'Operations Manager'
)

# Department-specific permissions
RollingStockPermission = create_department_permission('Rolling Stock')
SignallingPermission = create_department_permission('Signalling')
TelecomPermission = create_department_permission('Telecom')