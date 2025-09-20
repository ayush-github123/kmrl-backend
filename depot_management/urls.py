from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    DepotViewSet, TrackViewSet, StablingBayViewSet, BayGeometryViewSet,
    ShuntingPlanViewSet, ShuntingMovementViewSet, CleaningSlotViewSet,
    DepotUtilizationViewSet, DepotEventViewSet, DepotEquipmentViewSet
)

# Create router and register viewsets
router = DefaultRouter()
router.register(r'depots', DepotViewSet, basename='depot')
router.register(r'tracks', TrackViewSet, basename='track')
router.register(r'stabling-bays', StablingBayViewSet, basename='stablingbay')
router.register(r'bay-geometries', BayGeometryViewSet, basename='baygeometry')
router.register(r'shunting-plans', ShuntingPlanViewSet, basename='shuntingplan')
router.register(r'shunting-movements', ShuntingMovementViewSet, basename='shuntingmovement')
router.register(r'cleaning-slots', CleaningSlotViewSet, basename='cleaningslot')
router.register(r'utilization', DepotUtilizationViewSet, basename='depotutilization')
router.register(r'events', DepotEventViewSet, basename='depotevent')
router.register(r'equipment', DepotEquipmentViewSet, basename='depotequipment')

app_name = 'depot_management'

urlpatterns = [
    path('', include(router.urls)),
]