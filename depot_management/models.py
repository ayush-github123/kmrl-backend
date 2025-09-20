from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
import uuid
from decimal import Decimal

User = get_user_model()

class Depot(models.Model):
    """
    Main depot facility - currently 1, planned expansion to 2 by 2027
    """
    DEPOT_STATUS_CHOICES = [
        ('OPERATIONAL', 'Operational'),
        ('UNDER_CONSTRUCTION', 'Under Construction'),
        ('PLANNED', 'Planned'),
        ('MAINTENANCE', 'Under Maintenance'),
        ('DECOMMISSIONED', 'Decommissioned'),
    ]
    
    DEPOT_TYPE_CHOICES = [
        ('MAIN', 'Main Depot'),
        ('SATELLITE', 'Satellite Depot'),
        ('STABLING_ONLY', 'Stabling Only'),
        ('MAINTENANCE_ONLY', 'Maintenance Only'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=20, unique=True, help_text="Depot identifier code (e.g., KMRL-DEPOT-01)")
    name = models.CharField(max_length=100, help_text="Depot name")
    depot_type = models.CharField(max_length=20, choices=DEPOT_TYPE_CHOICES, default='MAIN')
    status = models.CharField(max_length=20, choices=DEPOT_STATUS_CHOICES, default='OPERATIONAL')
    
    # Location and capacity
    location = models.CharField(max_length=200, help_text="Physical address/location")
    latitude = models.DecimalField(max_digits=10, decimal_places=8, null=True, blank=True)
    longitude = models.DecimalField(max_digits=11, decimal_places=8, null=True, blank=True)
    total_area_sqm = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    max_trainset_capacity = models.PositiveIntegerField(help_text="Maximum number of trainsets that can be accommodated")
    
    # Operational details
    operational_since = models.DateField(null=True, blank=True)
    operating_hours_start = models.TimeField(default='00:00')
    operating_hours_end = models.TimeField(default='23:59')
    is_24_hour_operation = models.BooleanField(default=True)
    
    # Contact information
    contact_person = models.CharField(max_length=100, blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    contact_email = models.EmailField(blank=True)
    
    # Facilities available
    has_maintenance_workshop = models.BooleanField(default=True)
    has_inspection_bay_line = models.BooleanField(default=True)
    has_washing_facility = models.BooleanField(default=True)
    has_fueling_station = models.BooleanField(default=False)
    has_wheel_profiling = models.BooleanField(default=True)
    has_heavy_maintenance = models.BooleanField(default=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_depots')
    
    class Meta:
        db_table = 'depot_management_depot'
        ordering = ['code']
        indexes = [
            models.Index(fields=['code']),
            models.Index(fields=['status']),
        ]
    
    def __str__(self):
        return f"{self.code} - {self.name}"
    
    @property
    def current_occupancy(self):
        """Calculate current occupancy based on active stabling bay assignments"""
        return self.stabling_bays.filter(assigned_trainset__isnull=False).count()
    
    @property
    def occupancy_percentage(self):
        """Calculate occupancy as percentage"""
        if self.max_trainset_capacity > 0:
            return (self.current_occupancy / self.max_trainset_capacity) * 100
        return 0


class Track(models.Model):
    """
    Individual tracks within the depot
    """
    TRACK_TYPE_CHOICES = [
        ('STABLING', 'Stabling Track'),
        ('MAINTENANCE', 'Maintenance Track'),
        ('INSPECTION', 'Inspection Track'),
        ('WASHING', 'Washing Track'),
        ('TRANSFER', 'Transfer Track'),
        ('APPROACH', 'Approach Track'),
        ('DEPARTURE', 'Departure Track'),
    ]
    
    TRACK_STATUS_CHOICES = [
        ('ACTIVE', 'Active'),
        ('BLOCKED', 'Blocked'),
        ('MAINTENANCE', 'Under Maintenance'),
        ('OUT_OF_SERVICE', 'Out of Service'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    depot = models.ForeignKey(Depot, on_delete=models.CASCADE, related_name='tracks')
    track_number = models.CharField(max_length=20, help_text="Track identifier (e.g., T-01, M-01)")
    track_type = models.CharField(max_length=20, choices=TRACK_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=TRACK_STATUS_CHOICES, default='ACTIVE')
    
    # Physical characteristics
    length_meters = models.DecimalField(max_digits=8, decimal_places=2)
    gauge_mm = models.PositiveIntegerField(default=1435, help_text="Track gauge in millimeters")
    max_trainsets = models.PositiveIntegerField(default=1, help_text="Maximum trainsets that can fit")
    
    # Electrical systems
    has_third_rail = models.BooleanField(default=True)
    has_overhead_line = models.BooleanField(default=False)
    power_supply_voltage = models.PositiveIntegerField(default=750, help_text="Power supply voltage")
    
    # Safety and signaling
    has_track_circuits = models.BooleanField(default=True)
    has_signal_system = models.BooleanField(default=True)
    has_emergency_brake = models.BooleanField(default=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'depot_management_track'
        unique_together = ['depot', 'track_number']
        ordering = ['depot', 'track_number']
        indexes = [
            models.Index(fields=['depot', 'track_type']),
            models.Index(fields=['status']),
        ]
    
    def __str__(self):
        return f"{self.depot.code} - {self.track_number} ({self.track_type})"


class StablingBay(models.Model):
    """
    Individual stabling positions within tracks
    """
    BAY_STATUS_CHOICES = [
        ('AVAILABLE', 'Available'),
        ('OCCUPIED', 'Occupied'),
        ('BLOCKED', 'Blocked'),
        ('MAINTENANCE', 'Under Maintenance'),
        ('RESERVED', 'Reserved'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    depot = models.ForeignKey(Depot, on_delete=models.CASCADE, related_name='stabling_bays')
    track = models.ForeignKey(Track, on_delete=models.CASCADE, related_name='stabling_bays')
    bay_number = models.CharField(max_length=20, help_text="Bay identifier (e.g., T01-B1)")
    position_on_track = models.PositiveIntegerField(help_text="Position sequence on track")
    status = models.CharField(max_length=20, choices=BAY_STATUS_CHOICES, default='AVAILABLE')
    
    # Current assignment - FIXED: Renamed field to avoid clash with reverse accessor
    assigned_trainset = models.OneToOneField(
        'fleet_management.Trainset', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='assigned_stabling_bay'
    )
    assigned_since = models.DateTimeField(null=True, blank=True)
    expected_departure = models.DateTimeField(null=True, blank=True)
    
    # Physical geometry
    length_meters = models.DecimalField(max_digits=8, decimal_places=2)
    width_meters = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    can_accommodate_trainset_length = models.DecimalField(max_digits=8, decimal_places=2)
    
    # Accessibility and connections
    has_pit_access = models.BooleanField(default=True, help_text="Underfloor maintenance access")
    has_overhead_access = models.BooleanField(default=True, help_text="Roof/pantograph access")
    has_power_connection = models.BooleanField(default=True)
    has_air_supply = models.BooleanField(default=True)
    has_water_supply = models.BooleanField(default=False)
    
    # Operational constraints
    priority_level = models.PositiveIntegerField(
        default=1, 
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Priority for bay assignment (1=highest, 5=lowest)"
    )
    is_preferred_for_branded_trains = models.BooleanField(default=False)
    is_cleaning_bay = models.BooleanField(default=False)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'depot_management_stabling_bay'
        unique_together = ['depot', 'bay_number']
        ordering = ['depot', 'track', 'position_on_track']
        indexes = [
            models.Index(fields=['depot', 'status']),
            models.Index(fields=['assigned_trainset']),
            models.Index(fields=['status', 'priority_level']),
        ]
    
    def __str__(self):
        return f"{self.depot.code} - {self.bay_number}"
    
    def assign_trainset(self, trainset, expected_departure=None):
        """Assign a trainset to this bay"""
        self.assigned_trainset = trainset
        self.assigned_since = timezone.now()
        self.expected_departure = expected_departure
        self.status = 'OCCUPIED'
        self.save()
    
    def release_trainset(self):
        """Release the current trainset from this bay"""
        self.assigned_trainset = None
        self.assigned_since = None
        self.expected_departure = None
        self.status = 'AVAILABLE'
        self.save()

class BayGeometry(models.Model):
    """
    Detailed geometric constraints and relationships between bays
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    depot = models.ForeignKey(Depot, on_delete=models.CASCADE, related_name='bay_geometries')
    
    # Bay relationships
    from_bay = models.ForeignKey(StablingBay, on_delete=models.CASCADE, related_name='geometry_from')
    to_bay = models.ForeignKey(StablingBay, on_delete=models.CASCADE, related_name='geometry_to')
    
    # Movement constraints
    requires_shunting = models.BooleanField(default=False)
    movement_time_minutes = models.PositiveIntegerField(help_text="Time required to move between bays")
    movement_distance_meters = models.DecimalField(max_digits=8, decimal_places=2)
    
    # Blocking relationships
    blocks_other_movements = models.BooleanField(default=False)
    blocked_by_occupied_bays = models.ManyToManyField(
        StablingBay, 
        blank=True, 
        related_name='blocking_movements'
    )
    
    # Cost factors
    energy_cost_factor = models.DecimalField(
        max_digits=5, 
        decimal_places=3, 
        default=Decimal('1.000'),
        help_text="Relative energy cost multiplier for this movement"
    )
    complexity_score = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(10)],
        help_text="Movement complexity score (1=simple, 10=very complex)"
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'depot_management_bay_geometry'
        unique_together = ['from_bay', 'to_bay']
        indexes = [
            models.Index(fields=['depot', 'requires_shunting']),
            models.Index(fields=['movement_time_minutes']),
        ]
    
    def __str__(self):
        return f"{self.from_bay.bay_number} → {self.to_bay.bay_number}"


class ShuntingPlan(models.Model):
    """
    Optimized movement sequences for efficient train positioning
    """
    PLAN_STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('APPROVED', 'Approved'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    ]
    
    PLAN_TYPE_CHOICES = [
        ('DAILY', 'Daily Operations'),
        ('MAINTENANCE', 'Maintenance Schedule'),
        ('EMERGENCY', 'Emergency Response'),
        ('OPTIMIZATION', 'Route Optimization'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    depot = models.ForeignKey(Depot, on_delete=models.CASCADE, related_name='shunting_plans')
    
    # Plan details
    plan_name = models.CharField(max_length=100)
    plan_type = models.CharField(max_length=20, choices=PLAN_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=PLAN_STATUS_CHOICES, default='DRAFT')
    
    # Scheduling
    planned_start_time = models.DateTimeField()
    planned_end_time = models.DateTimeField()
    actual_start_time = models.DateTimeField(null=True, blank=True)
    actual_end_time = models.DateTimeField(null=True, blank=True)
    
    # Optimization metrics
    total_movements = models.PositiveIntegerField(default=0)
    estimated_duration_minutes = models.PositiveIntegerField()
    estimated_energy_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    complexity_score = models.PositiveIntegerField(default=1)
    
    # Assignment
    assigned_operator = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='assigned_shunting_plans'
    )
    supervisor = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='supervised_shunting_plans'
    )
    
    # Approval and tracking
    approved_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='approved_shunting_plans'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    
    notes = models.TextField(blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_shunting_plans')
    
    class Meta:
        db_table = 'depot_management_shunting_plan'
        ordering = ['-planned_start_time']
        indexes = [
            models.Index(fields=['depot', 'status']),
            models.Index(fields=['planned_start_time']),
            models.Index(fields=['plan_type']),
        ]
    
    def __str__(self):
        return f"{self.depot.code} - {self.plan_name} ({self.planned_start_time.strftime('%Y-%m-%d %H:%M')})"
    
    def approve(self, user):
        """Approve the shunting plan"""
        self.status = 'APPROVED'
        self.approved_by = user
        self.approved_at = timezone.now()
        self.save()
    
    def start_execution(self):
        """Start executing the plan"""
        self.status = 'IN_PROGRESS'
        self.actual_start_time = timezone.now()
        self.save()
    
    def complete_execution(self):
        """Mark plan as completed"""
        self.status = 'COMPLETED'
        self.actual_end_time = timezone.now()
        self.save()


class ShuntingMovement(models.Model):
    """
    Individual movements within a shunting plan
    """
    MOVEMENT_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('SKIPPED', 'Skipped'),
        ('FAILED', 'Failed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shunting_plan = models.ForeignKey(ShuntingPlan, on_delete=models.CASCADE, related_name='movements')
    
    # Movement sequence
    sequence_number = models.PositiveIntegerField()
    
    # Train and bay details
    trainset = models.ForeignKey('fleet_management.Trainset', on_delete=models.CASCADE)
    from_bay = models.ForeignKey(StablingBay, on_delete=models.CASCADE, related_name='movements_from')
    to_bay = models.ForeignKey(StablingBay, on_delete=models.CASCADE, related_name='movements_to')
    
    # Timing
    planned_start_time = models.DateTimeField()
    planned_end_time = models.DateTimeField()
    actual_start_time = models.DateTimeField(null=True, blank=True)
    actual_end_time = models.DateTimeField(null=True, blank=True)
    
    # Status and execution
    status = models.CharField(max_length=20, choices=MOVEMENT_STATUS_CHOICES, default='PENDING')
    
    # Dependencies
    depends_on_movements = models.ManyToManyField(
        'self', 
        blank=True, 
        symmetrical=False,
        related_name='dependent_movements'
    )
    
    # Cost and complexity
    estimated_duration_minutes = models.PositiveIntegerField()
    actual_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    energy_cost = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    
    # Execution notes
    execution_notes = models.TextField(blank=True)
    issues_encountered = models.TextField(blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'depot_management_shunting_movement'
        unique_together = ['shunting_plan', 'sequence_number']
        ordering = ['shunting_plan', 'sequence_number']
        indexes = [
            models.Index(fields=['shunting_plan', 'status']),
            models.Index(fields=['planned_start_time']),
            models.Index(fields=['trainset']),
        ]
    
    def __str__(self):
        return f"{self.shunting_plan.plan_name} - Move {self.sequence_number}: {self.trainset.trainset_number}"
    
    def can_start(self):
        """Check if all dependencies are completed"""
        return not self.depends_on_movements.exclude(status='COMPLETED').exists()
    
    def start_movement(self):
        """Start the movement"""
        if self.can_start():
            self.status = 'IN_PROGRESS'
            self.actual_start_time = timezone.now()
            self.save()
            return True
        return False
    
    def complete_movement(self, notes=''):
        """Complete the movement"""
        self.status = 'COMPLETED'
        self.actual_end_time = timezone.now()
        if self.actual_start_time:
            duration = self.actual_end_time - self.actual_start_time
            self.actual_duration_minutes = int(duration.total_seconds() / 60)
        if notes:
            self.execution_notes = notes
        self.save()
        
        # Update bay assignments
        self.from_bay.release_trainset()
        self.to_bay.assign_trainset(self.trainset)


class CleaningSlot(models.Model):
    """
    Available cleaning resources and schedules
    """
    SLOT_STATUS_CHOICES = [
        ('AVAILABLE', 'Available'),
        ('BOOKED', 'Booked'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    ]
    
    CLEANING_TYPE_CHOICES = [
        ('LIGHT', 'Light Cleaning'),
        ('STANDARD', 'Standard Cleaning'),
        ('DEEP', 'Deep Cleaning'),
        ('EXTERIOR_WASH', 'Exterior Wash'),
        ('INTERIOR_DETAIL', 'Interior Detailing'),
        ('GRAFFITI_REMOVAL', 'Graffiti Removal'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    depot = models.ForeignKey(Depot, on_delete=models.CASCADE, related_name='cleaning_slots')
    
    # Cleaning bay assignment
    cleaning_bay = models.ForeignKey(
        StablingBay, 
        on_delete=models.CASCADE, 
        related_name='cleaning_slots',
        help_text="Bay designated for cleaning operations"
    )
    
    # Slot details
    slot_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    status = models.CharField(max_length=20, choices=SLOT_STATUS_CHOICES, default='AVAILABLE')
    
    # Cleaning specifications
    cleaning_type = models.CharField(max_length=20, choices=CLEANING_TYPE_CHOICES)
    estimated_duration_minutes = models.PositiveIntegerField()
    
    # Assignment
    assigned_trainset = models.ForeignKey(
        'fleet_management.Trainset', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='cleaning_slots'
    )
    assigned_team = models.CharField(max_length=100, blank=True, help_text="Cleaning team assigned")
    team_leader = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='led_cleaning_slots'
    )
    
    # Resources required
    crew_size = models.PositiveIntegerField(default=2)
    requires_special_equipment = models.BooleanField(default=False)
    equipment_list = models.JSONField(default=list, blank=True)
    
    # Quality and compliance
    quality_checklist = models.JSONField(default=dict, blank=True)
    quality_score = models.DecimalField(
        max_digits=3, 
        decimal_places=1, 
        null=True, 
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(10)]
    )
    
    # Actual execution
    actual_start_time = models.DateTimeField(null=True, blank=True)
    actual_end_time = models.DateTimeField(null=True, blank=True)
    actual_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    
    # Notes and issues
    pre_cleaning_condition = models.TextField(blank=True)
    post_cleaning_notes = models.TextField(blank=True)
    issues_found = models.TextField(blank=True)
    
    # Cost tracking
    estimated_cost = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    actual_cost = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_cleaning_slots')
    
    class Meta:
        db_table = 'depot_management_cleaning_slot'
        unique_together = ['cleaning_bay', 'slot_date', 'start_time']
        ordering = ['slot_date', 'start_time']
        indexes = [
            models.Index(fields=['depot', 'slot_date']),
            models.Index(fields=['status']),
            models.Index(fields=['assigned_trainset']),
        ]
    
    def __str__(self):
        return f"{self.depot.code} - {self.cleaning_bay.bay_number} - {self.slot_date} {self.start_time}"
    
    @property
    def duration_hours(self):
        """Calculate slot duration in hours"""
        from datetime import datetime, timedelta
        start = datetime.combine(self.slot_date, self.start_time)
        end = datetime.combine(self.slot_date, self.end_time)
        if end < start:  # Handle overnight slots
            end += timedelta(days=1)
        return (end - start).total_seconds() / 3600
    
    def book_slot(self, trainset, team_leader=None):
        """Book this slot for a specific trainset"""
        self.assigned_trainset = trainset
        self.team_leader = team_leader
        self.status = 'BOOKED'
        self.save()
    
    def start_cleaning(self):
        """Start the cleaning operation"""
        self.status = 'IN_PROGRESS'
        self.actual_start_time = timezone.now()
        self.save()
    
    def complete_cleaning(self, quality_score=None, notes=''):
        """Complete the cleaning operation"""
        self.status = 'COMPLETED'
        self.actual_end_time = timezone.now()
        if self.actual_start_time:
            duration = self.actual_end_time - self.actual_start_time
            self.actual_duration_minutes = int(duration.total_seconds() / 60)
        if quality_score:
            self.quality_score = quality_score
        if notes:
            self.post_cleaning_notes = notes
        self.save()


class DepotUtilization(models.Model):
    """
    Daily utilization tracking for depot resources
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    depot = models.ForeignKey(Depot, on_delete=models.CASCADE, related_name='utilization_records')
    
    # Date and shift
    date = models.DateField()
    shift = models.CharField(
        max_length=20, 
        choices=[
            ('MORNING', 'Morning (06:00-14:00)'),
            ('EVENING', 'Evening (14:00-22:00)'),
            ('NIGHT', 'Night (22:00-06:00)'),
            ('FULL_DAY', 'Full Day'),
        ],
        default='FULL_DAY'
    )
    
    # Stabling metrics
    total_stabling_capacity = models.PositiveIntegerField()
    occupied_stabling_bays = models.PositiveIntegerField()
    available_stabling_bays = models.PositiveIntegerField()
    blocked_stabling_bays = models.PositiveIntegerField(default=0)
    
    # Train movements
    total_arrivals = models.PositiveIntegerField(default=0)
    total_departures = models.PositiveIntegerField(default=0)
    shunting_movements = models.PositiveIntegerField(default=0)
    
    # Maintenance activities
    scheduled_maintenance_count = models.PositiveIntegerField(default=0)
    unscheduled_maintenance_count = models.PositiveIntegerField(default=0)
    cleaning_operations = models.PositiveIntegerField(default=0)
    
    # Performance metrics
    average_turnaround_time_minutes = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    energy_consumption_kwh = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    water_consumption_liters = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    # Staff utilization
    staff_on_duty = models.PositiveIntegerField(default=0)
    overtime_hours = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    
    # Incidents and delays
    safety_incidents = models.PositiveIntegerField(default=0)
    equipment_failures = models.PositiveIntegerField(default=0)
    operational_delays_minutes = models.PositiveIntegerField(default=0)
    
    # Environmental metrics
    waste_generated_kg = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    recycled_materials_kg = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    
    # Cost metrics
    operational_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    maintenance_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cleaning_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    # Calculated fields
    occupancy_rate = models.DecimalField(
        max_digits=5, 
        decimal_places=2, 
        default=0,
        help_text="Occupancy rate as percentage"
    )
    efficiency_score = models.DecimalField(
        max_digits=5, 
        decimal_places=2, 
        default=0,
        help_text="Overall efficiency score (0-100)"
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_utilization_records')
    
    class Meta:
        db_table = 'depot_management_depot_utilization'
        unique_together = ['depot', 'date', 'shift']
        ordering = ['-date', 'shift']
        indexes = [
            models.Index(fields=['depot', 'date']),
            models.Index(fields=['date']),
            models.Index(fields=['occupancy_rate']),
        ]
    
    def __str__(self):
        return f"{self.depot.code} - {self.date} ({self.shift})"
    
    def calculate_occupancy_rate(self):
        """Calculate and update occupancy rate"""
        if self.total_stabling_capacity > 0:
            self.occupancy_rate = (self.occupied_stabling_bays / self.total_stabling_capacity) * 100
        else:
            self.occupancy_rate = 0
        return self.occupancy_rate
    
    def calculate_efficiency_score(self):
        """Calculate overall efficiency score based on multiple metrics"""
        # Base efficiency on occupancy, turnaround time, and incident count
        occupancy_factor = min(self.occupancy_rate / 80 * 40, 40)  # Max 40 points for 80% occupancy
        
        # Turnaround efficiency (lower is better)
        turnaround_factor = max(30 - (float(self.average_turnaround_time_minutes) / 60), 0)  # Max 30 points
        
        # Safety factor (fewer incidents is better)
        safety_factor = max(30 - (self.safety_incidents + self.equipment_failures) * 5, 0)  # Max 30 points
        
        self.efficiency_score = occupancy_factor + turnaround_factor + safety_factor
        return self.efficiency_score


class DepotEvent(models.Model):
    """
    Significant events and incidents at the depot
    """
    EVENT_TYPE_CHOICES = [
        ('ARRIVAL', 'Train Arrival'),
        ('DEPARTURE', 'Train Departure'),
        ('MAINTENANCE_START', 'Maintenance Started'),
        ('MAINTENANCE_END', 'Maintenance Completed'),
        ('CLEANING_START', 'Cleaning Started'),
        ('CLEANING_END', 'Cleaning Completed'),
        ('EMERGENCY', 'Emergency Event'),
        ('SAFETY_INCIDENT', 'Safety Incident'),
        ('EQUIPMENT_FAILURE', 'Equipment Failure'),
        ('POWER_OUTAGE', 'Power Outage'),
        ('SYSTEM_ALERT', 'System Alert'),
        ('SHUNTING_OPERATION', 'Shunting Operation'),
        ('INSPECTION', 'Inspection'),
        ('SHIFT_CHANGE', 'Shift Change'),
    ]
    
    SEVERITY_CHOICES = [
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'),
        ('HIGH', 'High'),
        ('CRITICAL', 'Critical'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    depot = models.ForeignKey(Depot, on_delete=models.CASCADE, related_name='events')
    
    # Event details
    event_type = models.CharField(max_length=30, choices=EVENT_TYPE_CHOICES)
    severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES, default='LOW')
    title = models.CharField(max_length=200)
    description = models.TextField()
    
    # Associated entities
    trainset = models.ForeignKey(
        'fleet_management.Trainset', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='depot_events'
    )
    stabling_bay = models.ForeignKey(
        StablingBay, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='events'
    )
    track = models.ForeignKey(
        Track, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='events'
    )
    
    # Timing
    event_datetime = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    resolved_datetime = models.DateTimeField(null=True, blank=True)
    
    # Personnel involved
    reported_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        related_name='reported_depot_events'
    )
    handled_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='handled_depot_events'
    )
    
    # Impact assessment
    affected_operations = models.JSONField(default=list, blank=True)
    estimated_cost_impact = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    service_impact = models.CharField(
        max_length=20,
        choices=[
            ('NONE', 'No Impact'),
            ('MINOR', 'Minor Delay'),
            ('MODERATE', 'Moderate Impact'),
            ('MAJOR', 'Major Disruption'),
        ],
        default='NONE'
    )
    
    # Resolution
    is_resolved = models.BooleanField(default=False)
    resolution_notes = models.TextField(blank=True)
    follow_up_required = models.BooleanField(default=False)
    follow_up_notes = models.TextField(blank=True)
    
    # Attachments and references
    external_reference = models.CharField(max_length=100, blank=True)
    related_maintenance_job = models.CharField(max_length=100, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'depot_management_depot_event'
        ordering = ['-event_datetime']
        indexes = [
            models.Index(fields=['depot', 'event_type']),
            models.Index(fields=['event_datetime']),
            models.Index(fields=['severity']),
            models.Index(fields=['is_resolved']),
        ]
    
    def __str__(self):
        return f"{self.depot.code} - {self.title} ({self.event_datetime.strftime('%Y-%m-%d %H:%M')})"
    
    def resolve_event(self, user, notes=''):
        """Mark the event as resolved"""
        self.is_resolved = True
        self.resolved_datetime = timezone.now()
        self.handled_by = user
        if notes:
            self.resolution_notes = notes
        self.save()


class DepotEquipment(models.Model):
    """
    Equipment and infrastructure within the depot
    """
    EQUIPMENT_TYPE_CHOICES = [
        ('CRANE', 'Overhead Crane'),
        ('LIFT', 'Hydraulic Lift'),
        ('COMPRESSOR', 'Air Compressor'),
        ('GENERATOR', 'Power Generator'),
        ('TRANSFORMER', 'Electrical Transformer'),
        ('PUMP', 'Water/Oil Pump'),
        ('VENTILATION', 'Ventilation System'),
        ('LIGHTING', 'Lighting System'),
        ('CCTV', 'CCTV Camera'),
        ('FIRE_SYSTEM', 'Fire Safety System'),
        ('CLEANING', 'Cleaning Equipment'),
        ('TESTING', 'Testing Equipment'),
        ('COMMUNICATION', 'Communication System'),
        ('TOOL', 'Specialized Tool'),
        ('VEHICLE', 'Service Vehicle'),
    ]
    
    EQUIPMENT_STATUS_CHOICES = [
        ('OPERATIONAL', 'Operational'),
        ('MAINTENANCE', 'Under Maintenance'),
        ('OUT_OF_SERVICE', 'Out of Service'),
        ('DECOMMISSIONED', 'Decommissioned'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    depot = models.ForeignKey(Depot, on_delete=models.CASCADE, related_name='equipment')
    
    # Equipment identification
    equipment_id = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    equipment_type = models.CharField(max_length=20, choices=EQUIPMENT_TYPE_CHOICES)
    manufacturer = models.CharField(max_length=100)
    model_number = models.CharField(max_length=50)
    serial_number = models.CharField(max_length=50, unique=True)
    
    # Location
    location_description = models.CharField(max_length=200)
    track = models.ForeignKey(Track, on_delete=models.SET_NULL, null=True, blank=True, related_name='equipment')
    stabling_bay = models.ForeignKey(StablingBay, on_delete=models.SET_NULL, null=True, blank=True, related_name='equipment')
    
    # Status and condition
    status = models.CharField(max_length=20, choices=EQUIPMENT_STATUS_CHOICES, default='OPERATIONAL')
    condition_score = models.PositiveIntegerField(
        default=100,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Equipment condition score (0-100)"
    )
    
    # Specifications
    specifications = models.JSONField(default=dict, blank=True)
    capacity_rating = models.CharField(max_length=100, blank=True)
    power_requirements = models.CharField(max_length=100, blank=True)
    safety_rating = models.CharField(max_length=50, blank=True)
    
    # Maintenance information
    installation_date = models.DateField()
    last_maintenance_date = models.DateField(null=True, blank=True)
    next_maintenance_due = models.DateField(null=True, blank=True)
    maintenance_interval_days = models.PositiveIntegerField(default=90)
    
    # Operational metrics
    operating_hours = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    cycles_completed = models.PositiveIntegerField(default=0)
    failure_count = models.PositiveIntegerField(default=0)
    last_failure_date = models.DateField(null=True, blank=True)
    
    # Cost information
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    annual_maintenance_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    replacement_cost_estimate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    # Responsible personnel
    operator_assigned = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='operated_equipment'
    )
    maintenance_contact = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='maintained_equipment'
    )
    
    # Documentation
    manual_location = models.URLField(blank=True)
    warranty_expiry = models.DateField(null=True, blank=True)
    safety_instructions = models.TextField(blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_equipment')
    
    class Meta:
        db_table = 'depot_management_depot_equipment'
        ordering = ['equipment_type', 'name']
        indexes = [
            models.Index(fields=['depot', 'equipment_type']),
            models.Index(fields=['status']),
            models.Index(fields=['next_maintenance_due']),
        ]
    
    def __str__(self):
        return f"{self.depot.code} - {self.equipment_id} ({self.name})"
    
    @property
    def is_maintenance_due(self):
        """Check if maintenance is due within the next 7 days"""
        if self.next_maintenance_due:
            from datetime import date, timedelta
            return self.next_maintenance_due <= date.today() + timedelta(days=7)
        return False
    
    @property
    def availability_percentage(self):
        """Calculate equipment availability percentage"""
        total_days = 365  # Assume yearly calculation
        if self.failure_count > 0:
            # Rough estimation - each failure causes 1 day downtime
            downtime_days = self.failure_count
            return max(0, ((total_days - downtime_days) / total_days) * 100)
        return 100.0