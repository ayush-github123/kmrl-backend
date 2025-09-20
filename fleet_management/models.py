"""
Fleet Management Models for KMRL Train Induction System
"""

from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
from common.models import BaseModel, StatusMixin, ValidityMixin, AuditMixin, PriorityMixin
from decimal import Decimal


class TrainsetType(BaseModel):
    """
    Different types of trainsets (e.g., Standard, Premium, etc.)
    """
    name = models.CharField(max_length=50, unique=True)
    code = models.CharField(max_length=10, unique=True)
    description = models.TextField(blank=True)
    car_count = models.PositiveIntegerField(default=4)
    specifications = models.JSONField(default=dict, blank=True)
    
    class Meta:
        db_table = 'trainset_types'
        verbose_name = 'Trainset Type'
        verbose_name_plural = 'Trainset Types'

    def __str__(self):
        return f"{self.name} ({self.car_count} cars)"


class Trainset(BaseModel, StatusMixin, AuditMixin):
    """
    Core trainset entity - represents a complete 4-car train
    """
    class ServiceStatus(models.TextChoices):
        IN_SERVICE = 'IN_SERVICE', 'In Service'
        STANDBY = 'STANDBY', 'Standby'
        MAINTENANCE = 'MAINTENANCE', 'Under Maintenance'
        OUT_OF_SERVICE = 'OUT_OF_SERVICE', 'Out of Service'
        TESTING = 'TESTING', 'Testing'

    # Basic Information
    trainset_number = models.CharField(max_length=20, unique=True)
    trainset_type = models.ForeignKey(
        TrainsetType,
        on_delete=models.PROTECT,
        related_name='trainsets'
    )
    
    # Manufacturing Details
    manufacturer = models.CharField(max_length=100)
    manufacturing_year = models.PositiveIntegerField()
    manufacturing_date = models.DateField()
    commissioning_date = models.DateField()
    
    # Current Status
    service_status = models.CharField(
        max_length=20,
        choices=ServiceStatus.choices,
        default=ServiceStatus.STANDBY
    )
    current_depot = models.ForeignKey(
        'depot_management.Depot',
        on_delete=models.PROTECT,
        related_name='current_trainsets',
        null=True,
        blank=True
    )
    current_bay = models.ForeignKey(
        'depot_management.StablingBay',
        on_delete=models.SET_NULL,
        related_name='current_trainset',
        null=True,
        blank=True
    )
    
    # Mileage and Usage Tracking
    total_mileage = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Total kilometers traveled"
    )
    monthly_mileage = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Current month mileage"
    )
    last_service_mileage = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00')
    )
    
    # Operational Metrics
    service_availability = models.FloatField(
        default=100.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)],
        help_text="Service availability percentage"
    )
    punctuality_score = models.FloatField(
        default=100.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)]
    )
    
    # Last Operations
    last_service_date = models.DateField(null=True, blank=True)
    last_maintenance_date = models.DateField(null=True, blank=True)
    next_scheduled_maintenance = models.DateField(null=True, blank=True)
    
    # Configuration
    is_revenue_service_ready = models.BooleanField(default=False)
    has_active_branding = models.BooleanField(default=False)
    priority_level = models.IntegerField(default=1)  # For scheduling priority
    
    class Meta:
        db_table = 'trainsets'
        verbose_name = 'Trainset'
        verbose_name_plural = 'Trainsets'
        ordering = ['trainset_number']
        indexes = [
            models.Index(fields=['service_status']),
            models.Index(fields=['current_depot']),
            models.Index(fields=['is_revenue_service_ready']),
        ]

    def __str__(self):
        return f"Trainset {self.trainset_number}"

    @property
    def is_available_for_service(self):
        """Check if trainset is available for revenue service"""
        return (
            self.is_active and
            self.service_status in [self.ServiceStatus.IN_SERVICE, self.ServiceStatus.STANDBY] and
            self.is_revenue_service_ready
        )

    @property
    def mileage_since_maintenance(self):
        """Calculate mileage since last maintenance"""
        return self.total_mileage - self.last_service_mileage

    def update_mileage(self, distance):
        """Update trainset mileage"""
        self.total_mileage += Decimal(str(distance))
        self.monthly_mileage += Decimal(str(distance))
        self.save(update_fields=['total_mileage', 'monthly_mileage', 'updated_at'])


class Car(BaseModel, StatusMixin):
    """
    Individual car within a trainset
    """
    class CarType(models.TextChoices):
        DRIVING_MOTOR = 'DM', 'Driving Motor Car'
        TRAILER = 'T', 'Trailer Car'
        MOTOR = 'M', 'Motor Car'

    trainset = models.ForeignKey(
        Trainset,
        on_delete=models.CASCADE,
        related_name='cars'
    )
    car_number = models.CharField(max_length=20)
    car_type = models.CharField(
        max_length=2,
        choices=CarType.choices
    )
    position = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(4)],
        help_text="Position in trainset (1-4)"
    )
    
    # Manufacturing Details
    manufacturer = models.CharField(max_length=100)
    manufacturing_date = models.DateField()
    serial_number = models.CharField(max_length=50, unique=True)
    
    # Weight and Capacity
    tare_weight = models.DecimalField(max_digits=6, decimal_places=2)  # in tonnes
    gross_weight = models.DecimalField(max_digits=6, decimal_places=2)
    passenger_capacity = models.PositiveIntegerField()
    
    class Meta:
        db_table = 'cars'
        verbose_name = 'Car'
        verbose_name_plural = 'Cars'
        ordering = ['trainset', 'position']
        unique_together = [['trainset', 'position']]

    def __str__(self):
        return f"{self.trainset.trainset_number} - Car {self.position}"


