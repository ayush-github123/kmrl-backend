import django_filters
from django.db.models import Q
from datetime import date, timedelta
from .models import (
    Depot, Track, StablingBay, ShuntingPlan, CleaningSlot, 
    DepotEvent, DepotEquipment
)


class DepotFilter(django_filters.FilterSet):
    """Filter for Depot model"""
    status = django_filters.MultipleChoiceFilter(
        choices=Depot.DEPOT_STATUS_CHOICES,
        help_text="Filter by depot status"
    )
    depot_type = django_filters.MultipleChoiceFilter(
        choices=Depot.DEPOT_TYPE_CHOICES,
        help_text="Filter by depot type"
    )
    min_capacity = django_filters.NumberFilter(
        field_name='max_trainset_capacity',
        lookup_expr='gte',
        help_text="Minimum trainset capacity"
    )
    max_capacity = django_filters.NumberFilter(
        field_name='max_trainset_capacity',
        lookup_expr='lte',
        help_text="Maximum trainset capacity"
    )
    has_maintenance = django_filters.BooleanFilter(
        field_name='has_maintenance_workshop',
        help_text="Filter depots with maintenance workshop"
    )
    has_washing = django_filters.BooleanFilter(
        field_name='has_washing_facility',
        help_text="Filter depots with washing facility"
    )
    operational_since = django_filters.DateFromToRangeFilter(
        help_text="Filter by operational date range"
    )
    
    class Meta:
        model = Depot
        fields = ['status', 'depot_type', 'is_24_hour_operation']


class TrackFilter(django_filters.FilterSet):
    """Filter for Track model"""
    depot = django_filters.ModelChoiceFilter(
        queryset=Depot.objects.all(),
        help_text="Filter by depot"
    )
    track_type = django_filters.MultipleChoiceFilter(
        choices=Track.TRACK_TYPE_CHOICES,
        help_text="Filter by track type"
    )
    status = django_filters.MultipleChoiceFilter(
        choices=Track.TRACK_STATUS_CHOICES,
        help_text="Filter by track status"
    )
    min_length = django_filters.NumberFilter(
        field_name='length_meters',
        lookup_expr='gte',
        help_text="Minimum track length in meters"
    )
    max_length = django_filters.NumberFilter(
        field_name='length_meters',
        lookup_expr='lte',
        help_text="Maximum track length in meters"
    )
    has_power = django_filters.BooleanFilter(
        method='filter_has_power',
        help_text="Filter tracks with power supply"
    )
    
    def filter_has_power(self, queryset, name, value):
        if value:
            return queryset.filter(
                Q(has_third_rail=True) | Q(has_overhead_line=True)
            )
        return queryset.filter(has_third_rail=False, has_overhead_line=False)
    
    class Meta:
        model = Track
        fields = ['depot', 'track_type', 'status', 'gauge_mm']


