"""
Fleet Management URLs for KMRL Train Induction System
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

# Create router for viewsets
router = DefaultRouter()
router.register(r'trainset-types', views.TrainsetTypeViewSet, basename='trainsettype')
router.register(r'trainsets', views.TrainsetViewSet, basename='trainset')
router.register(r'cars', views.CarViewSet, basename='car')
router.register(r'component-types', views.ComponentTypeViewSet, basename='componenttype')
router.register(r'components', views.ComponentViewSet, basename='component')
router.register(r'mileage-logs', views.TrainsetMileageLogViewSet, basename='mileagelog')
router.register(r'performance-metrics', views.TrainsetPerformanceMetricsViewSet, basename='performancemetrics')

app_name = 'fleet_management'

urlpatterns = [
    # Include router URLs
    path('', include(router.urls)),
    
    # Additional custom endpoints can be added here if needed
    # path('api/custom-endpoint/', views.CustomView.as_view(), name='custom-endpoint'),
]

# Router URLs will be available at:
# - /trainset-types/
# - /trainsets/
# - /trainsets/{id}/update_mileage/
# - /trainsets/{id}/update_service_status/
# - /trainsets/available_for_service/
# - /trainsets/maintenance_due/
# - /trainsets/fleet_overview/
# - /cars/
# - /component-types/
# - /components/
# - /components/{id}/update_health/
# - /components/critical_components/
# - /components/maintenance_due_components/
# - /mileage-logs/
# - /performance-metrics/
# - /performance-metrics/fleet_performance_summary/
# - /performance-metrics/performance_trends/