"""
Fitness Certificates Serializers for KMRL Train Induction System
"""

from rest_framework import serializers
from django.utils import timezone
from datetime import date, timedelta
from decimal import Decimal

from .models import (
    CertificateCategory, CertificateType, FitnessCertificate, CertificateAction,
    InspectionSchedule, InspectionTeamMember, CertificateRenewal,
    CertificateCompliance, CertificateNotification, CertificateTemplate
)


class CertificateCategorySerializer(serializers.ModelSerializer):
    """Serializer for Certificate Categories"""
    
    department_name = serializers.CharField(source='issuing_department.name', read_only=True)
    certificate_types_count = serializers.SerializerMethodField()
    
    class Meta:
        model = CertificateCategory
        fields = [
            'id', 'name', 'code', 'category_type', 'description',
            'issuing_department', 'department_name', 'default_validity_days',
            'warning_days_before_expiry', 'is_mandatory', 'regulatory_reference',
            'compliance_standard', 'priority_level', 'requires_pre_inspection',
            'is_active', 'created_at', 'updated_at', 'certificate_types_count'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_certificate_types_count(self, obj):
        return obj.certificate_types.filter(is_active=True).count()


class CertificateTypeSerializer(serializers.ModelSerializer):
    """Serializer for Certificate Types"""
    
    category_name = serializers.CharField(source='category.name', read_only=True)
    department_name = serializers.CharField(source='category.issuing_department.name', read_only=True)
    active_certificates_count = serializers.SerializerMethodField()
    
    class Meta:
        model = CertificateType
        fields = [
            'id', 'category', 'category_name', 'department_name', 'name', 'code',
            'description', 'inspection_level', 'inspection_checklist',
            'validity_period_days', 'grace_period_days', 'renewal_period_days',
            'requires_static_testing', 'requires_dynamic_testing', 'requires_load_testing',
            'requires_environmental_testing', 'estimated_inspection_hours',
            'inspection_cost', 'requires_specialized_equipment', 'equipment_required',
            'prerequisite_certificates', 'applicable_components', 'applicable_systems',
            'is_active', 'created_at', 'updated_at',
            'active_certificates_count'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_active_certificates_count(self, obj):
        return obj.certificates.filter(
            status=FitnessCertificate.CertificateStatus.ISSUED
        ).count()


class CertificateTypeSimpleSerializer(serializers.ModelSerializer):
    """Simplified serializer for Certificate Types (for dropdowns, etc.)"""
    
    category_name = serializers.CharField(source='category.name', read_only=True)
    
    class Meta:
        model = CertificateType
        fields = ['id', 'name', 'code', 'category', 'category_name', 'validity_period_days']
        read_only_fields = ['id']


class FitnessCertificateSerializer(serializers.ModelSerializer):
    """Detailed serializer for Fitness Certificates"""
    
    certificate_type_name = serializers.CharField(source='certificate_type.name', read_only=True)
    category_name = serializers.CharField(source='certificate_type.category.name', read_only=True)
    trainset_number = serializers.CharField(source='trainset.trainset_number', read_only=True)
    issued_by_name = serializers.CharField(source='issued_by.get_full_name', read_only=True)
    inspector_name = serializers.CharField(source='inspector.get_full_name', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.get_full_name', read_only=True)
    
    # Computed fields
    is_valid = serializers.SerializerMethodField()
    is_in_grace_period = serializers.SerializerMethodField()
    days_to_expiry = serializers.SerializerMethodField()
    is_renewal_due = serializers.SerializerMethodField()
    total_cost = serializers.SerializerMethodField()
    
    class Meta:
        model = FitnessCertificate
        fields = [
            'id', 'certificate_number', 'certificate_type', 'certificate_type_name',
            'category_name', 'trainset', 'trainset_number', 'status', 'compliance_status',
            'issue_date', 'expiry_date', 'grace_period_end', 'inspection_date',
            'inspection_duration_hours', 'inspection_location', 'issued_by', 'issued_by_name',
            'inspector', 'inspector_name', 'approved_by', 'approved_by_name',
            'test_results', 'compliance_score', 'defects_found', 'corrective_actions',
            'conditions', 'operational_limitations', 'inspection_cost', 'certification_fee',
            'certificate_document', 'qr_code_data', 'digital_signature',
            'renewal_initiated', 'renewal_initiated_date', 'renewal_due_notification_sent',
            'expiry_warning_sent', 'is_valid', 'is_in_grace_period', 'days_to_expiry',
            'is_renewal_due', 'total_cost', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'certificate_number', 'is_valid', 'is_in_grace_period',
            'days_to_expiry', 'is_renewal_due', 'total_cost', 'created_at', 'updated_at'
        ]
    
    def get_is_valid(self, obj):
        return obj.is_valid
    
    def get_is_in_grace_period(self, obj):
        return obj.is_in_grace_period
    
    def get_days_to_expiry(self, obj):
        return obj.days_to_expiry
    
    def get_is_renewal_due(self, obj):
        return obj.is_renewal_due
    
    def get_total_cost(self, obj):
        return obj.inspection_cost + obj.certification_fee


class FitnessCertificateSummarySerializer(serializers.ModelSerializer):
    """Summary serializer for Fitness Certificates (for lists)"""
    
    certificate_type_name = serializers.CharField(source='certificate_type.name', read_only=True)
    category_name = serializers.CharField(source='certificate_type.category.name', read_only=True)
    trainset_number = serializers.CharField(source='trainset.trainset_number', read_only=True)
    days_to_expiry = serializers.SerializerMethodField()
    is_valid = serializers.SerializerMethodField()
    
    class Meta:
        model = FitnessCertificate
        fields = [
            'id', 'certificate_number', 'certificate_type_name', 'category_name',
            'trainset', 'trainset_number', 'status', 'compliance_status',
            'issue_date', 'expiry_date', 'compliance_score', 'days_to_expiry',
            'is_valid', 'renewal_initiated'
        ]
        read_only_fields = ['id', 'days_to_expiry', 'is_valid']
    
    def get_days_to_expiry(self, obj):
        return obj.days_to_expiry
    
    def get_is_valid(self, obj):
        return obj.is_valid


class CertificateActionSerializer(serializers.ModelSerializer):
    """Serializer for Certificate Actions"""
    
    certificate_number = serializers.CharField(source='certificate.certificate_number', read_only=True)
    performed_by_name = serializers.CharField(source='performed_by.get_full_name', read_only=True)
    
    class Meta:
        model = CertificateAction
        fields = [
            'id', 'certificate', 'certificate_number', 'action_type', 'performed_by',
            'performed_by_name', 'action_date', 'reason', 'previous_status',
            'new_status', 'previous_expiry_date', 'new_expiry_date',
            'supporting_documents', 'approval_reference', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class InspectionTeamMemberSerializer(serializers.ModelSerializer):
    """Serializer for Inspection Team Members"""
    
    inspector_name = serializers.CharField(source='inspector.get_full_name', read_only=True)
    inspector_department = serializers.CharField(source='inspector.department.name', read_only=True)
    
    class Meta:
        model = InspectionTeamMember
        fields = [
            'id', 'inspector', 'inspector_name', 'inspector_department',
            'role', 'specialization', 'responsibilities', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class InspectionScheduleSerializer(serializers.ModelSerializer):
    """Detailed serializer for Inspection Schedules"""
    
    trainset_number = serializers.CharField(source='trainset.trainset_number', read_only=True)
    depot_name = serializers.CharField(source='depot.name', read_only=True)
    inspection_bay_number = serializers.CharField(source='inspection_bay.bay_number', read_only=True)
    lead_inspector_name = serializers.CharField(source='lead_inspector.get_full_name', read_only=True)
    
    team_members = InspectionTeamMemberSerializer(many=True, read_only=True)
    certificate_types_names = serializers.SerializerMethodField()
    can_proceed = serializers.SerializerMethodField()
    actual_duration_hours = serializers.DecimalField(max_digits=6, decimal_places=2, read_only=True)
    
    class Meta:
        model = InspectionSchedule
        fields = [
            'id', 'schedule_id', 'trainset', 'trainset_number', 'certificate_types',
            'certificate_types_names', 'inspection_type', 'scheduled_date', 'scheduled_time',
            'estimated_duration_hours', 'status', 'inspection_location', 'depot',
            'depot_name', 'inspection_bay', 'inspection_bay_number', 'lead_inspector',
            'lead_inspector_name', 'team_members', 'prerequisite_certificates',
            'prerequisite_maintenance', 'actual_start_time', 'actual_end_time',
            'actual_duration_hours', 'inspection_results', 'defects_identified',
            'recommendations', 'requires_follow_up', 'follow_up_date', 'follow_up_notes',
            'estimated_cost', 'actual_cost', 'can_proceed', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'schedule_id', 'actual_duration_hours', 'can_proceed', 
            'created_at', 'updated_at'
        ]
    
    def get_certificate_types_names(self, obj):
        return [ct.name for ct in obj.certificate_types.all()]
    
    def get_can_proceed(self, obj):
        return obj.can_proceed


class InspectionScheduleSummarySerializer(serializers.ModelSerializer):
    """Summary serializer for Inspection Schedules (for lists and calendar views)"""
    
    trainset_number = serializers.CharField(source='trainset.trainset_number', read_only=True)
    lead_inspector_name = serializers.CharField(source='lead_inspector.get_full_name', read_only=True)
    certificate_types_count = serializers.SerializerMethodField()
    
    class Meta:
        model = InspectionSchedule
        fields = [
            'id', 'schedule_id', 'trainset', 'trainset_number', 'inspection_type',
            'scheduled_date', 'scheduled_time', 'estimated_duration_hours', 'status',
            'lead_inspector', 'lead_inspector_name', 'certificate_types_count'
        ]
        read_only_fields = ['id', 'schedule_id']
    
    def get_certificate_types_count(self, obj):
        return obj.certificate_types.count()


class CertificateRenewalSerializer(serializers.ModelSerializer):
    """Serializer for Certificate Renewals"""
    
    original_certificate_number = serializers.CharField(
        source='original_certificate.certificate_number', 
        read_only=True
    )
    new_certificate_number = serializers.CharField(
        source='new_certificate.certificate_number', 
        read_only=True
    )
    trainset_number = serializers.CharField(
        source='original_certificate.trainset.trainset_number', 
        read_only=True
    )
    certificate_type_name = serializers.CharField(
        source='original_certificate.certificate_type.name', 
        read_only=True
    )
    initiated_by_name = serializers.CharField(
        source='initiated_by.get_full_name', 
        read_only=True
    )
    approved_by_name = serializers.CharField(
        source='approved_by.get_full_name', 
        read_only=True
    )
    inspection_schedule_id = serializers.CharField(
        source='inspection_schedule.schedule_id', 
        read_only=True
    )
    
    # Progress tracking
    completion_percentage = serializers.SerializerMethodField()
    days_since_initiation = serializers.SerializerMethodField()
    
    class Meta:
        model = CertificateRenewal
        fields = [
            'id', 'original_certificate', 'original_certificate_number',
            'new_certificate', 'new_certificate_number', 'trainset_number',
            'certificate_type_name', 'renewal_status', 'initiated_date',
            'initiated_by', 'initiated_by_name', 'requires_full_inspection',
            'requires_documentation_review', 'requires_performance_testing',
            'inspection_schedule', 'inspection_schedule_id', 'documentation_submitted',
            'documentation_approved', 'inspection_completed', 'renewal_approved',
            'approved_by', 'approved_by_name', 'approval_date', 'rejection_reason',
            'renewal_fee', 'inspection_cost', 'notes', 'conditions_for_renewal',
            'completion_percentage', 'days_since_initiation', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'completion_percentage', 'days_since_initiation', 
            'created_at', 'updated_at'
        ]
    
    def get_completion_percentage(self, obj):
        """Calculate renewal completion percentage"""
        total_steps = 4  # documentation, inspection, approval, completion
        completed_steps = 0
        
        if obj.documentation_approved:
            completed_steps += 1
        if obj.inspection_completed:
            completed_steps += 1
        if obj.renewal_approved:
            completed_steps += 1
        if obj.renewal_status == CertificateRenewal.RenewalStatus.COMPLETED:
            completed_steps += 1
        
        return round((completed_steps / total_steps) * 100, 2)
    
    def get_days_since_initiation(self, obj):
        return (date.today() - obj.initiated_date).days


class CertificateComplianceSerializer(serializers.ModelSerializer):
    """Serializer for Certificate Compliance tracking"""
    
    trainset_number = serializers.CharField(source='trainset.trainset_number', read_only=True)
    trainset_depot = serializers.CharField(source='trainset.current_depot.name', read_only=True)
    
    # Risk assessment
    risk_level = serializers.SerializerMethodField()
    compliance_percentage = serializers.SerializerMethodField()
    days_to_next_expiry = serializers.SerializerMethodField()
    
    # Certificate breakdown by category
    certificate_breakdown = serializers.SerializerMethodField()
    
    class Meta:
        model = CertificateCompliance
        fields = [
            'id', 'trainset', 'trainset_number', 'trainset_depot', 'overall_compliance',
            'last_assessment_date', 'next_assessment_due', 'rolling_stock_compliant',
            'signalling_compliant', 'telecom_compliant', 'total_certificates_required',
            'valid_certificates_count', 'expired_certificates_count', 'expiring_soon_count',
            'eligible_for_revenue_service', 'service_restrictions', 'compliance_risk_score',
            'earliest_certificate_expiry', 'latest_certificate_expiry', 'warnings_sent',
            'last_warning_sent', 'risk_level', 'compliance_percentage', 'days_to_next_expiry',
            'certificate_breakdown', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'risk_level', 'compliance_percentage', 'days_to_next_expiry',
            'certificate_breakdown', 'created_at', 'updated_at'
        ]
    
    def get_risk_level(self, obj):
        """Determine risk level based on compliance score"""
        score = float(obj.compliance_risk_score)
        if score >= 75:
            return 'HIGH'
        elif score >= 50:
            return 'MEDIUM'
        elif score >= 25:
            return 'LOW'
        return 'MINIMAL'
    
    def get_compliance_percentage(self, obj):
        """Calculate overall compliance percentage"""
        if obj.total_certificates_required == 0:
            return 0
        return round((obj.valid_certificates_count / obj.total_certificates_required) * 100, 2)
    
    def get_days_to_next_expiry(self, obj):
        """Days until earliest certificate expiry"""
        if obj.earliest_certificate_expiry:
            return (obj.earliest_certificate_expiry - date.today()).days
        return None
    
    def get_certificate_breakdown(self, obj):
        """Get breakdown of certificates by category"""
        breakdown = {}
        
        # Get all certificates for this trainset
        certificates = obj.trainset.fitness_certificates.filter(
            status=FitnessCertificate.CertificateStatus.ISSUED
        ).select_related('certificate_type__category')
        
        for cert in certificates:
            category = cert.certificate_type.category.category_type
            if category not in breakdown:
                breakdown[category] = {
                    'total': 0,
                    'valid': 0,
                    'expiring_soon': 0,
                    'expired': 0
                }
            
            breakdown[category]['total'] += 1
            
            if cert.is_valid:
                breakdown[category]['valid'] += 1
                if cert.days_to_expiry and cert.days_to_expiry <= 30:
                    breakdown[category]['expiring_soon'] += 1
            else:
                breakdown[category]['expired'] += 1
        
        return breakdown


class CertificateNotificationSerializer(serializers.ModelSerializer):
    """Serializer for Certificate Notifications"""
    
    certificate_number = serializers.CharField(
        source='certificate.certificate_number', 
        read_only=True
    )
    trainset_number = serializers.CharField(
        source='trainset.trainset_number', 
        read_only=True
    )
    inspection_schedule_id = serializers.CharField(
        source='inspection_schedule.schedule_id', 
        read_only=True
    )
    
    # Recipients information
    recipient_count = serializers.SerializerMethodField()
    department_count = serializers.SerializerMethodField()
    
    class Meta:
        model = CertificateNotification
        fields = [
            'id', 'notification_type', 'title', 'message', 'certificate',
            'certificate_number', 'trainset', 'trainset_number', 'inspection_schedule',
            'inspection_schedule_id', 'recipient_users', 'recipient_departments',
            'channel', 'sent_at', 'delivery_status', 'priority', 'scheduled_for',
            'requires_response', 'response_deadline', 'responses_received',
            'additional_data', 'recipient_count', 'department_count', 'created_at'
        ]
        read_only_fields = [
            'id', 'sent_at', 'recipient_count', 'department_count', 'created_at'
        ]
    
    def get_recipient_count(self, obj):
        return obj.recipient_users.count()
    
    def get_department_count(self, obj):
        return obj.recipient_departments.count()


class CertificateTemplateSerializer(serializers.ModelSerializer):
    """Serializer for Certificate Templates"""
    
    certificate_type_name = serializers.CharField(
        source='certificate_type.name', 
        read_only=True
    )
    category_name = serializers.CharField(
        source='certificate_type.category.name', 
        read_only=True
    )
    
    class Meta:
        model = CertificateTemplate
        fields = [
            'id', 'certificate_type', 'certificate_type_name', 'category_name',
            'template_name', 'version', 'header_content', 'body_template',
            'footer_content', 'page_size', 'orientation', 'font_family',
            'font_size', 'logo_url', 'watermark_text', 'color_scheme',
            'includes_qr_code', 'qr_code_position', 'digital_signature_required',
            'is_active', 'usage_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'usage_count', 'created_at', 'updated_at']


# Specialized serializers for specific use cases

class TrainsetCertificateStatusSerializer(serializers.Serializer):
    """Serializer for trainset certificate status overview"""
    
    trainset_id = serializers.IntegerField()
    trainset_number = serializers.CharField()
    overall_compliance = serializers.CharField()
    eligible_for_service = serializers.BooleanField()
    
    # Certificate categories status
    rolling_stock_status = serializers.DictField()
    signalling_status = serializers.DictField()
    telecom_status = serializers.DictField()
    
    # Summary counts
    total_certificates = serializers.IntegerField()
    valid_certificates = serializers.IntegerField()
    expiring_certificates = serializers.IntegerField()
    expired_certificates = serializers.IntegerField()
    
    # Key dates
    next_expiry_date = serializers.DateField(allow_null=True)
    next_renewal_due = serializers.DateField(allow_null=True)
    
    # Risk indicators
    compliance_score = serializers.DecimalField(max_digits=5, decimal_places=2)
    risk_level = serializers.CharField()


class CertificateExpiryAlertSerializer(serializers.Serializer):
    """Serializer for certificate expiry alerts"""
    
    alert_type = serializers.ChoiceField(choices=[
        ('EXPIRING_SOON', 'Expiring Soon'),
        ('EXPIRED', 'Expired'),
        ('RENEWAL_DUE', 'Renewal Due')
    ])
    
    certificates = FitnessCertificateSummarySerializer(many=True)
    trainset_count = serializers.IntegerField()
    total_certificates = serializers.IntegerField()
    
    # Time-based grouping
    expiring_today = serializers.IntegerField()
    expiring_this_week = serializers.IntegerField()
    expiring_this_month = serializers.IntegerField()
    
    # Priority breakdown
    high_priority_count = serializers.IntegerField()
    medium_priority_count = serializers.IntegerField()
    low_priority_count = serializers.IntegerField()


class InspectionCapacitySerializer(serializers.Serializer):
    """Serializer for inspection capacity and scheduling"""
    
    date = serializers.DateField()
    available_slots = serializers.IntegerField()
    scheduled_inspections = serializers.IntegerField()
    capacity_utilization = serializers.DecimalField(max_digits=5, decimal_places=2)
    
    # Resource availability
    available_inspectors = serializers.IntegerField()
    available_bays = serializers.IntegerField()
    
    # Inspection types scheduled
    new_certificate_inspections = serializers.IntegerField()
    renewal_inspections = serializers.IntegerField()
    follow_up_inspections = serializers.IntegerField()
    
    # Estimated workload
    total_estimated_hours = serializers.DecimalField(max_digits=8, decimal_places=2)
    overtime_hours_required = serializers.DecimalField(max_digits=8, decimal_places=2)


class CertificateValidationSerializer(serializers.Serializer):
    """Serializer for certificate validation requests"""
    
    certificate_number = serializers.CharField(max_length=50)
    trainset_number = serializers.CharField(max_length=20)
    validation_date = serializers.DateField(default=date.today)
    
    def validate(self, data):
        """Validate certificate exists and matches trainset"""
        try:
            certificate = FitnessCertificate.objects.get(
                certificate_number=data['certificate_number']
            )
            if certificate.trainset.trainset_number != data['trainset_number']:
                raise serializers.ValidationError(
                    "Certificate does not belong to specified trainset"
                )
            data['certificate'] = certificate
        except FitnessCertificate.DoesNotExist:
            raise serializers.ValidationError(
                "Certificate not found"
            )
        
        return data


class CertificateValidationResponseSerializer(serializers.Serializer):
    """Serializer for certificate validation responses"""
    
    is_valid = serializers.BooleanField()
    certificate_status = serializers.CharField()
    compliance_status = serializers.CharField()
    expiry_date = serializers.DateField()
    days_to_expiry = serializers.IntegerField(allow_null=True)
    
    # Validation details
    validation_timestamp = serializers.DateTimeField()
    validated_by = serializers.CharField()
    
    # Certificate details
    certificate_type = serializers.CharField()
    category = serializers.CharField()
    issue_date = serializers.DateField()
    
    # Conditions and restrictions
    conditions = serializers.CharField(allow_blank=True)
    operational_limitations = serializers.ListField(
        child=serializers.CharField(),
        allow_empty=True
    )
    
    # Warning flags
    warnings = serializers.ListField(
        child=serializers.CharField(),
        allow_empty=True
    )


# Create/Update serializers with additional validation

class CertificateCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating new certificates"""
    
    class Meta:
        model = FitnessCertificate
        fields = [
            'certificate_type', 'trainset', 'expiry_date', 'inspection_date',
            'inspection_duration_hours', 'inspection_location', 'inspector',
            'test_results', 'compliance_score', 'defects_found', 'corrective_actions',
            'conditions', 'operational_limitations', 'inspection_cost', 'certification_fee'
        ]
    
    def validate(self, data):
        """Additional validation for certificate creation"""
        # Check for existing active certificate of same type for trainset
        existing = FitnessCertificate.objects.filter(
            trainset=data['trainset'],
            certificate_type=data['certificate_type'],
            status=FitnessCertificate.CertificateStatus.ISSUED
        ).first()
        
        if existing and existing.is_valid:
            raise serializers.ValidationError(
                f"Active certificate of type {data['certificate_type'].name} "
                f"already exists for trainset {data['trainset'].trainset_number}"
            )
        
        # Validate expiry date
        if data['expiry_date'] <= date.today():
            raise serializers.ValidationError(
                "Expiry date must be in the future"
            )
        
        # Validate inspection date
        if data.get('inspection_date') and data['inspection_date'] > date.today():
            raise serializers.ValidationError(
                "Inspection date cannot be in the future"
            )
        
        return data


class InspectionScheduleCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating inspection schedules"""
    
    class Meta:
        model = InspectionSchedule
        fields = [
            'trainset', 'certificate_types', 'inspection_type', 'scheduled_date',
            'scheduled_time', 'estimated_duration_hours', 'inspection_location',
            'depot', 'inspection_bay', 'lead_inspector', 'prerequisite_certificates',
            'prerequisite_maintenance', 'estimated_cost'
        ]
    
    def validate(self, data):
        """Validate inspection schedule creation"""
        # Check trainset availability
        trainset = data['trainset']
        scheduled_datetime = timezone.datetime.combine(
            data['scheduled_date'], 
            data['scheduled_time']
        )
        
        # Check for conflicting schedules
        conflicting_schedules = InspectionSchedule.objects.filter(
            trainset=trainset,
            scheduled_date=data['scheduled_date'],
            status__in=[
                InspectionSchedule.ScheduleStatus.SCHEDULED,
                InspectionSchedule.ScheduleStatus.CONFIRMED,
                InspectionSchedule.ScheduleStatus.IN_PROGRESS
            ]
        ).exclude(
            # Exclude current instance if updating
            pk=self.instance.pk if self.instance else None
        )
        
        if conflicting_schedules.exists():
            raise serializers.ValidationError(
                f"Trainset {trainset.trainset_number} already has inspection "
                f"scheduled for {data['scheduled_date']}"
            )
        
        # Check inspector availability
        inspector = data['lead_inspector']
        inspector_schedules = InspectionSchedule.objects.filter(
            lead_inspector=inspector,
            scheduled_date=data['scheduled_date'],
            status__in=[
                InspectionSchedule.ScheduleStatus.SCHEDULED,
                InspectionSchedule.ScheduleStatus.CONFIRMED,
                InspectionSchedule.ScheduleStatus.IN_PROGRESS
            ]
        )
        
        if inspector_schedules.exists():
            raise serializers.ValidationError(
                f"Inspector {inspector.get_full_name()} already has inspection "
                f"scheduled for {data['scheduled_date']}"
            )
        
        # Validate prerequisite certificates are valid
        for prereq_cert in data.get('prerequisite_certificates', []):
            if not prereq_cert.is_valid:
                raise serializers.ValidationError(
                    f"Prerequisite certificate {prereq_cert.certificate_number} "
                    f"is not valid"
                )
        
        return data