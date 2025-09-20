from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import (
    Depot, Track, StablingBay, BayGeometry, ShuntingPlan, ShuntingMovement,
    CleaningSlot, DepotUtilization, DepotEvent, DepotEquipment
)

User = get_user_model()


class UserBasicSerializer(serializers.ModelSerializer):
    """Basic user serializer for nested relationships"""
    full_name = serializers.CharField(source='get_full_name', read_only=True)
    
    class Meta:
        model = User
        fields = ['id', 'employee_id', 'full_name', 'email']


class DepotSerializer(serializers.ModelSerializer):
    """Serializer for Depot model"""
    created_by = UserBasicSerializer(read_only=True)
    current_occupancy = serializers.ReadOnlyField()
    occupancy_percentage = serializers.ReadOnlyField()
    
    class Meta:
        model = Depot
        fields = '__all__'
        extra_kwargs = {
            'created_by': {'read_only': True},
        }
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)


class TrackSerializer(serializers.ModelSerializer):
    """Serializer for Track model"""
    depot_name = serializers.CharField(source='depot.name', read_only=True)
    stabling_bays_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Track
        fields = '__all__'
    
    def get_stabling_bays_count(self, obj):
        return obj.stabling_bays.count()


class StablingBaySerializer(serializers.ModelSerializer):
    """Serializer for StablingBay model"""
    depot_name = serializers.CharField(source='depot.name', read_only=True)
    track_number = serializers.CharField(source='track.track_number', read_only=True)
    current_trainset_number = serializers.CharField(source='current_trainset.trainset_number', read_only=True)
    
    class Meta:
        model = StablingBay
        fields = '__all__'
        extra_kwargs = {
            'assigned_since': {'read_only': True},
        }
    
    def validate(self, data):
        # Validate that expected_departure is after assigned_since if provided
        if data.get('expected_departure') and data.get('current_trainset'):
            # This would be set automatically in the assign_trainset method
            pass
        return data


class BayGeometrySerializer(serializers.ModelSerializer):
    """Serializer for BayGeometry model"""
    from_bay_number = serializers.CharField(source='from_bay.bay_number', read_only=True)
    to_bay_number = serializers.CharField(source='to_bay.bay_number', read_only=True)
    
    class Meta:
        model = BayGeometry
        fields = '__all__'


class ShuntingMovementSerializer(serializers.ModelSerializer):
    """Serializer for ShuntingMovement model"""
    trainset_number = serializers.CharField(source='trainset.trainset_number', read_only=True)
    from_bay_number = serializers.CharField(source='from_bay.bay_number', read_only=True)
    to_bay_number = serializers.CharField(source='to_bay.bay_number', read_only=True)
    can_start = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = ShuntingMovement
        fields = '__all__'
        extra_kwargs = {
            'actual_start_time': {'read_only': True},
            'actual_end_time': {'read_only': True},
            'actual_duration_minutes': {'read_only': True},
        }


class ShuntingPlanSerializer(serializers.ModelSerializer):
    """Serializer for ShuntingPlan model"""
    depot_name = serializers.CharField(source='depot.name', read_only=True)
    created_by = UserBasicSerializer(read_only=True)
    assigned_operator = UserBasicSerializer(read_only=True)
    supervisor = UserBasicSerializer(read_only=True)
    approved_by = UserBasicSerializer(read_only=True)
    movements = ShuntingMovementSerializer(many=True, read_only=True)
    movements_count = serializers.SerializerMethodField()
    completed_movements = serializers.SerializerMethodField()
    
    class Meta:
        model = ShuntingPlan
        fields = '__all__'
        extra_kwargs = {
            'created_by': {'read_only': True},
            'approved_by': {'read_only': True},
            'approved_at': {'read_only': True},
            'actual_start_time': {'read_only': True},
            'actual_end_time': {'read_only': True},
        }
    
    def get_movements_count(self, obj):
        return obj.movements.count()
    
    def get_completed_movements(self, obj):
        return obj.movements.filter(status='COMPLETED').count()
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)


class CleaningSlotSerializer(serializers.ModelSerializer):
    """Serializer for CleaningSlot model"""
    depot_name = serializers.CharField(source='depot.name', read_only=True)
    cleaning_bay_number = serializers.CharField(source='cleaning_bay.bay_number', read_only=True)
    assigned_trainset_number = serializers.CharField(source='assigned_trainset.trainset_number', read_only=True)
    team_leader = UserBasicSerializer(read_only=True)
    created_by = UserBasicSerializer(read_only=True)
    duration_hours = serializers.ReadOnlyField()
    
    class Meta:
        model = CleaningSlot
        fields = '__all__'
        extra_kwargs = {
            'created_by': {'read_only': True},
            'actual_start_time': {'read_only': True},
            'actual_end_time': {'read_only': True},
            'actual_duration_minutes': {'read_only': True},
        }
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)
    
    def validate(self, data):
        # Validate that end_time is after start_time
        if data.get('start_time') and data.get('end_time'):
            if data['end_time'] <= data['start_time']:
                raise serializers.ValidationError("End time must be after start time")
        return data


