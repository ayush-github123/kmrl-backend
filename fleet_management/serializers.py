"""
Fleet Management Serializers for KMRL Train Induction System
"""

from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from django.utils import timezone
from decimal import Decimal
from fleet_management.models import (
    TrainsetType, Trainset, Car, ComponentType, Component,
    TrainsetMileageLog, TrainsetPerformanceMetrics
)


class TrainsetTypeSerializer(serializers.ModelSerializer):
    """Serializer for TrainsetType model"""
    
    trainsets_count = serializers.SerializerMethodField()
    
    class Meta:
        model = TrainsetType
        fields = [
            'id', 'name', 'code', 'description', 'car_count',
            'specifications', 'is_active', 'created_at', 'updated_at',
            'trainsets_count'
        ]
        read_only_fields = ['created_at', 'updated_at']
    
    def get_trainsets_count(self, obj):
        """Get count of trainsets of this type"""
        return obj.trainsets.filter(is_active=True).count()


class ComponentTypeSerializer(serializers.ModelSerializer):
    """Serializer for ComponentType model"""
    
    components_count = serializers.SerializerMethodField()
    
    class Meta:
        model = ComponentType
        fields = [
            'id', 'name', 'code', 'category', 'description',
            'maintenance_interval_km', 'maintenance_interval_days',
            'critical_component', 'is_active', 'created_at', 'updated_at',
            'components_count'
        ]
        read_only_fields = ['created_at', 'updated_at']
    
    def get_components_count(self, obj):
        """Get count of components of this type"""
        return obj.components.filter(is_active=True).count()


class CarSerializer(serializers.ModelSerializer):
    """Serializer for Car model"""
    
    car_type_display = serializers.CharField(source='get_car_type_display', read_only=True)
    components_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Car
        fields = [
            'id', 'trainset', 'car_number', 'car_type', 'car_type_display',
            'position', 'manufacturer', 'manufacturing_date', 'serial_number',
            'tare_weight', 'gross_weight', 'passenger_capacity',
            'is_active', 'created_at', 'updated_at', 'components_count'
        ]
        read_only_fields = ['created_at', 'updated_at']
    
    def get_components_count(self, obj):
        """Get count of components in this car"""
        return obj.components.filter(is_active=True).count()
    
    def validate_position(self, value):
        """Validate car position within trainset"""
        if value < 1 or value > 4:
            raise serializers.ValidationError("Position must be between 1 and 4")
        return value


class ComponentDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for Component model"""
    
    component_type_name = serializers.CharField(source='component_type.name', read_only=True)
    health_status_display = serializers.CharField(source='get_health_status_display', read_only=True)
    mileage_since_installation = serializers.ReadOnlyField()
    is_due_for_maintenance = serializers.ReadOnlyField()
    trainset_number = serializers.CharField(source='trainset.trainset_number', read_only=True)
    car_number = serializers.CharField(source='car.car_number', read_only=True)
    
    class Meta:
        model = Component
        fields = [
            'id', 'trainset', 'trainset_number', 'car', 'car_number',
            'component_type', 'component_type_name', 'component_id',
            'serial_number', 'part_number', 'installation_date',
            'installation_mileage', 'health_status', 'health_status_display',
            'health_score', 'last_inspection_date', 'next_inspection_due',
            'operating_hours', 'cycles_completed', 'is_active',
            'valid_from', 'valid_until', 'created_at', 'updated_at',
            'mileage_since_installation', 'is_due_for_maintenance'
        ]
        read_only_fields = ['created_at', 'updated_at', 'mileage_since_installation', 'is_due_for_maintenance']
    
    def validate_health_score(self, value):
        """Validate health score range"""
        if value < 0 or value > 100:
            raise serializers.ValidationError("Health score must be between 0 and 100")
        return value


class ComponentSummarySerializer(serializers.ModelSerializer):
    """Summary serializer for Component model"""
    
    component_type_name = serializers.CharField(source='component_type.name', read_only=True)
    health_status_display = serializers.CharField(source='get_health_status_display', read_only=True)
    
    class Meta:
        model = Component
        fields = [
            'id', 'component_id', 'component_type_name',
            'health_status', 'health_status_display', 'health_score',
            'next_inspection_due'
        ]


class TrainsetDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for Trainset model"""
    
    trainset_type_name = serializers.CharField(source='trainset_type.name', read_only=True)
    service_status_display = serializers.CharField(source='get_service_status_display', read_only=True)
    current_depot_name = serializers.CharField(source='current_depot.name', read_only=True)
    current_bay_name = serializers.CharField(source='current_bay.name', read_only=True)
    is_available_for_service = serializers.ReadOnlyField()
    mileage_since_maintenance = serializers.ReadOnlyField()
    components = ComponentDetailSerializer(many=True, read_only=True)
    # Related data
    cars = CarSerializer(many=True, read_only=True)
    components_summary = ComponentSummarySerializer(source='components', many=True, read_only=True)
    
    class Meta:
        model = Trainset
        fields = [
            'id', 'trainset_number', 'trainset_type', 'trainset_type_name',
            'manufacturer', 'manufacturing_year', 'manufacturing_date',
            'commissioning_date', 'service_status', 'service_status_display',
            'current_depot', 'current_depot_name', 'current_bay', 'current_bay_name',
            'total_mileage', 'monthly_mileage', 'last_service_mileage',
            'service_availability', 'punctuality_score', 'last_service_date',
            'last_maintenance_date', 'next_scheduled_maintenance',
            'is_revenue_service_ready', 'has_active_branding', 'priority_level',
            'is_active', 'created_at', 'updated_at', 'is_available_for_service',
            'mileage_since_maintenance', 'cars', 'components', 'components_summary'
        ]
        read_only_fields = [
            'created_at', 'updated_at', 'is_available_for_service',
            'mileage_since_maintenance', 'cars', 'components_summary' ,'components'
        ]
    
    def validate_service_availability(self, value):
        """Validate service availability percentage"""
        if value < 0 or value > 100:
            raise serializers.ValidationError("Service availability must be between 0 and 100")
        return value
    
    def validate_punctuality_score(self, value):
        """Validate punctuality score percentage"""
        if value < 0 or value > 100:
            raise serializers.ValidationError("Punctuality score must be between 0 and 100")
        return value