class StablingBayFilter(django_filters.FilterSet):
    """Filter for StablingBay model"""
    depot = django_filters.ModelChoiceFilter(
        queryset=Depot.objects.all(),
        help_text="Filter by depot"
    )
    track = django_filters.ModelChoiceFilter(
        queryset=Track.objects.all(),
        help_text="Filter by track"
    )
    status = django_filters.MultipleChoiceFilter(
        choices=StablingBay.BAY_STATUS_CHOICES,
        help_text="Filter by bay status"
    )
    available_only = django_filters.BooleanFilter(
        method='filter_available',
        help_text="Show only available bays"
    )
    occupied_only = django_filters.BooleanFilter(
        method='filter_occupied',
        help_text="Show only occupied bays"
    )
    priority_level = django_filters.NumberFilter(
        help_text="Filter by priority level"
    )
    min_priority = django_filters.NumberFilter(
        field_name='priority_level',
        lookup_expr='gte',
        help_text="Minimum priority level"
    )
    max_priority = django_filters.NumberFilter(
        field_name='priority_level',
        lookup_expr='lte',
        help_text="Maximum priority level"
    )
    is_cleaning_bay = django_filters.BooleanFilter(
        help_text="Filter cleaning bays"
    )
    has_trainset = django_filters.BooleanFilter(
        method='filter_has_trainset',
        help_text="Filter bays with assigned trainset"
    )
    trainset_due_departure = django_filters.BooleanFilter(
        method='filter_due_departure',
        help_text="Filter bays with trainsets due for departure"
    )
    
    def filter_available(self, queryset, name, value):
        if value:
            return queryset.filter(status='AVAILABLE')
        return queryset
    
    def filter_occupied(self, queryset, name, value):
        if value:
            return queryset.filter(status='OCCUPIED')
        return queryset
    
    def filter_has_trainset(self, queryset, name, value):
        if value:
            return queryset.filter(current_trainset__isnull=False)
        return queryset.filter(current_trainset__isnull=True)
    
    def filter_due_departure(self, queryset, name, value):
        if value:
            from django.utils import timezone
            now = timezone.now()
            return queryset.filter(
                expected_departure__lte=now,
                current_trainset__isnull=False
            )
        return queryset
    
    class Meta:
        model = StablingBay
        fields = ['depot', 'track', 'status', 'priority_level', 'is_cleaning_bay']


