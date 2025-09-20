"""
URL configuration for KMRL Accounts App
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework.authtoken.views import obtain_auth_token

from . import views

# Create router for viewsets
router = DefaultRouter()
router.register(r'departments', views.DepartmentViewSet)
router.register(r'roles', views.RoleViewSet)
router.register(r'users', views.UserViewSet)
router.register(r'activities', views.UserActivityViewSet, basename='useractivity')
router.register(r'sessions', views.UserSessionViewSet, basename='usersession')

app_name = 'accounts'

urlpatterns = [
    # Authentication endpoints
    path('auth/login/', views.login_view, name='login'),
    path('auth/logout/', views.logout_view, name='logout'),
    path('auth/token/', obtain_auth_token, name='api_token_auth'),  # DRF token auth
    path('auth/change-password/', views.change_password_view, name='change_password'),
    path('auth/reset-password-request/', views.password_reset_request_view, name='password_reset_request'),
    
    # Profile management
    path('profile/', views.profile_view, name='profile'),
    path('preferences/', views.preferences_view, name='preferences'),
    
    # Dashboard
    path('dashboard/stats/', views.dashboard_stats_view, name='dashboard_stats'),
    
    # Include router URLs
    path('', include(router.urls)),
]