class ComponentType(BaseModel):
    """
    Types of components in a trainset
    """
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    category = models.CharField(max_length=50)  # BOGIE, HVAC, BRAKES, etc.
    description = models.TextField(blank=True)
    maintenance_interval_km = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maintenance interval in kilometers"
    )
    maintenance_interval_days = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maintenance interval in days"
    )
    critical_component = models.BooleanField(
        default=False,
        help_text="Critical for safety and operation"
    )
    
    class Meta:
        db_table = 'component_types'
        verbose_name = 'Component Type'
        verbose_name_plural = 'Component Types'

    def __str__(self):
        return f"{self.name} ({self.code})"


class Component(BaseModel, StatusMixin, ValidityMixin):
    """
    Individual components within cars/trainsets
    """
    class HealthStatus(models.TextChoices):
        EXCELLENT = 'EXCELLENT', 'Excellent'
        GOOD = 'GOOD', 'Good'
        FAIR = 'FAIR', 'Fair'
        POOR = 'POOR', 'Poor'
        CRITICAL = 'CRITICAL', 'Critical'
        FAILED = 'FAILED', 'Failed'

    trainset = models.ForeignKey(
        Trainset,
        on_delete=models.CASCADE,
        related_name='components'
    )
    car = models.ForeignKey(
        Car,
        on_delete=models.CASCADE,
        related_name='components',
        null=True,
        blank=True
    )
    component_type = models.ForeignKey(
        ComponentType,
        on_delete=models.PROTECT,
        related_name='components'
    )
    
    # Identification
    component_id = models.CharField(max_length=50, unique=True)
    serial_number = models.CharField(max_length=100, blank=True)
    part_number = models.CharField(max_length=100, blank=True)
    
    # Installation Details
    installation_date = models.DateField()
    installation_mileage = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Health and Performance
    health_status = models.CharField(
        max_length=20,
        choices=HealthStatus.choices,
        default=HealthStatus.EXCELLENT
    )
    health_score = models.FloatField(
        default=100.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)]
    )
    last_inspection_date = models.DateField(null=True, blank=True)
    next_inspection_due = models.DateField(null=True, blank=True)
    
    # Usage Metrics
    operating_hours = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00')
    )
    cycles_completed = models.PositiveIntegerField(default=0)
    
    class Meta:
        db_table = 'components'
        verbose_name = 'Component'
        verbose_name_plural = 'Components'
        ordering = ['trainset', 'component_type']
        indexes = [
            models.Index(fields=['health_status']),
            models.Index(fields=['next_inspection_due']),
        ]

    def __str__(self):
        return f"{self.trainset.trainset_number} - {self.component_type.name}"

    @property
    def mileage_since_installation(self):
        """Calculate mileage since installation"""
        return self.trainset.total_mileage - self.installation_mileage

    @property
    def is_due_for_maintenance(self):
        """Check if component is due for maintenance"""
        if self.next_inspection_due:
            return self.next_inspection_due <= timezone.now().date()
        return False


class TrainsetMileageLog(BaseModel):
    """
    Daily mileage tracking for trainsets
    """
    trainset = models.ForeignKey(
        Trainset,
        on_delete=models.CASCADE,
        related_name='mileage_logs'
    )
    date = models.DateField()
    starting_mileage = models.DecimalField(max_digits=10, decimal_places=2)
    ending_mileage = models.DecimalField(max_digits=10, decimal_places=2)
    distance_covered = models.DecimalField(max_digits=8, decimal_places=2)
    service_hours = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('0.00'))
    route_assignments = models.JSONField(default=list, blank=True)
    
    class Meta:
        db_table = 'trainset_mileage_logs'
        verbose_name = 'Trainset Mileage Log'
        verbose_name_plural = 'Trainset Mileage Logs'
        unique_together = [['trainset', 'date']]
        ordering = ['-date']

    def __str__(self):
        return f"{self.trainset.trainset_number} - {self.date}"

    def save(self, *args, **kwargs):
        # Auto-calculate distance if not provided
        if not self.distance_covered:
            self.distance_covered = self.ending_mileage - self.starting_mileage
        super().save(*args, **kwargs)


class TrainsetPerformanceMetrics(BaseModel):
    """
    Performance metrics for trainsets
    """
    trainset = models.ForeignKey(
        Trainset,
        on_delete=models.CASCADE,
        related_name='performance_metrics'
    )
    date = models.DateField()
    
    # Reliability Metrics
    on_time_performance = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)]
    )
    service_availability = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)]
    )
    mean_distance_between_failures = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Energy Efficiency
    energy_consumption_kwh = models.DecimalField(max_digits=10, decimal_places=2)
    energy_per_km = models.DecimalField(max_digits=8, decimal_places=4)
    
    # Passenger Metrics
    passenger_count = models.PositiveIntegerField(default=0)
    passenger_km = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    
    # Maintenance Impact
    unscheduled_maintenance_events = models.PositiveIntegerField(default=0)
    maintenance_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00')
    )
    
    class Meta:
        db_table = 'trainset_performance_metrics'
        verbose_name = 'Trainset Performance Metrics'
        verbose_name_plural = 'Trainset Performance Metrics'
        unique_together = [['trainset', 'date']]
        ordering = ['-date']

    def __str__(self):
        return f"{self.trainset.trainset_number} - {self.date} Performance"