class TrainsetSummarySerializer(serializers.ModelSerializer):
    """Summary serializer for Trainset model - for listing views"""
    
    trainset_type_name = serializers.CharField(source='trainset_type.name', read_only=True)
    service_status_display = serializers.CharField(source='get_service_status_display', read_only=True)
    current_depot_name = serializers.CharField(source='current_depot.name', read_only=True)
    is_available_for_service = serializers.ReadOnlyField()
    
    class Meta:
        model = Trainset
        fields = [
            'id', 'trainset_number', 'trainset_type_name', 'service_status',
            'service_status_display', 'current_depot_name', 'total_mileage',
            'service_availability', 'is_revenue_service_ready', 'has_active_branding',
            'priority_level', 'is_available_for_service', 'next_scheduled_maintenance'
        ]


class TrainsetMileageLogSerializer(serializers.ModelSerializer):
    """Serializer for TrainsetMileageLog model"""
    
    trainset_number = serializers.CharField(source='trainset.trainset_number', read_only=True)
    
    class Meta:
        model = TrainsetMileageLog
        fields = [
            'id', 'trainset', 'trainset_number', 'date', 'starting_mileage',
            'ending_mileage', 'distance_covered', 'service_hours',
            'route_assignments', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'distance_covered']
    
    def validate(self, data):
        """Validate mileage log data"""
        if data.get('ending_mileage') and data.get('starting_mileage'):
            if data['ending_mileage'] < data['starting_mileage']:
                raise serializers.ValidationError(
                    "Ending mileage cannot be less than starting mileage"
                )
        return data


class TrainsetPerformanceMetricsSerializer(serializers.ModelSerializer):
    """Serializer for TrainsetPerformanceMetrics model"""
    
    trainset_number = serializers.CharField(source='trainset.trainset_number', read_only=True)
    
    class Meta:
        model = TrainsetPerformanceMetrics
        fields = [
            'id', 'trainset', 'trainset_number', 'date', 'on_time_performance',
            'service_availability', 'mean_distance_between_failures',
            'energy_consumption_kwh', 'energy_per_km', 'passenger_count',
            'passenger_km', 'unscheduled_maintenance_events',
            'maintenance_cost', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']
    
    def validate_on_time_performance(self, value):
        """Validate on-time performance percentage"""
        if value < 0 or value > 100:
            raise serializers.ValidationError("On-time performance must be between 0 and 100")
        return value
    
    def validate_service_availability(self, value):
        """Validate service availability percentage"""
        if value < 0 or value > 100:
            raise serializers.ValidationError("Service availability must be between 0 and 100")
        return value


class TrainsetUpdateMileageSerializer(serializers.Serializer):
    """Serializer for updating trainset mileage"""
    
    distance = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        min_value=Decimal('0.01'),
        help_text="Distance covered in kilometers"
    )
    
    def validate_distance(self, value):
        """Validate distance is positive"""
        if value <= 0:
            raise serializers.ValidationError("Distance must be positive")
        return value


class TrainsetServiceStatusUpdateSerializer(serializers.Serializer):
    """Serializer for updating trainset service status"""
    
    service_status = serializers.ChoiceField(
        choices=Trainset.ServiceStatus.choices,
        help_text="New service status for the trainset"
    )
    reason = serializers.CharField(
        max_length=255,
        required=False,
        help_text="Reason for status change"
    )


class FleetOverviewSerializer(serializers.Serializer):
    """Serializer for fleet overview statistics"""
    
    total_trainsets = serializers.IntegerField()
    available_for_service = serializers.IntegerField()
    in_maintenance = serializers.IntegerField()
    out_of_service = serializers.IntegerField()
    average_availability = serializers.FloatField()
    total_fleet_mileage = serializers.DecimalField(max_digits=15, decimal_places=2)
    
    # Service status breakdown
    status_breakdown = serializers.DictField()
    
    # Depot-wise distribution
    depot_distribution = serializers.DictField()


class ComponentHealthUpdateSerializer(serializers.Serializer):
    """Serializer for updating component health"""
    
    health_status = serializers.ChoiceField(choices=Component.HealthStatus.choices)
    health_score = serializers.FloatField(min_value=0.0, max_value=100.0)
    inspection_notes = serializers.CharField(max_length=500, required=False)
    next_inspection_due = serializers.DateField(required=False)