class DepotUtilizationSerializer(serializers.ModelSerializer):
    """Serializer for DepotUtilization model"""
    depot_name = serializers.CharField(source='depot.name', read_only=True)
    created_by = UserBasicSerializer(read_only=True)
    
    class Meta:
        model = DepotUtilization
        fields = '__all__'
        extra_kwargs = {
            'created_by': {'read_only': True},
            'occupancy_rate': {'read_only': True},
            'efficiency_score': {'read_only': True},
        }
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        instance = super().create(validated_data)
        # Calculate derived fields
        instance.calculate_occupancy_rate()
        instance.calculate_efficiency_score()
        instance.save()
        return instance


class DepotEventSerializer(serializers.ModelSerializer):
    """Serializer for DepotEvent model"""
    depot_name = serializers.CharField(source='depot.name', read_only=True)
    trainset_number = serializers.CharField(source='trainset.trainset_number', read_only=True)
    stabling_bay_number = serializers.CharField(source='stabling_bay.bay_number', read_only=True)
    track_number = serializers.CharField(source='track.track_number', read_only=True)
    reported_by = UserBasicSerializer(read_only=True)
    handled_by = UserBasicSerializer(read_only=True)
    
    class Meta:
        model = DepotEvent
        fields = '__all__'
        extra_kwargs = {
            'reported_by': {'read_only': True},
            'handled_by': {'read_only': True},
            'resolved_datetime': {'read_only': True},
        }
    
    def create(self, validated_data):
        validated_data['reported_by'] = self.context['request'].user
        return super().create(validated_data)


class DepotEquipmentSerializer(serializers.ModelSerializer):
    """Serializer for DepotEquipment model"""
    depot_name = serializers.CharField(source='depot.name', read_only=True)
    track_number = serializers.CharField(source='track.track_number', read_only=True)
    stabling_bay_number = serializers.CharField(source='stabling_bay.bay_number', read_only=True)
    operator_assigned = UserBasicSerializer(read_only=True)
    maintenance_contact = UserBasicSerializer(read_only=True)
    created_by = UserBasicSerializer(read_only=True)
    is_maintenance_due = serializers.ReadOnlyField()
    availability_percentage = serializers.ReadOnlyField()
    
    class Meta:
        model = DepotEquipment
        fields = '__all__'
        extra_kwargs = {
            'created_by': {'read_only': True},
        }
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)


# Summary/Dashboard Serializers
class DepotSummarySerializer(serializers.Serializer):
    """Summary statistics for depot dashboard"""
    depot_id = serializers.UUIDField()
    depot_name = serializers.CharField()
    total_capacity = serializers.IntegerField()
    current_occupancy = serializers.IntegerField()
    occupancy_percentage = serializers.FloatField()
    available_bays = serializers.IntegerField()
    blocked_bays = serializers.IntegerField()
    trains_in_depot = serializers.IntegerField()
    active_cleaning_slots = serializers.IntegerField()
    pending_shunting_operations = serializers.IntegerField()
    equipment_issues = serializers.IntegerField()
    today_arrivals = serializers.IntegerField()
    today_departures = serializers.IntegerField()


class BayOccupancySerializer(serializers.Serializer):
    """Bay occupancy status for visual display"""
    bay_id = serializers.UUIDField()
    bay_number = serializers.CharField()
    track_number = serializers.CharField()
    status = serializers.CharField()
    current_trainset = serializers.CharField(allow_null=True)
    assigned_since = serializers.DateTimeField(allow_null=True)
    expected_departure = serializers.DateTimeField(allow_null=True)
    priority_level = serializers.IntegerField()
    is_cleaning_bay = serializers.BooleanField()


class ShuntingOperationSummarySerializer(serializers.Serializer):
    """Summary of shunting operations"""
    plan_id = serializers.UUIDField()
    plan_name = serializers.CharField()
    status = serializers.CharField()
    total_movements = serializers.IntegerField()
    completed_movements = serializers.IntegerField()
    pending_movements = serializers.IntegerField()
    estimated_completion = serializers.DateTimeField()
    assigned_operator = serializers.CharField(allow_null=True)


class CleaningScheduleSummarySerializer(serializers.Serializer):
    """Summary of cleaning schedule"""
    slot_id = serializers.UUIDField()
    cleaning_bay = serializers.CharField()
    slot_date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    cleaning_type = serializers.CharField()
    assigned_trainset = serializers.CharField(allow_null=True)
    status = serializers.CharField()
    team_leader = serializers.CharField(allow_null=True)