from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
from django.db.models import Q, Count, Avg, Sum, F
from datetime import date, datetime, timedelta
from decimal import Decimal

from .models import (
    Depot, Track, StablingBay, BayGeometry, ShuntingPlan, ShuntingMovement,
    CleaningSlot, DepotUtilization, DepotEvent, DepotEquipment
)
from .serializers import (
    DepotSerializer, TrackSerializer, StablingBaySerializer, BayGeometrySerializer,
    ShuntingPlanSerializer, ShuntingMovementSerializer, CleaningSlotSerializer,
    DepotUtilizationSerializer, DepotEventSerializer, DepotEquipmentSerializer,
    DepotSummarySerializer, BayOccupancySerializer, ShuntingOperationSummarySerializer,
    CleaningScheduleSummarySerializer
)
from depot_management.filters import (
    DepotFilter, TrackFilter, StablingBayFilter, ShuntingPlanFilter,
    CleaningSlotFilter, DepotEventFilter, DepotEquipmentFilter
)


class DepotViewSet(viewsets.ModelViewSet):
    """ViewSet for managing depots"""
    queryset = Depot.objects.all()
    serializer_class = DepotSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = DepotFilter
    search_fields = ['code', 'name', 'location']
    ordering_fields = ['code', 'name', 'max_trainset_capacity', 'created_at']
    ordering = ['code']
    
    @action(detail=True, methods=['get'])
    def summary(self, request, pk=None):
        """Get depot summary statistics"""
        depot = self.get_object()
        
        # Calculate summary statistics
        stabling_bays = depot.stabling_bays.all()
        occupied_bays = stabling_bays.filter(assigned_trainset__isnull=False)
        blocked_bays = stabling_bays.filter(status='BLOCKED')
        
        today = date.today()
        today_events = depot.events.filter(event_datetime__date=today)
        
        summary_data = {
            'depot_id': depot.id,
            'depot_name': depot.name,
            'total_capacity': depot.max_trainset_capacity,
            'current_occupancy': depot.current_occupancy,
            'occupancy_percentage': depot.occupancy_percentage,
            'available_bays': stabling_bays.filter(status='AVAILABLE').count(),
            'blocked_bays': blocked_bays.count(),
            'trains_in_depot': occupied_bays.count(),
            'active_cleaning_slots': depot.cleaning_slots.filter(
                slot_date=today, 
                status__in=['BOOKED', 'IN_PROGRESS']
            ).count(),
            'pending_shunting_operations': depot.shunting_plans.filter(
                status__in=['APPROVED', 'IN_PROGRESS']
            ).count(),
            'equipment_issues': depot.equipment.filter(
                status__in=['MAINTENANCE', 'OUT_OF_SERVICE']
            ).count(),
            'today_arrivals': today_events.filter(event_type='ARRIVAL').count(),
            'today_departures': today_events.filter(event_type='DEPARTURE').count(),
        }
        
        serializer = DepotSummarySerializer(summary_data)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def bay_occupancy(self, request, pk=None):
        """Get real-time bay occupancy status"""
        depot = self.get_object()
        bays = depot.stabling_bays.select_related('track', 'assigned_trainset').all()
        
        bay_data = []
        for bay in bays:
            bay_info = {
                'bay_id': bay.id,
                'bay_number': bay.bay_number,
                'track_number': bay.track.track_number,
                'status': bay.status,
                'assigned_trainset': bay.assigned_trainset.trainset_number if bay.assigned_trainset else None,
                'assigned_since': bay.assigned_since,
                'expected_departure': bay.expected_departure,
                'priority_level': bay.priority_level,
                'is_cleaning_bay': bay.is_cleaning_bay,
            }
            bay_data.append(bay_info)
        
        serializer = BayOccupancySerializer(bay_data, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def utilization_trends(self, request, pk=None):
        """Get utilization trends for the last 30 days"""
        depot = self.get_object()
        end_date = date.today()
        start_date = end_date - timedelta(days=30)
        
        utilization_data = depot.utilization_records.filter(
            date__range=[start_date, end_date]
        ).values(
            'date', 'shift', 'occupancy_rate', 'efficiency_score',
            'total_arrivals', 'total_departures'
        ).order_by('date', 'shift')
        
        return Response(list(utilization_data))


class TrackViewSet(viewsets.ModelViewSet):
    """ViewSet for managing tracks"""
    queryset = Track.objects.select_related('depot').all()
    serializer_class = TrackSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = TrackFilter
    search_fields = ['track_number', 'depot__name']
    ordering_fields = ['depot', 'track_number', 'track_type', 'length_meters']
    ordering = ['depot', 'track_number']


class StablingBayViewSet(viewsets.ModelViewSet):
    """ViewSet for managing stabling bays"""
    queryset = StablingBay.objects.select_related('depot', 'track', 'assigned_trainset').all()
    serializer_class = StablingBaySerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = StablingBayFilter
    search_fields = ['bay_number', 'depot__name', 'track__track_number']
    ordering_fields = ['depot', 'track', 'position_on_track', 'priority_level']
    ordering = ['depot', 'track', 'position_on_track']
    
    @action(detail=False, methods=['get'])
    def available(self, request):
        """Get all available bays"""
        available_bays = self.get_queryset().filter(status='AVAILABLE')
        serializer = self.get_serializer(available_bays, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def occupied(self, request):
        """Get all occupied bays"""
        occupied_bays = self.get_queryset().filter(status='OCCUPIED')
        serializer = self.get_serializer(occupied_bays, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def assign_trainset(self, request, pk=None):
        """Assign a trainset to this bay"""
        bay = self.get_object()
        trainset_id = request.data.get('trainset_id')
        expected_departure = request.data.get('expected_departure')
        
        if not trainset_id:
            return Response(
                {'error': 'trainset_id is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from fleet_management.models import Trainset
            trainset = Trainset.objects.get(id=trainset_id)
            
            if bay.status != 'AVAILABLE':
                return Response(
                    {'error': 'Bay is not available'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Parse expected_departure if provided
            if expected_departure:
                expected_departure = datetime.fromisoformat(expected_departure.replace('Z', '+00:00'))
            
            bay.assign_trainset(trainset, expected_departure)
            
            serializer = self.get_serializer(bay)
            return Response(serializer.data)
            
        except Trainset.DoesNotExist:
            return Response(
                {'error': 'Trainset not found'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def release_trainset(self, request, pk=None):
        """Release the trainset from this bay"""
        bay = self.get_object()
        
        if not bay.assigned_trainset:
            return Response(
                {'error': 'No trainset assigned to this bay'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        bay.release_trainset()
        
        serializer = self.get_serializer(bay)
        return Response(serializer.data)


class BayGeometryViewSet(viewsets.ModelViewSet):
    """ViewSet for managing bay geometry relationships"""
    queryset = BayGeometry.objects.select_related('depot', 'from_bay', 'to_bay').all()
    serializer_class = BayGeometrySerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    ordering_fields = ['movement_time_minutes', 'complexity_score']
    ordering = ['depot', 'from_bay', 'to_bay']


class ShuntingPlanViewSet(viewsets.ModelViewSet):
    """ViewSet for managing shunting plans"""
    queryset = ShuntingPlan.objects.select_related(
        'depot', 'assigned_operator', 'supervisor', 'approved_by', 'created_by'
    ).prefetch_related('movements').all()
    serializer_class = ShuntingPlanSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = ShuntingPlanFilter
    search_fields = ['plan_name', 'depot__name']
    ordering_fields = ['planned_start_time', 'status', 'complexity_score']
    ordering = ['-planned_start_time']
    
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve a shunting plan"""
        plan = self.get_object()
        
        if plan.status != 'DRAFT':
            return Response(
                {'error': 'Only draft plans can be approved'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        plan.approve(request.user)
        
        serializer = self.get_serializer(plan)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def start_execution(self, request, pk=None):
        """Start executing the shunting plan"""
        plan = self.get_object()
        
        if plan.status != 'APPROVED':
            return Response(
                {'error': 'Only approved plans can be started'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        plan.start_execution()
        
        serializer = self.get_serializer(plan)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def complete_execution(self, request, pk=None):
        """Complete the shunting plan execution"""
        plan = self.get_object()
        
        if plan.status != 'IN_PROGRESS':
            return Response(
                {'error': 'Only in-progress plans can be completed'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Check if all movements are completed
        pending_movements = plan.movements.exclude(status='COMPLETED').count()
        if pending_movements > 0:
            return Response(
                {'error': f'{pending_movements} movements are still pending'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        plan.complete_execution()
        
        serializer = self.get_serializer(plan)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def movements_summary(self, request, pk=None):
        """Get summary of movements within this plan"""
        plan = self.get_object()
        movements = plan.movements.select_related('trainset', 'from_bay', 'to_bay').all()
        
        summary_data = []
        for movement in movements:
            movement_info = {
                'movement_id': movement.id,
                'sequence_number': movement.sequence_number,
                'trainset': movement.trainset.trainset_number,
                'from_bay': movement.from_bay.bay_number,
                'to_bay': movement.to_bay.bay_number,
                'status': movement.status,
                'can_start': movement.can_start(),
                'planned_start_time': movement.planned_start_time,
                'actual_start_time': movement.actual_start_time,
                'estimated_duration': movement.estimated_duration_minutes,
                'actual_duration': movement.actual_duration_minutes,
            }
            summary_data.append(movement_info)
        
        return Response(summary_data)


class ShuntingMovementViewSet(viewsets.ModelViewSet):
    """ViewSet for managing individual shunting movements"""
    queryset = ShuntingMovement.objects.select_related(
        'shunting_plan', 'trainset', 'from_bay', 'to_bay'
    ).all()
    serializer_class = ShuntingMovementSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    ordering_fields = ['planned_start_time', 'sequence_number', 'status']
    ordering = ['shunting_plan', 'sequence_number']
    
    @action(detail=True, methods=['post'])
    def start_movement(self, request, pk=None):
        """Start a movement"""
        movement = self.get_object()
        
        if movement.start_movement():
            serializer = self.get_serializer(movement)
            return Response(serializer.data)
        else:
            return Response(
                {'error': 'Movement cannot be started - dependencies not completed'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def complete_movement(self, request, pk=None):
        """Complete a movement"""
        movement = self.get_object()
        notes = request.data.get('notes', '')
        
        if movement.status != 'IN_PROGRESS':
            return Response(
                {'error': 'Only in-progress movements can be completed'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        movement.complete_movement(notes)
        
        serializer = self.get_serializer(movement)
        return Response(serializer.data)


class CleaningSlotViewSet(viewsets.ModelViewSet):
    """ViewSet for managing cleaning slots"""
    queryset = CleaningSlot.objects.select_related(
        'depot', 'cleaning_bay', 'assigned_trainset', 'team_leader', 'created_by'
    ).all()
    serializer_class = CleaningSlotSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = CleaningSlotFilter
    search_fields = ['cleaning_bay__bay_number', 'assigned_trainset__trainset_number', 'assigned_team']
    ordering_fields = ['slot_date', 'start_time', 'cleaning_type', 'status']
    ordering = ['slot_date', 'start_time']
    
    @action(detail=False, methods=['get'])
    def available_slots(self, request):
        """Get available cleaning slots"""
        available_slots = self.get_queryset().filter(status='AVAILABLE')
        serializer = self.get_serializer(available_slots, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def today_schedule(self, request):
        """Get today's cleaning schedule"""
        today = date.today()
        today_slots = self.get_queryset().filter(slot_date=today)
        
        schedule_data = []
        for slot in today_slots:
            slot_info = {
                'slot_id': slot.id,
                'cleaning_bay': slot.cleaning_bay.bay_number,
                'slot_date': slot.slot_date,
                'start_time': slot.start_time,
                'end_time': slot.end_time,
                'cleaning_type': slot.cleaning_type,
                'assigned_trainset': slot.assigned_trainset.trainset_number if slot.assigned_trainset else None,
                'status': slot.status,
                'team_leader': slot.team_leader.get_full_name() if slot.team_leader else None,
            }
            schedule_data.append(slot_info)
        
        serializer = CleaningScheduleSummarySerializer(schedule_data, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def book_slot(self, request, pk=None):
        """Book a cleaning slot for a trainset"""
        slot = self.get_object()
        trainset_id = request.data.get('trainset_id')
        team_leader_id = request.data.get('team_leader_id')
        
        if slot.status != 'AVAILABLE':
            return Response(
                {'error': 'Slot is not available'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from fleet_management.models import Trainset
            from django.contrib.auth import get_user_model
            User = get_user_model()
            
            trainset = Trainset.objects.get(id=trainset_id)
            team_leader = None
            if team_leader_id:
                team_leader = User.objects.get(id=team_leader_id)
            
            slot.book_slot(trainset, team_leader)
            
            serializer = self.get_serializer(slot)
            return Response(serializer.data)
            
        except Trainset.DoesNotExist:
            return Response(
                {'error': 'Trainset not found'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        except User.DoesNotExist:
            return Response(
                {'error': 'Team leader not found'}, 
                status=status.HTTP_404_NOT_FOUND
            )
    
    @action(detail=True, methods=['post'])
    def start_cleaning(self, request, pk=None):
        """Start the cleaning operation"""
        slot = self.get_object()
        
        if slot.status != 'BOOKED':
            return Response(
                {'error': 'Only booked slots can be started'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        slot.start_cleaning()
        
        serializer = self.get_serializer(slot)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def complete_cleaning(self, request, pk=None):
        """Complete the cleaning operation"""
        slot = self.get_object()
        quality_score = request.data.get('quality_score')
        notes = request.data.get('notes', '')
        
        if slot.status != 'IN_PROGRESS':
            return Response(
                {'error': 'Only in-progress cleaning can be completed'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        slot.complete_cleaning(quality_score, notes)
        
        serializer = self.get_serializer(slot)
        return Response(serializer.data)


class DepotUtilizationViewSet(viewsets.ModelViewSet):
    """ViewSet for managing depot utilization records"""
    queryset = DepotUtilization.objects.select_related('depot', 'created_by').all()
    serializer_class = DepotUtilizationSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    ordering_fields = ['date', 'occupancy_rate', 'efficiency_score']
    ordering = ['-date', 'shift']
    
    @action(detail=False, methods=['get'])
    def performance_summary(self, request):
        """Get performance summary across all depots"""
        days = int(request.query_params.get('days', 7))
        end_date = date.today()
        start_date = end_date - timedelta(days=days)
        
        summary = self.get_queryset().filter(
            date__range=[start_date, end_date]
        ).aggregate(
            avg_occupancy=Avg('occupancy_rate'),
            avg_efficiency=Avg('efficiency_score'),
            total_arrivals=Sum('total_arrivals'),
            total_departures=Sum('total_departures'),
            total_incidents=Sum('safety_incidents'),
            total_failures=Sum('equipment_failures'),
        )
        
        return Response(summary)


class DepotEventViewSet(viewsets.ModelViewSet):
    """ViewSet for managing depot events"""
    queryset = DepotEvent.objects.select_related(
        'depot', 'trainset', 'stabling_bay', 'track', 'reported_by', 'handled_by'
    ).all()
    serializer_class = DepotEventSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = DepotEventFilter
    search_fields = ['title', 'description', 'depot__name', 'trainset__trainset_number']
    ordering_fields = ['event_datetime', 'severity', 'event_type']
    ordering = ['-event_datetime']
    
    @action(detail=False, methods=['get'])
    def active_incidents(self, request):
        """Get all active incidents"""
        active_incidents = self.get_queryset().filter(
            is_resolved=False,
            severity__in=['HIGH', 'CRITICAL']
        )
        serializer = self.get_serializer(active_incidents, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def resolve_event(self, request, pk=None):
        """Resolve an event"""
        event = self.get_object()
        notes = request.data.get('notes', '')
        
        if event.is_resolved:
            return Response(
                {'error': 'Event is already resolved'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        event.resolve_event(request.user, notes)
        
        serializer = self.get_serializer(event)
        return Response(serializer.data)


class DepotEquipmentViewSet(viewsets.ModelViewSet):
    """ViewSet for managing depot equipment"""
    queryset = DepotEquipment.objects.select_related(
        'depot', 'track', 'stabling_bay', 'operator_assigned', 'maintenance_contact', 'created_by'
    ).all()
    serializer_class = DepotEquipmentSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = DepotEquipmentFilter
    search_fields = ['equipment_id', 'name', 'manufacturer', 'model_number']
    ordering_fields = ['equipment_type', 'status', 'next_maintenance_due', 'condition_score']
    ordering = ['depot', 'equipment_type', 'name']
    
    @action(detail=False, methods=['get'])
    def maintenance_due(self, request):
        """Get equipment due for maintenance"""
        days = int(request.query_params.get('days', 7))
        cutoff_date = date.today() + timedelta(days=days)
        
        due_equipment = self.get_queryset().filter(
            next_maintenance_due__lte=cutoff_date,
            status='OPERATIONAL'
        )
        
        serializer = self.get_serializer(due_equipment, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def equipment_status_summary(self, request):
        """Get summary of equipment status"""
        summary = self.get_queryset().values('equipment_type', 'status').annotate(
            count=Count('id')
        ).order_by('equipment_type', 'status')
        
        return Response(list(summary))
    
    @action(detail=False, methods=['get'])
    def critical_equipment(self, request):
        """Get equipment with critical status or low condition scores"""
        critical_equipment = self.get_queryset().filter(
            Q(status__in=['OUT_OF_SERVICE', 'MAINTENANCE']) | 
            Q(condition_score__lt=30)
        )
        
        serializer = self.get_serializer(critical_equipment, many=True)
        return Response(serializer.data)