class ShuntingPlanFilter(django_filters.FilterSet):
    """Filter for ShuntingPlan model"""
    depot = django_filters.ModelChoiceFilter(
        queryset=Depot.objects.all(),
        help_text="Filter by depot"
    )
    status = django_filters.MultipleChoiceFilter(
        choices=ShuntingPlan.PLAN_STATUS_CHOICES,
        help_text="Filter by plan status"
    )
    plan_type = django_filters.MultipleChoiceFilter(
        choices=ShuntingPlan.PLAN_TYPE_CHOICES,
        help_text="Filter by plan type"
    )
    planned_date = django_filters.DateFromToRangeFilter(
        field_name='planned_start_time__date',
        help_text="Filter by planned execution date range"
    )
    assigned_operator = django_filters.ModelChoiceFilter(
        queryset=None,  # Will be set in __init__
        help_text="Filter by assigned operator"
    )
    supervisor = django_filters.ModelChoiceFilter(
        queryset=None,  # Will be set in __init__
        help_text="Filter by supervisor"
    )
    active_plans = django_filters.BooleanFilter(
        method='filter_active_plans',
        help_text="Show only active plans (approved or in progress)"
    )
    pending_approval = django_filters.BooleanFilter(
        method='filter_pending_approval',
        help_text="Show only plans pending approval"
    )
    min_complexity = django_filters.NumberFilter(
        field_name='complexity_score',
        lookup_expr='gte',
        help_text="Minimum complexity score"
    )
    max_complexity = django_filters.NumberFilter(
        field_name='complexity_score',
        lookup_expr='lte',
        help_text="Maximum complexity score"
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth import get_user_model
        User = get_user_model()
        self.filters['assigned_operator'].queryset = User.objects.filter(is_active=True)
        self.filters['supervisor'].queryset = User.objects.filter(is_active=True)
    
    def filter_active_plans(self, queryset, name, value):
        if value:
            return queryset.filter(status__in=['APPROVED', 'IN_PROGRESS'])
        return queryset
    
    def filter_pending_approval(self, queryset, name, value):
        if value:
            return queryset.filter(status='DRAFT')
        return queryset
    
    class Meta:
        model = ShuntingPlan
        fields = ['depot', 'status', 'plan_type', 'assigned_operator', 'supervisor']


class CleaningSlotFilter(django_filters.FilterSet):
    """Filter for CleaningSlot model"""
    depot = django_filters.ModelChoiceFilter(
        queryset=Depot.objects.all(),
        help_text="Filter by depot"
    )
    cleaning_bay = django_filters.ModelChoiceFilter(
        queryset=StablingBay.objects.filter(is_cleaning_bay=True),
        help_text="Filter by cleaning bay"
    )
    slot_date = django_filters.DateFromToRangeFilter(
        help_text="Filter by slot date range"
    )
    status = django_filters.MultipleChoiceFilter(
        choices=CleaningSlot.SLOT_STATUS_CHOICES,
        help_text="Filter by slot status"
    )
    cleaning_type = django_filters.MultipleChoiceFilter(
        choices=CleaningSlot.CLEANING_TYPE_CHOICES,
        help_text="Filter by cleaning type"
    )
    assigned_trainset = django_filters.ModelChoiceFilter(
        queryset=None,  # Will be set in __init__
        help_text="Filter by assigned trainset"
    )
    team_leader = django_filters.ModelChoiceFilter(
        queryset=None,  # Will be set in __init__
        help_text="Filter by team leader"
    )
    available_slots = django_filters.BooleanFilter(
        method='filter_available_slots',
        help_text="Show only available slots"
    )
    today_slots = django_filters.BooleanFilter(
        method='filter_today_slots',
        help_text="Show only today's slots"
    )
    upcoming_slots = django_filters.BooleanFilter(
        method='filter_upcoming_slots',
        help_text="Show upcoming slots (next 7 days)"
    )
    min_duration = django_filters.NumberFilter(
        field_name='estimated_duration_minutes',
        lookup_expr='gte',
        help_text="Minimum duration in minutes"
    )
    max_duration = django_filters.NumberFilter(
        field_name='estimated_duration_minutes',
        lookup_expr='lte',
        help_text="Maximum duration in minutes"
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from fleet_management.models import Trainset
        from django.contrib.auth import get_user_model
        User = get_user_model()
        self.filters['assigned_trainset'].queryset = Trainset.objects.all()
        self.filters['team_leader'].queryset = User.objects.filter(is_active=True)
    
    def filter_available_slots(self, queryset, name, value):
        if value:
            return queryset.filter(status='AVAILABLE')
        return queryset
    
    def filter_today_slots(self, queryset, name, value):
        if value:
            return queryset.filter(slot_date=date.today())
        return queryset
    
    def filter_upcoming_slots(self, queryset, name, value):
        if value:
            end_date = date.today() + timedelta(days=7)
            return queryset.filter(slot_date__range=[date.today(), end_date])
        return queryset
    
    class Meta:
        model = CleaningSlot
        fields = ['depot', 'cleaning_bay', 'status', 'cleaning_type', 'assigned_trainset']


class DepotEventFilter(django_filters.FilterSet):
    """Filter for DepotEvent model"""
    depot = django_filters.ModelChoiceFilter(
        queryset=Depot.objects.all(),
        help_text="Filter by depot"
    )
    event_type = django_filters.MultipleChoiceFilter(
        choices=DepotEvent.EVENT_TYPE_CHOICES,
        help_text="Filter by event type"
    )
    severity = django_filters.MultipleChoiceFilter(
        choices=DepotEvent.SEVERITY_CHOICES,
        help_text="Filter by severity level"
    )
    trainset = django_filters.ModelChoiceFilter(
        queryset=None,  # Will be set in __init__
        help_text="Filter by associated trainset"
    )
    event_date = django_filters.DateFromToRangeFilter(
        field_name='event_datetime__date',
        help_text="Filter by event date range"
    )
    is_resolved = django_filters.BooleanFilter(
        help_text="Filter by resolution status"
    )
    reported_by = django_filters.ModelChoiceFilter(
        queryset=None,  # Will be set in __init__
        help_text="Filter by reporter"
    )
    handled_by = django_filters.ModelChoiceFilter(
        queryset=None,  # Will be set in __init__
        help_text="Filter by handler"
    )
    active_incidents = django_filters.BooleanFilter(
        method='filter_active_incidents',
        help_text="Show only active high/critical incidents"
    )
    recent_events = django_filters.BooleanFilter(
        method='filter_recent_events',
        help_text="Show events from last 24 hours"
    )
    follow_up_required = django_filters.BooleanFilter(
        help_text="Filter events requiring follow-up"
    )
    service_impact = django_filters.MultipleChoiceFilter(
        choices=[
            ('NONE', 'No Impact'),
            ('MINOR', 'Minor Delay'),
            ('MODERATE', 'Moderate Impact'),
            ('MAJOR', 'Major Disruption'),
        ],
        help_text="Filter by service impact level"
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from fleet_management.models import Trainset
        from django.contrib.auth import get_user_model
        User = get_user_model()
        self.filters['trainset'].queryset = Trainset.objects.all()
        self.filters['reported_by'].queryset = User.objects.filter(is_active=True)
        self.filters['handled_by'].queryset = User.objects.filter(is_active=True)
    
    def filter_active_incidents(self, queryset, name, value):
        if value:
            return queryset.filter(
                is_resolved=False,
                severity__in=['HIGH', 'CRITICAL']
            )
        return queryset
    
    def filter_recent_events(self, queryset, name, value):
        if value:
            from django.utils import timezone
            yesterday = timezone.now() - timedelta(hours=24)
            return queryset.filter(event_datetime__gte=yesterday)
        return queryset
    
    class Meta:
        model = DepotEvent
        fields = ['depot', 'event_type', 'severity', 'is_resolved', 'follow_up_required']


class DepotEquipmentFilter(django_filters.FilterSet):
    """Filter for DepotEquipment model"""
    depot = django_filters.ModelChoiceFilter(
        queryset=Depot.objects.all(),
        help_text="Filter by depot"
    )
    equipment_type = django_filters.MultipleChoiceFilter(
        choices=DepotEquipment.EQUIPMENT_TYPE_CHOICES,
        help_text="Filter by equipment type"
    )
    status = django_filters.MultipleChoiceFilter(
        choices=DepotEquipment.EQUIPMENT_STATUS_CHOICES,
        help_text="Filter by equipment status"
    )
    track = django_filters.ModelChoiceFilter(
        queryset=Track.objects.all(),
        help_text="Filter by track location"
    )
    manufacturer = django_filters.CharFilter(
        lookup_expr='icontains',
        help_text="Filter by manufacturer name"
    )
    maintenance_due = django_filters.BooleanFilter(
        method='filter_maintenance_due',
        help_text="Show equipment due for maintenance"
    )
    maintenance_overdue = django_filters.BooleanFilter(
        method='filter_maintenance_overdue',
        help_text="Show equipment overdue for maintenance"
    )
    critical_condition = django_filters.BooleanFilter(
        method='filter_critical_condition',
        help_text="Show equipment in critical condition"
    )
    min_condition_score = django_filters.NumberFilter(
        field_name='condition_score',
        lookup_expr='gte',
        help_text="Minimum condition score"
    )
    max_condition_score = django_filters.NumberFilter(
        field_name='condition_score',
        lookup_expr='lte',
        help_text="Maximum condition score"
    )
    operator_assigned = django_filters.ModelChoiceFilter(
        queryset=None,  # Will be set in __init__
        help_text="Filter by assigned operator"
    )
    maintenance_contact = django_filters.ModelChoiceFilter(
        queryset=None,  # Will be set in __init__
        help_text="Filter by maintenance contact"
    )
    installation_date = django_filters.DateFromToRangeFilter(
        help_text="Filter by installation date range"
    )
    warranty_status = django_filters.BooleanFilter(
        method='filter_warranty_status',
        help_text="Filter by warranty status (True=under warranty)"
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth import get_user_model
        User = get_user_model()
        self.filters['operator_assigned'].queryset = User.objects.filter(is_active=True)
        self.filters['maintenance_contact'].queryset = User.objects.filter(is_active=True)
    
    def filter_maintenance_due(self, queryset, name, value):
        if value:
            cutoff_date = date.today() + timedelta(days=7)
            return queryset.filter(
                next_maintenance_due__lte=cutoff_date,
                status='OPERATIONAL'
            )
        return queryset
    
    def filter_maintenance_overdue(self, queryset, name, value):
        if value:
            return queryset.filter(
                next_maintenance_due__lt=date.today(),
                status='OPERATIONAL'
            )
        return queryset
    
    def filter_critical_condition(self, queryset, name, value):
        if value:
            return queryset.filter(
                Q(condition_score__lt=30) | 
                Q(status__in=['OUT_OF_SERVICE', 'MAINTENANCE'])
            )
        return queryset
    
    def filter_warranty_status(self, queryset, name, value):
        today = date.today()
        if value:
            return queryset.filter(
                warranty_expiry__isnull=False,
                warranty_expiry__gt=today
            )
        else:
            return queryset.filter(
                Q(warranty_expiry__isnull=True) | 
                Q(warranty_expiry__lte=today)
            )
    
    class Meta:
        model = DepotEquipment
        fields = ['depot', 'equipment_type', 'status', 'manufacturer']


# Custom filter for date-based queries
class DateRangeFilter(django_filters.FilterSet):
    """Common date range filters"""
    start_date = django_filters.DateFilter(
        method='filter_start_date',
        help_text="Start date for filtering"
    )
    end_date = django_filters.DateFilter(
        method='filter_end_date',
        help_text="End date for filtering"
    )
    last_7_days = django_filters.BooleanFilter(
        method='filter_last_7_days',
        help_text="Filter records from last 7 days"
    )
    last_30_days = django_filters.BooleanFilter(
        method='filter_last_30_days',
        help_text="Filter records from last 30 days"
    )
    this_month = django_filters.BooleanFilter(
        method='filter_this_month',
        help_text="Filter records from current month"
    )
    
    def filter_start_date(self, queryset, name, value):
        # Override in subclass with appropriate field
        return queryset
    
    def filter_end_date(self, queryset, name, value):
        # Override in subclass with appropriate field
        return queryset
    
    def filter_last_7_days(self, queryset, name, value):
        if value:
            start_date = date.today() - timedelta(days=7)
            return self._filter_date_range(queryset, start_date, date.today())
        return queryset
    
    def filter_last_30_days(self, queryset, name, value):
        if value:
            start_date = date.today() - timedelta(days=30)
            return self._filter_date_range(queryset, start_date, date.today())
        return queryset
    
    def filter_this_month(self, queryset, name, value):
        if value:
            today = date.today()
            start_date = today.replace(day=1)
            return self._filter_date_range(queryset, start_date, today)
        return queryset
    
    def _filter_date_range(self, queryset, start_date, end_date):
        # Override in subclass with appropriate field
        return queryset


# Performance-related filters
class PerformanceFilter(django_filters.FilterSet):
    """Common performance-based filters"""
    high_performance = django_filters.BooleanFilter(
        method='filter_high_performance',
        help_text="Filter high-performance items"
    )
    low_performance = django_filters.BooleanFilter(
        method='filter_low_performance',
        help_text="Filter low-performance items"
    )
    above_threshold = django_filters.NumberFilter(
        method='filter_above_threshold',
        help_text="Filter items above specified threshold"
    )
    below_threshold = django_filters.NumberFilter(
        method='filter_below_threshold',
        help_text="Filter items below specified threshold"
    )
    
    def filter_high_performance(self, queryset, name, value):
        # Override in subclass with appropriate logic
        return queryset
    
    def filter_low_performance(self, queryset, name, value):
        # Override in subclass with appropriate logic
        return queryset
    
    def filter_above_threshold(self, queryset, name, value):
        # Override in subclass with appropriate field and logic
        return queryset
    
    def filter_below_threshold(self, queryset, name, value):
        # Override in subclass with appropriate field and logic
        return queryset