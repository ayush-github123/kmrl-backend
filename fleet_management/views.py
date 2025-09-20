"""
Fleet Management Views for KMRL Train Induction System
"""

from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.authentication import TokenAuthentication
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q, Count, Avg, Sum
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal

from .models import (
    TrainsetType, Trainset, Car, ComponentType, Component,
    TrainsetMileageLog, TrainsetPerformanceMetrics
)
from .serializers import (
    TrainsetTypeSerializer, TrainsetDetailSerializer, TrainsetSummarySerializer,
    CarSerializer, ComponentTypeSerializer, ComponentDetailSerializer,
    TrainsetMileageLogSerializer, TrainsetPerformanceMetricsSerializer,
    TrainsetUpdateMileageSerializer, TrainsetServiceStatusUpdateSerializer,
    FleetOverviewSerializer, ComponentHealthUpdateSerializer
)
from common.permissions import IsOperatorOrSupervisor, IsSupervisorOrReadOnly
from common.pagination import StandardResultsSetPagination
from common.filters import DateRangeFilter


class TrainsetTypeViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing trainset types
    """
    queryset = TrainsetType.objects.all()
    serializer_class = TrainsetTypeSerializer
    permission_classes = [IsAuthenticated, IsSupervisorOrReadOnly]
    authentication_classes = [TokenAuthentication]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['is_active', 'car_count']
    search_fields = ['name', 'code', 'description']
    ordering_fields = ['name', 'created_at']
    ordering = ['name']


class TrainsetViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing trainsets with comprehensive filtering and actions
    """
    queryset = Trainset.objects.select_related(
        'trainset_type', 'current_depot', 'current_bay'
    ).prefetch_related('cars', 'components')
    permission_classes = [IsAuthenticated, IsOperatorOrSupervisor]
    authentication_classes = [TokenAuthentication]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    
    filterset_fields = [
        'service_status', 'trainset_type', 'current_depot',
        'is_revenue_service_ready', 'has_active_branding', 'is_active'
    ]
    search_fields = ['trainset_number', 'manufacturer']
    ordering_fields = [
        'trainset_number', 'total_mileage', 'service_availability',
        'punctuality_score', 'priority_level', 'created_at'
    ]
    ordering = ['trainset_number']
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'list':
            return TrainsetSummarySerializer
        return TrainsetDetailSerializer
    
    def get_queryset(self):
        """Filter queryset based on query parameters"""
        queryset = super().get_queryset()
        
        # Filter by availability for service
        available_only = self.request.query_params.get('available_only', None)
        if available_only == 'true':
            queryset = queryset.filter(
                is_active=True,
                service_status__in=[Trainset.ServiceStatus.IN_SERVICE, Trainset.ServiceStatus.STANDBY],
                is_revenue_service_ready=True
            )
        
        # Filter by maintenance due
        maintenance_due = self.request.query_params.get('maintenance_due', None)
        if maintenance_due == 'true':
            today = timezone.now().date()
            queryset = queryset.filter(
                next_scheduled_maintenance__lte=today + timedelta(days=7)
            )
        
        # Filter by mileage range
        min_mileage = self.request.query_params.get('min_mileage', None)
        max_mileage = self.request.query_params.get('max_mileage', None)
        if min_mileage:
            queryset = queryset.filter(total_mileage__gte=min_mileage)
        if max_mileage:
            queryset = queryset.filter(total_mileage__lte=max_mileage)
        
        return queryset
    
    @action(detail=False, methods=['get'])
    def fleet_overview(self, request):
        """Get fleet overview statistics"""
        trainsets = Trainset.objects.filter(is_active=True)
        
        # Basic counts
        total_trainsets = trainsets.count()
        available_for_service = trainsets.filter(
            service_status__in=[Trainset.ServiceStatus.IN_SERVICE, Trainset.ServiceStatus.STANDBY],
            is_revenue_service_ready=True
        ).count()
        in_maintenance = trainsets.filter(service_status=Trainset.ServiceStatus.MAINTENANCE).count()
        out_of_service = trainsets.filter(service_status=Trainset.ServiceStatus.OUT_OF_SERVICE).count()
        
        # Averages
        avg_availability = trainsets.aggregate(avg=Avg('service_availability'))['avg'] or 0
        total_mileage = trainsets.aggregate(total=Sum('total_mileage'))['total'] or Decimal('0.00')
        
        # Status breakdown
        status_breakdown = dict(trainsets.values_list('service_status').annotate(count=Count('id')))
        
        # Depot distribution
        depot_distribution = dict(
            trainsets.filter(current_depot__isnull=False)
            .values_list('current_depot__name')
            .annotate(count=Count('id'))
        )
        
        data = {
            'total_trainsets': total_trainsets,
            'available_for_service': available_for_service,
            'in_maintenance': in_maintenance,
            'out_of_service': out_of_service,
            'average_availability': round(avg_availability, 2),
            'total_fleet_mileage': total_mileage,
            'status_breakdown': status_breakdown,
            'depot_distribution': depot_distribution
        }
        
        serializer = FleetOverviewSerializer(data)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def update_mileage(self, request, pk=None):
        """Update trainset mileage"""
        trainset = self.get_object()
        serializer = TrainsetUpdateMileageSerializer(data=request.data)
        
        if serializer.is_valid():
            distance = serializer.validated_data['distance']
            trainset.update_mileage(distance)
            
            return Response({
                'message': f'Mileage updated by {distance} km',
                'new_total_mileage': str(trainset.total_mileage),
                'new_monthly_mileage': str(trainset.monthly_mileage)
            })
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def update_service_status(self, request, pk=None):
        """Update trainset service status"""
        trainset = self.get_object()
        serializer = TrainsetServiceStatusUpdateSerializer(data=request.data)
        
        if serializer.is_valid():
            old_status = trainset.service_status
            trainset.service_status = serializer.validated_data['service_status']
            trainset.save(update_fields=['service_status', 'updated_at'])
            
            # Log status change if needed
            # TODO: Create status change log entry
            
            return Response({
                'message': f'Service status updated from {old_status} to {trainset.service_status}',
                'trainset_number': trainset.trainset_number,
                'new_status': trainset.service_status,
                'reason': serializer.validated_data.get('reason', '')
            })
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['get'])
    def available_for_service(self, request):
        """Get trainsets available for revenue service"""
        trainsets = self.get_queryset().filter(
            is_active=True,
            service_status__in=[Trainset.ServiceStatus.IN_SERVICE, Trainset.ServiceStatus.STANDBY],
            is_revenue_service_ready=True
        )
        
        serializer = TrainsetSummarySerializer(trainsets, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def maintenance_due(self, request):
        """Get trainsets due for maintenance"""
        days_ahead = int(request.query_params.get('days', 7))
        cutoff_date = timezone.now().date() + timedelta(days=days_ahead)
        
        trainsets = self.get_queryset().filter(
            next_scheduled_maintenance__lte=cutoff_date,
            is_active=True
        ).order_by('next_scheduled_maintenance')
        
        serializer = TrainsetSummarySerializer(trainsets, many=True)
        return Response(serializer.data)


class CarViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing individual cars
    """
    queryset = Car.objects.select_related('trainset', 'trainset__trainset_type').prefetch_related('components')
    serializer_class = CarSerializer
    permission_classes = [IsAuthenticated, IsOperatorOrSupervisor]
    authentication_classes = [TokenAuthentication]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['trainset', 'car_type', 'is_active']
    search_fields = ['car_number', 'serial_number', 'trainset__trainset_number']
    ordering_fields = ['car_number', 'position', 'manufacturing_date']
    ordering = ['trainset', 'position']


class ComponentTypeViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing component types
    """
    queryset = ComponentType.objects.all()
    serializer_class = ComponentTypeSerializer
    permission_classes = [IsAuthenticated, IsSupervisorOrReadOnly]
    authentication_classes = [TokenAuthentication]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category', 'critical_component', 'is_active']
    search_fields = ['name', 'code', 'description', 'category']
    ordering_fields = ['name', 'category', 'created_at']
    ordering = ['category', 'name']


class ComponentViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing components with health tracking
    """
    queryset = Component.objects.select_related(
        'trainset', 'car', 'component_type'
    ).filter(is_active=True)
    serializer_class = ComponentDetailSerializer
    permission_classes = [IsAuthenticated, IsOperatorOrSupervisor]
    authentication_classes = [TokenAuthentication]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    
    filterset_fields = [
        'trainset', 'car', 'component_type', 'health_status', 'is_active'
    ]
    search_fields = [
        'component_id', 'serial_number', 'part_number',
        'trainset__trainset_number', 'component_type__name'
    ]
    ordering_fields = ['health_score', 'next_inspection_due', 'installation_date']
    ordering = ['-health_score']
    
    def get_queryset(self):
        """Filter queryset based on query parameters"""
        queryset = super().get_queryset()
        
        # Filter by critical components only
        critical_only = self.request.query_params.get('critical_only', None)
        if critical_only == 'true':
            queryset = queryset.filter(component_type__critical_component=True)
        
        # Filter by maintenance due
        maintenance_due = self.request.query_params.get('maintenance_due', None)
        if maintenance_due == 'true':
            today = timezone.now().date()
            queryset = queryset.filter(next_inspection_due__lte=today)
        
        # Filter by health score range
        min_health = self.request.query_params.get('min_health_score', None)
        if min_health:
            queryset = queryset.filter(health_score__gte=min_health)
        
        return queryset
    
    @action(detail=True, methods=['post'])
    def update_health(self, request, pk=None):
        """Update component health status"""
        component = self.get_object()
        serializer = ComponentHealthUpdateSerializer(data=request.data)
        
        if serializer.is_valid():
            component.health_status = serializer.validated_data['health_status']
            component.health_score = serializer.validated_data['health_score']
            if serializer.validated_data.get('next_inspection_due'):
                component.next_inspection_due = serializer.validated_data['next_inspection_due']
            component.last_inspection_date = timezone.now().date()
            component.save()
            
            # TODO: Log health update and trigger alerts if needed
            
            return Response({
                'message': 'Component health updated successfully',
                'component_id': component.component_id,
                'new_health_status': component.health_status,
                'new_health_score': component.health_score,
                'inspection_notes': serializer.validated_data.get('inspection_notes', '')
            })
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['get'])
    def critical_components(self, request):
        """Get critical components with poor health"""
        components = self.get_queryset().filter(
            component_type__critical_component=True,
            health_status__in=[Component.HealthStatus.POOR, Component.HealthStatus.CRITICAL, Component.HealthStatus.FAILED]
        ).order_by('health_score')
        
        serializer = self.get_serializer(components, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def maintenance_due_components(self, request):
        """Get components due for maintenance"""
        today = timezone.now().date()
        components = self.get_queryset().filter(
            next_inspection_due__lte=today
        ).order_by('next_inspection_due')
        
        serializer = self.get_serializer(components, many=True)
        return Response(serializer.data)


class TrainsetMileageLogViewSet(viewsets.ModelViewSet):
    """
    ViewSet for trainset mileage logging
    """
    queryset = TrainsetMileageLog.objects.select_related('trainset')
    serializer_class = TrainsetMileageLogSerializer
    permission_classes = [IsAuthenticated, IsOperatorOrSupervisor]
    authentication_classes = [TokenAuthentication]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['trainset']
    ordering_fields = ['date', 'distance_covered']
    ordering = ['-date']
    
    def get_queryset(self):
        """Filter queryset by date range"""
        queryset = super().get_queryset()
        
        # Date range filtering
        start_date = self.request.query_params.get('start_date', None)
        end_date = self.request.query_params.get('end_date', None)
        
        if start_date:
            queryset = queryset.filter(date__gte=start_date)
        if end_date:
            queryset = queryset.filter(date__lte=end_date)
        
        return queryset


class TrainsetPerformanceMetricsViewSet(viewsets.ModelViewSet):
    """
    ViewSet for trainset performance metrics and analytics
    """
    queryset = TrainsetPerformanceMetrics.objects.select_related('trainset')
    serializer_class = TrainsetPerformanceMetricsSerializer
    permission_classes = [IsAuthenticated, IsOperatorOrSupervisor]
    authentication_classes = [TokenAuthentication]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['trainset']
    ordering_fields = ['date', 'on_time_performance', 'service_availability']
    ordering = ['-date']
    
    def get_queryset(self):
        """Filter queryset by date range and performance thresholds"""
        queryset = super().get_queryset()
        
        # Date range filtering
        start_date = self.request.query_params.get('start_date', None)
        end_date = self.request.query_params.get('end_date', None)
        
        if start_date:
            queryset = queryset.filter(date__gte=start_date)
        if end_date:
            queryset = queryset.filter(date__lte=end_date)
        
        # Performance threshold filtering
        min_otp = self.request.query_params.get('min_on_time_performance', None)
        if min_otp:
            queryset = queryset.filter(on_time_performance__gte=min_otp)
        
        min_availability = self.request.query_params.get('min_availability', None)
        if min_availability:
            queryset = queryset.filter(service_availability__gte=min_availability)
        
        return queryset
    
    @action(detail=False, methods=['get'])
    def fleet_performance_summary(self, request):
        """Get fleet-wide performance summary"""
        # Date range for analysis
        days = int(request.query_params.get('days', 30))
        start_date = timezone.now().date() - timedelta(days=days)
        
        metrics = self.get_queryset().filter(date__gte=start_date)
        
        # Aggregate performance metrics
        summary = metrics.aggregate(
            avg_on_time_performance=Avg('on_time_performance'),
            avg_service_availability=Avg('service_availability'),
            total_passenger_km=Sum('passenger_km'),
            total_energy_consumption=Sum('energy_consumption_kwh'),
            total_maintenance_events=Sum('unscheduled_maintenance_events'),
            total_maintenance_cost=Sum('maintenance_cost')
        )
        
        # Calculate fleet-level KPIs
        avg_energy_efficiency = metrics.aggregate(
            avg=Avg('energy_per_km')
        )['avg'] or 0
        
        # Performance by trainset
        trainset_performance = metrics.values(
            'trainset__trainset_number'
        ).annotate(
            avg_otp=Avg('on_time_performance'),
            avg_availability=Avg('service_availability'),
            total_failures=Sum('unscheduled_maintenance_events')
        ).order_by('-avg_otp')
        
        return Response({
            'analysis_period_days': days,
            'fleet_averages': {
                'on_time_performance': round(summary['avg_on_time_performance'] or 0, 2),
                'service_availability': round(summary['avg_service_availability'] or 0, 2),
                'energy_efficiency_kwh_per_km': round(avg_energy_efficiency, 4)
            },
            'fleet_totals': {
                'passenger_km': summary['total_passenger_km'] or 0,
                'energy_consumption_kwh': summary['total_energy_consumption'] or 0,
                'maintenance_events': summary['total_maintenance_events'] or 0,
                'maintenance_cost': summary['total_maintenance_cost'] or 0
            },
            'trainset_performance': list(trainset_performance)
        })
    
    @action(detail=False, methods=['get'])
    def performance_trends(self, request):
        """Get performance trends over time"""
        # Date range for analysis
        days = int(request.query_params.get('days', 90))
        start_date = timezone.now().date() - timedelta(days=days)
        
        # Daily fleet performance trends
        daily_trends = self.get_queryset().filter(
            date__gte=start_date
        ).values('date').annotate(
            avg_otp=Avg('on_time_performance'),
            avg_availability=Avg('service_availability'),
            total_failures=Sum('unscheduled_maintenance_events'),
            avg_energy_per_km=Avg('energy_per_km')
        ).order_by('date')
        
        return Response({
            'analysis_period_days': days,
            'daily_trends': list(daily_trends)
        })