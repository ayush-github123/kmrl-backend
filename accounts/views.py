"""
Views for KMRL accounts
"""

from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes, action, throttle_classes, authentication_classes
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.authtoken.models import Token
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from django.contrib.auth import login, logout
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.conf import settings
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed
from django.utils import timezone
from django.db.models import Q, Count
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from datetime import timedelta
import logging

from .models import (
    User, Department, Role, UserRole, UserSession, 
    UserPreferences, UserActivity
)
from .serializers import (
    UserListSerializer, UserDetailSerializer, UserCreateSerializer,
    UserUpdateSerializer, DepartmentSerializer, RoleSerializer,
    UserRoleSerializer, LoginSerializer, PasswordChangeSerializer,
    UserSessionSerializer, UserActivitySerializer, UserPreferencesSerializer,
    PasswordResetSerializer, ProfileUpdateSerializer
)
from .permissions import IsOwnerOrAdmin, CanManageUsers, IsSupervisorOrAdmin
from .utils import get_client_ip, get_user_agent, log_user_activity

logger = logging.getLogger(__name__)


class SessionTokenAuthentication(TokenAuthentication):
    """Enhanced token authentication with session expiry validation"""
    
    def authenticate_credentials(self, key):
        """Authenticate credentials and validate session"""
        try:
            user, token = super().authenticate_credentials(key)
        except AuthenticationFailed:
            raise AuthenticationFailed('Invalid token')
        
        # Check if session exists and validate expiry
        try:
            session = UserSession.objects.get(
                user=user,
                session_key=key,
                is_active=True
            )
            
            # Check if session has expired
            if session.expires_at and session.expires_at < timezone.now():
                session.is_active = False
                session.logout_time = timezone.now()
                session.save(update_fields=['is_active', 'logout_time'])
                
                # Delete the expired token
                token.delete()
                
                raise AuthenticationFailed('Session has expired. Please login again.')
            
        except UserSession.DoesNotExist:
            # If session doesn't exist but token does, it's likely a stale token
            token.delete()
            raise AuthenticationFailed('Session not found. Please login again.')
        
        return user, token


class LoginThrottle(AnonRateThrottle):
    """Custom throttle for login attempts"""
    scope = 'login'


# Keep existing DepartmentViewSet and RoleViewSet unchanged...
class DepartmentViewSet(ModelViewSet):
    """ViewSet for Department management"""
    
    queryset = Department.objects.filter(is_active=True)
    serializer_class = DepartmentSerializer
    permission_classes = [IsAuthenticated, CanManageUsers]
    authentication_classes = [SessionTokenAuthentication]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['parent_department', 'has_fitness_authority', 'can_approve_maintenance']
    search_fields = ['name', 'code', 'description']
    ordering_fields = ['name', 'code', 'priority_level', 'created_at']
    ordering = ['name']
    
    def perform_create(self, serializer):
        """Log department creation"""
        department = serializer.save(created_by=self.request.user)
        log_user_activity(
            user=self.request.user,
            activity_type='CREATE',
            description=f"Created department: {department.name}",
            affected_object_type='Department',
            affected_object_id=str(department.id),
            request=self.request
        )
    
    def perform_update(self, serializer):
        """Log department update"""
        department = serializer.save(updated_by=self.request.user)
        log_user_activity(
            user=self.request.user,
            activity_type='UPDATE',
            description=f"Updated department: {department.name}",
            affected_object_type='Department',
            affected_object_id=str(department.id),
            request=self.request
        )


class RoleViewSet(ModelViewSet):
    """ViewSet for Role management"""
    
    queryset = Role.objects.filter(is_active=True)
    serializer_class = RoleSerializer
    permission_classes = [IsAuthenticated, CanManageUsers]
    authentication_classes = [SessionTokenAuthentication]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['department', 'role_type']
    search_fields = ['name', 'code', 'description']
    ordering_fields = ['name', 'role_type', 'created_at']
    ordering = ['department', 'name']
    
    def perform_create(self, serializer):
        """Log role creation"""
        role = serializer.save(created_by=self.request.user)
        log_user_activity(
            user=self.request.user,
            activity_type='CREATE',
            description=f"Created role: {role.name}",
            affected_object_type='Role',
            affected_object_id=str(role.id),
            request=self.request
        )


class UserViewSet(ModelViewSet):
    """ViewSet for User management"""
    
    queryset = User.objects.filter(is_active=True)
    permission_classes = [IsAuthenticated]
    authentication_classes = [SessionTokenAuthentication]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['department', 'is_active', 'shift_type']
    search_fields = ['first_name', 'last_name', 'employee_id', 'email']
    ordering_fields = ['first_name', 'last_name', 'employee_id', 'created_at']
    ordering = ['first_name', 'last_name']
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'list':
            return UserListSerializer
        elif self.action == 'create':
            return UserCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return UserUpdateSerializer
        else:
            return UserDetailSerializer
    
    def get_permissions(self):
        """Set permissions based on action"""
        if self.action in ['create', 'destroy']:
            permission_classes = [IsAuthenticated, CanManageUsers]
        elif self.action in ['update', 'partial_update']:
            permission_classes = [IsAuthenticated, IsOwnerOrAdmin]
        else:
            permission_classes = [IsAuthenticated]
        
        return [permission() for permission in permission_classes]
    
    def get_queryset(self):
        """Filter queryset based on user permissions"""
        user = self.request.user
        queryset = super().get_queryset()
        
        # Superusers and admin users can see all users
        if user.is_superuser or user.has_role('ADMIN'):
            return queryset
        
        # Supervisors can see their subordinates and department colleagues
        if user.has_role('SUPERVISOR'):
            return queryset.filter(
                Q(department=user.department) | 
                Q(supervisor=user)
            )
        
        # Regular users can only see users in their department
        return queryset.filter(department=user.department)
    
    def perform_create(self, serializer):
        """Create user with proper logging"""
        user = serializer.save(created_by=self.request.user)
        
        # Create default preferences
        UserPreferences.objects.create(user=user)
        
        log_user_activity(
            user=self.request.user,
            activity_type='CREATE',
            description=f"Created user: {user.get_full_name()}",
            affected_object_type='User',
            affected_object_id=str(user.id),
            request=self.request
        )
    
    def perform_update(self, serializer):
        """Update user with proper logging"""
        user = serializer.save(updated_by=self.request.user)
        log_user_activity(
            user=self.request.user,
            activity_type='UPDATE',
            description=f"Updated user: {user.get_full_name()}",
            affected_object_type='User',
            affected_object_id=str(user.id),
            request=self.request
        )
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsSupervisorOrAdmin])
    def assign_role(self, request, pk=None):
        """Assign role to user"""
        try:
            user = self.get_object()
            role_id = request.data.get('role_id')
            valid_until = request.data.get('valid_until')
            assignment_reason = request.data.get('assignment_reason', '')
            
            if not role_id or not valid_until:
                return Response(
                    {'error': 'role_id and valid_until are required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            try:
                role = Role.objects.get(id=role_id, is_active=True)
            except Role.DoesNotExist:
                return Response(
                    {'error': 'Role not found'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Create role assignment
            user_role = UserRole.objects.create(
                user=user,
                role=role,
                valid_until=valid_until,
                assigned_by=request.user,
                assignment_reason=assignment_reason,
                created_by=request.user
            )
            
            log_user_activity(
                user=request.user,
                activity_type='APPROVE',
                description=f"Assigned role {role.name} to {user.get_full_name()}",
                affected_object_type='UserRole',
                affected_object_id=str(user_role.id),
                request=request
            )
            
            serializer = UserRoleSerializer(user_role)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            logger.error(f"Error assigning role: {e}")
            return Response(
                {'error': 'Failed to assign role'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsSupervisorOrAdmin])
    def revoke_role(self, request, pk=None):
        """Revoke role from user"""
        try:
            user = self.get_object()
            role_id = request.data.get('role_id')
            
            if not role_id:
                return Response(
                    {'error': 'role_id is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            try:
                user_role = UserRole.objects.get(
                    user=user,
                    role_id=role_id,
                    is_active=True
                )
                user_role.is_active = False
                user_role.valid_until = timezone.now()
                user_role.updated_by = request.user
                user_role.save()
                
                log_user_activity(
                    user=request.user,
                    activity_type='REVOKE',
                    description=f"Revoked role {user_role.role.name} from {user.get_full_name()}",
                    affected_object_type='UserRole',
                    affected_object_id=str(user_role.id),
                    request=request
                )
                
                return Response({'message': 'Role revoked successfully'})
                
            except UserRole.DoesNotExist:
                return Response(
                    {'error': 'User role assignment not found'},
                    status=status.HTTP_404_NOT_FOUND
                )
                
        except Exception as e:
            logger.error(f"Error revoking role: {e}")
            return Response(
                {'error': 'Failed to revoke role'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsSupervisorOrAdmin])
    def reset_password(self, request, pk=None):
        """Reset user password"""
        try:
            user = self.get_object()
            new_password = User.objects.make_random_password(length=12)
            
            user.set_password(new_password)
            user.must_change_password = True
            user.password_changed_at = timezone.now()
            user.failed_login_attempts = 0
            user.account_locked_until = None
            user.save()
            
            # Send password via email
            try:
                send_mail(
                    subject='KMRL - Password Reset',
                    message=f'Your new password is: {new_password}\nPlease change it after login.',
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                )
                
                log_user_activity(
                    user=request.user,
                    activity_type='RESET_PASSWORD',
                    description=f"Reset password for {user.get_full_name()}",
                    affected_object_type='User',
                    affected_object_id=str(user.id),
                    request=request
                )
                
                return Response({'message': 'Password reset successfully. New password sent via email.'})
                
            except Exception as e:
                logger.error(f"Failed to send password reset email: {e}")
                return Response(
                    {'error': 'Password reset but failed to send email'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
                
        except Exception as e:
            logger.error(f"Error resetting password: {e}")
            return Response(
                {'error': 'Failed to reset password'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsSupervisorOrAdmin])
    def lock_account(self, request, pk=None):
        """Lock user account"""
        try:
            user = self.get_object()
            duration = int(request.data.get('duration_minutes', 30))
            reason = request.data.get('reason', 'Account locked by administrator')
            
            user.lock_account(duration)
            
            if hasattr(user, 'add_audit_entry'):
                user.add_audit_entry(
                    action='ACCOUNT_LOCKED',
                    user=request.user,
                    details={'duration_minutes': duration, 'reason': reason}
                )
            
            log_user_activity(
                user=request.user,
                activity_type='LOCK_ACCOUNT',
                description=f"Locked account for {user.get_full_name()}",
                affected_object_type='User',
                affected_object_id=str(user.id),
                request=request
            )
            
            return Response({'message': f'Account locked for {duration} minutes'})
            
        except Exception as e:
            logger.error(f"Error locking account: {e}")
            return Response(
                {'error': 'Failed to lock account'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsSupervisorOrAdmin])
    def unlock_account(self, request, pk=None):
        """Unlock user account"""
        try:
            user = self.get_object()
            user.unlock_account()
            
            if hasattr(user, 'add_audit_entry'):
                user.add_audit_entry(
                    action='ACCOUNT_UNLOCKED',
                    user=request.user,
                    details={}
                )
            
            log_user_activity(
                user=request.user,
                activity_type='UNLOCK_ACCOUNT',
                description=f"Unlocked account for {user.get_full_name()}",
                affected_object_type='User',
                affected_object_id=str(user.id),
                request=request
            )
            
            return Response({'message': 'Account unlocked successfully'})
            
        except Exception as e:
            logger.error(f"Error unlocking account: {e}")
            return Response(
                {'error': 'Failed to unlock account'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


@api_view(['POST'])
@permission_classes([])
@throttle_classes([LoginThrottle])
def login_view(request):
    """User login endpoint with session expiry management"""
    try:
        serializer = LoginSerializer(data=request.data, context={'request': request})
        
        if serializer.is_valid():
            user = serializer.validated_data['user']
            
            # Reset failed login attempts on successful login
            user.reset_failed_logins()
            
            # Delete existing tokens/sessions for the user to create fresh session
            Token.objects.filter(user=user).delete()
            UserSession.objects.filter(user=user, is_active=True).update(
                is_active=False,
                logout_time=timezone.now()
            )
            
            # Create new token
            token = Token.objects.create(user=user)
            
            # Calculate session expiry (default 24 hours)
            session_duration_hours = getattr(settings, 'SESSION_DURATION_HOURS', 24)
            expires_at = timezone.now() + timedelta(hours=session_duration_hours)
            
            # Create user session with expiry
            session = UserSession.objects.create(
                user=user,
                session_key=token.key,
                ip_address=get_client_ip(request),
                user_agent=get_user_agent(request),
                expires_at=expires_at,
                created_by=user
            )
            
            # Update last login
            user.last_login = timezone.now()
            user.last_login_ip = get_client_ip(request)
            user.save(update_fields=['last_login', 'last_login_ip'])
            
            log_user_activity(
                user=user,
                activity_type='LOGIN',
                description=f"User logged in from {get_client_ip(request)}",
                affected_object_type='UserSession',
                affected_object_id=str(session.id),
                request=request
            )
            
            # Return user data with token and expiry info
            user_serializer = UserDetailSerializer(user)
            return Response({
                'token': token.key,
                'expires_at': expires_at.isoformat(),
                'session_duration_hours': session_duration_hours,
                'user': user_serializer.data,
                'message': 'Login successful'
            })
        
        # Handle failed login
        email = request.data.get('email')
        if email:
            try:
                user = User.objects.get(email=email, is_active=True)
                user.record_failed_login()
            except User.DoesNotExist:
                pass
        
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )
        
    except Exception as e:
        logger.error(f"Login error: {e}")
        return Response(
            {'error': 'Login failed due to server error'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@authentication_classes([SessionTokenAuthentication])
def logout_view(request):
    """User logout endpoint with proper session cleanup"""
    try:
        # Get token from header
        token_key = request.auth.key if hasattr(request.auth, 'key') else None
        
        if token_key:
            # Update session record
            try:
                session = UserSession.objects.get(
                    user=request.user,
                    session_key=token_key,
                    is_active=True
                )
                session.logout_time = timezone.now()
                session.is_active = False
                session.save(update_fields=['logout_time', 'is_active'])
                
                log_user_activity(
                    user=request.user,
                    activity_type='LOGOUT',
                    description=f"User logged out from {get_client_ip(request)}",
                    affected_object_type='UserSession',
                    affected_object_id=str(session.id),
                    request=request
                )
                
            except UserSession.DoesNotExist:
                logger.warning(f"Session not found for token {token_key}")
            
            # Delete token
            Token.objects.filter(key=token_key).delete()
        
        return Response({'message': 'Logout successful'})
        
    except Exception as e:
        logger.error(f"Logout error: {e}")
        return Response(
            {'error': 'Logout failed'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@authentication_classes([SessionTokenAuthentication])
def change_password_view(request):
    """Change user password"""
    try:
        serializer = PasswordChangeSerializer(
            data=request.data,
            context={'request': request}
        )
        
        if serializer.is_valid():
            serializer.save()
            
            log_user_activity(
                user=request.user,
                activity_type='CHANGE_PASSWORD',
                description="User changed password",
                affected_object_type='User',
                affected_object_id=str(request.user.id),
                request=request
            )
            
            return Response({'message': 'Password changed successfully'})
        
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )
        
    except Exception as e:
        logger.error(f"Password change error: {e}")
        return Response(
            {'error': 'Failed to change password'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET', 'PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
@authentication_classes([SessionTokenAuthentication])
def profile_view(request):
    """User profile management"""
    try:
        if request.method == 'GET':
            serializer = UserDetailSerializer(request.user)
            return Response(serializer.data)
        
        elif request.method in ['PUT', 'PATCH']:
            partial = request.method == 'PATCH'
            serializer = ProfileUpdateSerializer(
                request.user,
                data=request.data,
                partial=partial
            )
            
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data)
            
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
            
    except Exception as e:
        logger.error(f"Profile view error: {e}")
        return Response(
            {'error': 'Failed to process profile request'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET', 'PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
@authentication_classes([SessionTokenAuthentication])
def preferences_view(request):
    """User preferences management"""
    try:
        try:
            preferences = request.user.preferences
        except UserPreferences.DoesNotExist:
            preferences = UserPreferences.objects.create(user=request.user)
        
        if request.method == 'GET':
            serializer = UserPreferencesSerializer(preferences)
            return Response(serializer.data)
        
        elif request.method in ['PUT', 'PATCH']:
            partial = request.method == 'PATCH'
            serializer = UserPreferencesSerializer(
                preferences,
                data=request.data,
                partial=partial
            )
            
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data)
            
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
            
    except Exception as e:
        logger.error(f"Preferences view error: {e}")
        return Response(
            {'error': 'Failed to process preferences request'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# Session management endpoints
@api_view(['GET'])
@permission_classes([IsAuthenticated])
@authentication_classes([SessionTokenAuthentication])
def session_status_view(request):
    """Get current session status and expiry info"""
    try:
        token_key = request.auth.key if hasattr(request.auth, 'key') else None
        
        if token_key:
            try:
                session = UserSession.objects.get(
                    user=request.user,
                    session_key=token_key,
                    is_active=True
                )
                
                time_remaining = None
                if session.expires_at:
                    remaining = session.expires_at - timezone.now()
                    time_remaining = int(remaining.total_seconds())
                
                return Response({
                    'session_id': session.id,
                    'expires_at': session.expires_at.isoformat() if session.expires_at else None,
                    'time_remaining_seconds': time_remaining,
                    'login_time': session.login_time.isoformat(),
                    'ip_address': session.ip_address,
                    'is_expiring_soon': time_remaining and time_remaining < 300  # 5 minutes
                })
                
            except UserSession.DoesNotExist:
                return Response(
                    {'error': 'Session not found'},
                    status=status.HTTP_404_NOT_FOUND
                )
        
        return Response(
            {'error': 'No active session'},
            status=status.HTTP_400_BAD_REQUEST
        )
        
    except Exception as e:
        logger.error(f"Session status error: {e}")
        return Response(
            {'error': 'Failed to get session status'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@authentication_classes([SessionTokenAuthentication])
def extend_session_view(request):
    """Extend current session expiry"""
    try:
        token_key = request.auth.key if hasattr(request.auth, 'key') else None
        extension_hours = int(request.data.get('hours', 24))  # Default 24 hours
        
        if extension_hours > 72:  # Max 72 hours extension
            return Response(
                {'error': 'Maximum extension is 72 hours'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if token_key:
            try:
                session = UserSession.objects.get(
                    user=request.user,
                    session_key=token_key,
                    is_active=True
                )
                
                # Extend session
                new_expiry = timezone.now() + timedelta(hours=extension_hours)
                session.expires_at = new_expiry
                session.save(update_fields=['expires_at'])
                
                log_user_activity(
                    user=request.user,
                    activity_type='EXTEND_SESSION',
                    description=f"Extended session by {extension_hours} hours",
                    affected_object_type='UserSession',
                    affected_object_id=str(session.id),
                    request=request
                )
                
                return Response({
                    'message': f'Session extended by {extension_hours} hours',
                    'new_expires_at': new_expiry.isoformat()
                })
                
            except UserSession.DoesNotExist:
                return Response(
                    {'error': 'Session not found'},
                    status=status.HTTP_404_NOT_FOUND
                )
        
        return Response(
            {'error': 'No active session'},
            status=status.HTTP_400_BAD_REQUEST
        )
        
    except Exception as e:
        logger.error(f"Session extension error: {e}")
        return Response(
            {'error': 'Failed to extend session'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


class UserActivityViewSet(ReadOnlyModelViewSet):
    """ViewSet for User Activity logs"""
    
    queryset = UserActivity.objects.all()
    serializer_class = UserActivitySerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [SessionTokenAuthentication]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['user', 'activity_type', 'affected_object_type']
    search_fields = ['activity_description', 'affected_object_id']
    ordering_fields = ['created_at']
    ordering = ['-created_at']
    
    def get_queryset(self):
        """Filter activities based on user permissions"""
        user = self.request.user
        queryset = super().get_queryset()
        
        # Superusers and admins can see all activities
        if user.is_superuser or user.has_role('ADMIN'):
            return queryset
        
        # Users can only see their own activities
        return queryset.filter(user=user)


class UserSessionViewSet(ReadOnlyModelViewSet):
    """ViewSet for User Sessions"""
    
    queryset = UserSession.objects.all()
    serializer_class = UserSessionSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [SessionTokenAuthentication]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['user', 'is_active']
    ordering_fields = ['login_time', 'logout_time']
    ordering = ['-login_time']
    
    def get_queryset(self):
        """Filter sessions based on user permissions"""
        user = self.request.user
        queryset = super().get_queryset()
        
        # Superusers and admins can see all sessions
        if user.is_superuser or user.has_role('ADMIN'):
            return queryset
        
        # Users can only see their own sessions
        return queryset.filter(user=user)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
@authentication_classes([SessionTokenAuthentication])
def dashboard_stats_view(request):
    """Get dashboard statistics"""
    try:
        user = request.user
        
        # Base stats available to all users
        stats = {
            'total_users': User.objects.filter(is_active=True).count(),
            'total_departments': Department.objects.filter(is_active=True).count(),
            'active_sessions': UserSession.objects.filter(
                is_active=True,
                expires_at__gt=timezone.now()
            ).count(),
            'my_active_roles': user.get_active_roles().count(),
        }
        
        # Additional stats for admins and supervisors
        if user.is_superuser or user.has_role('ADMIN') or user.has_role('SUPERVISOR'):
            stats.update({
                'locked_accounts': User.objects.filter(
                    account_locked_until__gt=timezone.now()
                ).count(),
                'users_must_change_password': User.objects.filter(
                    must_change_password=True,
                    is_active=True
                ).count(),
                'expired_sessions': UserSession.objects.filter(
                    is_active=True,
                    expires_at__lte=timezone.now()
                ).count(),
                'expiring_sessions_1h': UserSession.objects.filter(
                    is_active=True,
                    expires_at__gt=timezone.now(),
                    expires_at__lte=timezone.now() + timedelta(hours=1)
                ).count(),
                'department_user_distribution': list(
                    Department.objects.annotate(
                        user_count=Count('employees', filter=Q(employees__is_active=True))
                    ).values('name', 'user_count')
                )
            })
        
        return Response(stats)
        
    except Exception as e:
        logger.error(f"Dashboard stats error: {e}")
        return Response(
            {'error': 'Failed to fetch dashboard statistics'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([])
@throttle_classes([AnonRateThrottle])
def password_reset_request_view(request):
    """Request password reset"""
    try:
        serializer = PasswordResetSerializer(data=request.data)
        
        if serializer.is_valid():
            user = serializer.validated_data['user']
            
            # Generate reset token
            token = default_token_generator.make_token(user)
            
            # Create reset link (you would typically use your frontend URL here)
            reset_link = f"{settings.FRONTEND_URL}/reset-password?token={token}&uid={user.pk}"
            
            # Send email
            try:
                send_mail(
                    subject='KMRL - Password Reset Request',
                    message=f'Click the link to reset your password: {reset_link}',
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                )
                
                return Response({'message': 'Password reset link sent to your email'})
                
            except Exception as e:
                logger.error(f"Failed to send password reset email: {e}")
                return Response(
                    {'error': 'Failed to send reset email'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
        
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )
        
    except Exception as e:
        logger.error(f"Password reset request error: {e}")
        return Response(
            {'error': 'Failed to process password reset request'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )   