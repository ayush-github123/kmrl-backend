"""
Fitness Certificates Models for KMRL Train Induction System
Handles fitness certificates issued by Rolling-Stock, Signalling and Telecom departments
"""

from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from common.models import BaseModel, StatusMixin, ValidityMixin, AuditMixin, PriorityMixin
from decimal import Decimal
import uuid
from datetime import date, timedelta


class CertificateCategory(BaseModel):
    """
    Main categories of fitness certificates (Rolling-Stock, Signalling, Telecom)
    """
    class CategoryType(models.TextChoices):
        ROLLING_STOCK = 'ROLLING_STOCK', 'Rolling Stock'
        SIGNALLING = 'SIGNALLING', 'Signalling'
        TELECOM = 'TELECOM', 'Telecom'
        ELECTRICAL = 'ELECTRICAL', 'Electrical'
        MECHANICAL = 'MECHANICAL', 'Mechanical'
        SAFETY = 'SAFETY', 'Safety Systems'
        ENVIRONMENTAL = 'ENVIRONMENTAL', 'Environmental'

    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    category_type = models.CharField(
        max_length=20,
        choices=CategoryType.choices
    )
    description = models.TextField(blank=True)
    
    # Issuing department
    issuing_department = models.ForeignKey(
        'accounts.Department',
        on_delete=models.PROTECT,
        related_name='certificate_categories'
    )
    
    # Validity settings
    default_validity_days = models.PositiveIntegerField(
        default=365,
        help_text="Default validity period in days"
    )
    warning_days_before_expiry = models.PositiveIntegerField(
        default=30,
        help_text="Days before expiry to send warning notifications"
    )
    
    # Compliance and regulatory
    is_mandatory = models.BooleanField(
        default=True,
        help_text="Required for revenue service"
    )
    regulatory_reference = models.CharField(
        max_length=200,
        blank=True,
        help_text="Reference to regulatory requirement"
    )
    compliance_standard = models.CharField(
        max_length=100,
        blank=True,
        help_text="Applicable compliance standard"
    )
    
    # Priority and scheduling
    priority_level = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Priority level (1=highest, 5=lowest)"
    )
    requires_pre_inspection = models.BooleanField(
        default=False,
        help_text="Requires pre-inspection before certificate issuance"
    )
    
    class Meta:
        db_table = 'fitness_certificate_categories'
        verbose_name = 'Certificate Category'
        verbose_name_plural = 'Certificate Categories'
        ordering = ['category_type', 'priority_level', 'name']

    def __str__(self):
        return f"{self.name} ({self.code})"

    @property
    def department_name(self):
        """Get issuing department name"""
        return self.issuing_department.name if self.issuing_department else "Unknown"


class CertificateType(BaseModel, PriorityMixin):
    """
    Specific types of fitness certificates within categories
    """
    class InspectionLevel(models.TextChoices):
        BASIC = 'BASIC', 'Basic Inspection'
        DETAILED = 'DETAILED', 'Detailed Inspection'
        COMPREHENSIVE = 'COMPREHENSIVE', 'Comprehensive Testing'
        OVERHAUL = 'OVERHAUL', 'Major Overhaul'

    category = models.ForeignKey(
        CertificateCategory,
        on_delete=models.CASCADE,
        related_name='certificate_types'
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30, unique=True)
    description = models.TextField(blank=True)
    
    # Inspection requirements
    inspection_level = models.CharField(
        max_length=20,
        choices=InspectionLevel.choices,
        default=InspectionLevel.BASIC
    )
    inspection_checklist = models.JSONField(
        default=list,
        blank=True,
        help_text="List of inspection items required"
    )
    
    # Validity and scheduling
    validity_period_days = models.PositiveIntegerField(
        help_text="Certificate validity in days"
    )
    grace_period_days = models.PositiveIntegerField(
        default=0,
        help_text="Grace period after expiry"
    )
    renewal_period_days = models.PositiveIntegerField(
        default=30,
        help_text="Renewal period before expiry"
    )
    
    # Testing requirements
    requires_static_testing = models.BooleanField(default=False)
    requires_dynamic_testing = models.BooleanField(default=False)
    requires_load_testing = models.BooleanField(default=False)
    requires_environmental_testing = models.BooleanField(default=False)
    
    # Cost and resource requirements
    estimated_inspection_hours = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal('1.00'),
        help_text="Estimated hours for inspection"
    )
    inspection_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Cost of inspection and certification"
    )
    requires_specialized_equipment = models.BooleanField(default=False)
    equipment_required = models.JSONField(
        default=list,
        blank=True,
        help_text="List of specialized equipment required"
    )
    
    # Dependencies
    prerequisite_certificates = models.ManyToManyField(
        'self',
        blank=True,
        symmetrical=False,
        related_name='dependent_certificates',
        help_text="Other certificates required before this one"
    )
    
    # Applicable components/systems
    applicable_components = models.JSONField(
        default=list,
        blank=True,
        help_text="List of trainset components this applies to"
    )
    applicable_systems = models.JSONField(
        default=list,
        blank=True,
        help_text="List of trainset systems this applies to"
    )
    
    class Meta:
        db_table = 'fitness_certificate_types'
        verbose_name = 'Certificate Type'
        verbose_name_plural = 'Certificate Types'
        unique_together = [['category', 'name']]
        ordering = ['category', 'name']

    def __str__(self):
        return f"{self.category.name} - {self.name}"

    def clean(self):
        """Validate certificate type data"""
        if self.validity_period_days <= 0:
            raise ValidationError("Validity period must be positive")
        if self.grace_period_days < 0:
            raise ValidationError("Grace period cannot be negative")
        if self.renewal_period_days <= 0:
            raise ValidationError("Renewal period must be positive")

    @property
    def total_validity_days(self):
        """Total validity including grace period"""
        return self.validity_period_days + self.grace_period_days


class FitnessCertificate(BaseModel, StatusMixin, ValidityMixin, AuditMixin):
    """
    Individual fitness certificates issued to trainsets
    """
    class CertificateStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending Inspection'
        IN_PROGRESS = 'IN_PROGRESS', 'Inspection In Progress'
        ISSUED = 'ISSUED', 'Certificate Issued'
        EXPIRED = 'EXPIRED', 'Certificate Expired'
        SUSPENDED = 'SUSPENDED', 'Certificate Suspended'
        REVOKED = 'REVOKED', 'Certificate Revoked'
        RENEWED = 'RENEWED', 'Certificate Renewed'
        CANCELLED = 'CANCELLED', 'Certificate Cancelled'

    class ComplianceStatus(models.TextChoices):
        COMPLIANT = 'COMPLIANT', 'Fully Compliant'
        NON_COMPLIANT = 'NON_COMPLIANT', 'Non-Compliant'
        CONDITIONAL = 'CONDITIONAL', 'Conditionally Compliant'
        UNDER_REVIEW = 'UNDER_REVIEW', 'Under Review'

    # Certificate identification
    certificate_number = models.CharField(max_length=50, unique=True)
    certificate_type = models.ForeignKey(
        CertificateType,
        on_delete=models.PROTECT,
        related_name='certificates'
    )
    
    # Trainset association
    trainset = models.ForeignKey(
        'fleet_management.Trainset',
        on_delete=models.CASCADE,
        related_name='fitness_certificates'
    )
    
    # Certificate status
    status = models.CharField(
        max_length=20,
        choices=CertificateStatus.choices,
        default=CertificateStatus.PENDING
    )
    compliance_status = models.CharField(
        max_length=20,
        choices=ComplianceStatus.choices,
        default=ComplianceStatus.UNDER_REVIEW
    )
    
    # Validity dates
    issue_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField()
    grace_period_end = models.DateField(null=True, blank=True)
    
    # Inspection details
    inspection_date = models.DateField(null=True, blank=True)
    inspection_duration_hours = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True
    )
    inspection_location = models.CharField(max_length=200, blank=True)
    
    # Personnel involved
    issued_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='issued_certificates',
        null=True,
        blank=True
    )
    inspector = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='inspected_certificates',
        null=True,
        blank=True
    )
    approved_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='approved_certificates',
        null=True,
        blank=True
    )
    
    # Test results and compliance
    test_results = models.JSONField(
        default=dict,
        blank=True,
        help_text="Detailed test results and measurements"
    )
    compliance_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Overall compliance score (0-100)"
    )
    defects_found = models.JSONField(
        default=list,
        blank=True,
        help_text="List of defects or issues identified"
    )
    corrective_actions = models.JSONField(
        default=list,
        blank=True,
        help_text="Required corrective actions"
    )
    
    # Conditions and restrictions
    conditions = models.TextField(
        blank=True,
        help_text="Special conditions or restrictions"
    )
    operational_limitations = models.JSONField(
        default=list,
        blank=True,
        help_text="Any operational limitations imposed"
    )
    
    # Cost tracking
    inspection_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00')
    )
    certification_fee = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal('0.00')
    )
    
    # Digital certificate
    certificate_document = models.URLField(
        blank=True,
        help_text="URL to certificate document"
    )
    qr_code_data = models.TextField(
        blank=True,
        help_text="QR code data for verification"
    )
    digital_signature = models.TextField(
        blank=True,
        help_text="Digital signature for authenticity"
    )
    
    # Renewal tracking
    renewal_initiated = models.BooleanField(default=False)
    renewal_initiated_date = models.DateField(null=True, blank=True)
    renewal_due_notification_sent = models.BooleanField(default=False)
    expiry_warning_sent = models.BooleanField(default=False)
    
    class Meta:
        db_table = 'fitness_certificates'
        verbose_name = 'Fitness Certificate'
        verbose_name_plural = 'Fitness Certificates'
        ordering = ['-issue_date', '-expiry_date']
        indexes = [
            models.Index(fields=['trainset', 'certificate_type']),
            models.Index(fields=['status']),
            models.Index(fields=['expiry_date']),
            models.Index(fields=['issue_date']),
            models.Index(fields=['compliance_status']),
        ]
        unique_together = [['trainset', 'certificate_type', 'issue_date']]

    def __str__(self):
        return f"{self.certificate_number} - {self.trainset.trainset_number}"

    def clean(self):
        """Validate certificate data"""
        if self.issue_date and self.expiry_date:
            if self.issue_date >= self.expiry_date:
                raise ValidationError("Issue date must be before expiry date")
        
        if self.grace_period_end and self.expiry_date:
            if self.grace_period_end <= self.expiry_date:
                raise ValidationError("Grace period end must be after expiry date")

    def save(self, *args, **kwargs):
        # Auto-generate certificate number if not provided
        if not self.certificate_number:
            self.certificate_number = self.generate_certificate_number()
        
        # Calculate grace period end if not set
        if not self.grace_period_end and self.expiry_date:
            grace_days = self.certificate_type.grace_period_days
            if grace_days > 0:
                self.grace_period_end = self.expiry_date + timedelta(days=grace_days)
        
        # set the valid_from and valid_to automatically
        if not self.valid_from:
            self.valid_from = self.issue_date or timezone.now().date()
        if not self.valid_until and self.expiry_date:
            self.valid_until = self.expiry_date
        super().save(*args, **kwargs)

    def generate_certificate_number(self):
        """Generate unique certificate number"""
        prefix = f"{self.certificate_type.code}"
        year = timezone.now().year
        # Get the next sequence number for this type and year
        last_cert = FitnessCertificate.objects.filter(
            certificate_type=self.certificate_type,
            created_at__year=year
        ).order_by('-created_at').first()
        
        if last_cert and last_cert.certificate_number.startswith(prefix):
            try:
                last_seq = int(last_cert.certificate_number.split('-')[-1])
                next_seq = last_seq + 1
            except (ValueError, IndexError):
                next_seq = 1
        else:
            next_seq = 1
        
        return f"{prefix}-{year}-{next_seq:04d}"

    @property
    def is_valid(self):
        """Check if certificate is currently valid"""
        today = date.today()
        return (
            self.status == self.CertificateStatus.ISSUED and
            self.expiry_date >= today
        )

    @property
    def is_in_grace_period(self):
        """Check if certificate is in grace period"""
        today = date.today()
        return (
            self.expiry_date < today and
            self.grace_period_end and
            self.grace_period_end >= today
        )

    @property
    def days_to_expiry(self):
        """Calculate days until expiry"""
        if self.expiry_date:
            return (self.expiry_date - date.today()).days
        return None

    @property
    def is_renewal_due(self):
        """Check if certificate renewal is due"""
        if not self.expiry_date:
            return False
        renewal_date = self.expiry_date - timedelta(
            days=self.certificate_type.renewal_period_days
        )
        return date.today() >= renewal_date

    def issue_certificate(self, user, inspection_data=None):
        """Issue the certificate"""
        self.status = self.CertificateStatus.ISSUED
        self.issue_date = date.today()
        self.issued_by = user
        
        if inspection_data:
            self.test_results = inspection_data.get('test_results', {})
            self.compliance_score = inspection_data.get('compliance_score')
            self.defects_found = inspection_data.get('defects_found', [])
            self.corrective_actions = inspection_data.get('corrective_actions', [])
            self.conditions = inspection_data.get('conditions', '')
            self.operational_limitations = inspection_data.get('limitations', [])
        
        # Set compliance status based on results
        if self.defects_found:
            if any(defect.get('severity') == 'CRITICAL' for defect in self.defects_found):
                self.compliance_status = self.ComplianceStatus.NON_COMPLIANT
            else:
                self.compliance_status = self.ComplianceStatus.CONDITIONAL
        else:
            self.compliance_status = self.ComplianceStatus.COMPLIANT
        
        self.save()

    def suspend_certificate(self, user, reason):
        """Suspend the certificate"""
        self.status = self.CertificateStatus.SUSPENDED
        # Create suspension record
        CertificateAction.objects.create(
            certificate=self,
            action_type=CertificateAction.ActionType.SUSPEND,
            performed_by=user,
            reason=reason,
            created_by=user
        )
        self.save()

    def revoke_certificate(self, user, reason):
        """Revoke the certificate"""
        self.status = self.CertificateStatus.REVOKED
        # Create revocation record
        CertificateAction.objects.create(
            certificate=self,
            action_type=CertificateAction.ActionType.REVOKE,
            performed_by=user,
            reason=reason,
            created_by=user
        )
        self.save()


class CertificateAction(BaseModel, AuditMixin):
    """
    Track all actions performed on certificates (suspend, revoke, renew, etc.)
    """
    class ActionType(models.TextChoices):
        ISSUE = 'ISSUE', 'Certificate Issued'
        RENEW = 'RENEW', 'Certificate Renewed'
        SUSPEND = 'SUSPEND', 'Certificate Suspended'
        REVOKE = 'REVOKE', 'Certificate Revoked'
        REINSTATE = 'REINSTATE', 'Certificate Reinstated'
        EXTEND = 'EXTEND', 'Validity Extended'
        AMEND = 'AMEND', 'Certificate Amended'
        CANCEL = 'CANCEL', 'Certificate Cancelled'

    certificate = models.ForeignKey(
        FitnessCertificate,
        on_delete=models.CASCADE,
        related_name='actions'
    )
    action_type = models.CharField(
        max_length=20,
        choices=ActionType.choices
    )
    performed_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='certificate_actions_performed'
    )
    action_date = models.DateTimeField(default=timezone.now)
    
    # Action details
    reason = models.TextField()
    previous_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20, blank=True)
    previous_expiry_date = models.DateField(null=True, blank=True)
    new_expiry_date = models.DateField(null=True, blank=True)
    
    # Supporting information
    supporting_documents = models.JSONField(
        default=list,
        blank=True,
        help_text="List of supporting document URLs"
    )
    approval_reference = models.CharField(max_length=100, blank=True)
    
    class Meta:
        db_table = 'fitness_certificate_actions'
        verbose_name = 'Certificate Action'
        verbose_name_plural = 'Certificate Actions'
        ordering = ['-action_date']

    def __str__(self):
        return f"{self.certificate.certificate_number} - {self.action_type}"


class InspectionSchedule(BaseModel, StatusMixin, AuditMixin):
    """
    Schedule inspections for trainsets to obtain/renew certificates
    """
    class ScheduleStatus(models.TextChoices):
        SCHEDULED = 'SCHEDULED', 'Scheduled'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'
        RESCHEDULED = 'RESCHEDULED', 'Rescheduled'

    class InspectionType(models.TextChoices):
        NEW_CERTIFICATE = 'NEW', 'New Certificate'
        RENEWAL = 'RENEWAL', 'Certificate Renewal'
        FOLLOW_UP = 'FOLLOW_UP', 'Follow-up Inspection'
        SPOT_CHECK = 'SPOT_CHECK', 'Spot Check'
        INCIDENT_RELATED = 'INCIDENT', 'Incident Related'

    # Schedule identification
    schedule_id = models.CharField(max_length=30, unique=True)
    
    # Inspection details
    trainset = models.ForeignKey(
        'fleet_management.Trainset',
        on_delete=models.CASCADE,
        related_name='inspection_schedules'
    )
    certificate_types = models.ManyToManyField(
        CertificateType,
        related_name='inspection_schedules',
        help_text="Certificate types to be inspected"
    )
    inspection_type = models.CharField(
        max_length=20,
        choices=InspectionType.choices,
        default=InspectionType.NEW_CERTIFICATE
    )
    
    # Scheduling
    scheduled_date = models.DateField()
    scheduled_time = models.TimeField()
    estimated_duration_hours = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal('4.00')
    )
    status = models.CharField(
        max_length=20,
        choices=ScheduleStatus.choices,
        default=ScheduleStatus.SCHEDULED
    )
    
    # Location and resources
    inspection_location = models.CharField(max_length=200)
    depot = models.ForeignKey(
        'depot_management.Depot',
        on_delete=models.PROTECT,
        related_name='inspection_schedules',
        null=True,
        blank=True
    )
    inspection_bay = models.ForeignKey(
        'depot_management.StablingBay',
        on_delete=models.SET_NULL,
        related_name='inspection_schedules',
        null=True,
        blank=True
    )
    
    # Personnel assignment
    lead_inspector = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='led_inspections'
    )
    inspection_team = models.ManyToManyField(
        'accounts.User',
        through='InspectionTeamMember',
        through_fields=("inspection_schedule", "inspector"),
        related_name='inspection_schedules'
    )
    
    # Prerequisites and dependencies
    prerequisite_certificates = models.ManyToManyField(
        FitnessCertificate,
        blank=True,
        related_name='dependent_inspections',
        help_text="Certificates that must be valid for this inspection"
    )
    prerequisite_maintenance = models.JSONField(
        default=list,
        blank=True,
        help_text="Maintenance activities that must be completed first"
    )
    
    # Execution tracking
    actual_start_time = models.DateTimeField(null=True, blank=True)
    actual_end_time = models.DateTimeField(null=True, blank=True)
    actual_duration_hours = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Results
    inspection_results = models.JSONField(
        default=dict,
        blank=True,
        help_text="Detailed inspection results"
    )
    defects_identified = models.JSONField(
        default=list,
        blank=True,
        help_text="Defects or issues found during inspection"
    )
    recommendations = models.TextField(blank=True)
    
    # Follow-up requirements
    requires_follow_up = models.BooleanField(default=False)
    follow_up_date = models.DateField(null=True, blank=True)
    follow_up_notes = models.TextField(blank=True)
    
    # Cost and billing
    estimated_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00')
    )
    actual_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    class Meta:
        db_table = 'fitness_inspection_schedules'
        verbose_name = 'Inspection Schedule'
        verbose_name_plural = 'Inspection Schedules'
        ordering = ['scheduled_date', 'scheduled_time']
        indexes = [
            models.Index(fields=['trainset', 'scheduled_date']),
            models.Index(fields=['status']),
            models.Index(fields=['lead_inspector']),
        ]

    def __str__(self):
        return f"{self.schedule_id} - {self.trainset.trainset_number} - {self.scheduled_date}"

    def save(self, *args, **kwargs):
        if not self.schedule_id:
            self.schedule_id = self.generate_schedule_id()
        super().save(*args, **kwargs)

    def generate_schedule_id(self):
        """Generate unique schedule ID"""
        today = timezone.now()
        prefix = f"INSP-{today.year}{today.month:02d}"
        
        # Get the next sequence number for this month
        last_schedule = InspectionSchedule.objects.filter(
            schedule_id__startswith=prefix
        ).order_by('-created_at').first()
        
        if last_schedule:
            try:
                last_seq = int(last_schedule.schedule_id.split('-')[-1])
                next_seq = last_seq + 1
            except (ValueError, IndexError):
                next_seq = 1
        else:
            next_seq = 1
        
        return f"{prefix}-{next_seq:04d}"

    @property
    def can_proceed(self):
        """Check if inspection can proceed (prerequisites met)"""
        # Check prerequisite certificates
        for cert in self.prerequisite_certificates.all():
            if not cert.is_valid:
                return False
        
        # Check if trainset is available
        if self.trainset.service_status not in ['STANDBY', 'MAINTENANCE']:
            return False
        
        return True

    def start_inspection(self, user):
        """Start the inspection"""
        if not self.can_proceed:
            raise ValidationError("Prerequisites not met for inspection")
        
        self.status = self.ScheduleStatus.IN_PROGRESS
        self.actual_start_time = timezone.now()
        self.save()

    def complete_inspection(self, results, user):
        """Complete the inspection with results"""
        self.status = self.ScheduleStatus.COMPLETED
        self.actual_end_time = timezone.now()
        
        if self.actual_start_time:
            duration = self.actual_end_time - self.actual_start_time
            self.actual_duration_hours = Decimal(str(duration.total_seconds() / 3600))
        
        self.inspection_results = results
        self.defects_identified = results.get('defects', [])
        self.recommendations = results.get('recommendations', '')
        
        # Set follow-up requirements if needed
        if self.defects_identified:
            critical_defects = [d for d in self.defects_identified if d.get('severity') == 'CRITICAL']
            if critical_defects:
                self.requires_follow_up = True
                self.follow_up_date = date.today() + timedelta(days=7)
        
        self.save()


class InspectionTeamMember(BaseModel):
    """
    Through model for inspection team assignments
    """
    class Role(models.TextChoices):
        LEAD_INSPECTOR = 'LEAD', 'Lead Inspector'
        INSPECTOR = 'INSPECTOR', 'Inspector'
        SPECIALIST = 'SPECIALIST', 'Specialist'
        TRAINEE = 'TRAINEE', 'Trainee'
        OBSERVER = 'OBSERVER', 'Observer'

    inspection_schedule = models.ForeignKey(
        InspectionSchedule,
        on_delete=models.CASCADE,
        related_name='team_members'
    )
    inspector = models.ForeignKey(
        'accounts.User',
        on_delete=models.CASCADE
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.INSPECTOR
    )
    specialization = models.CharField(max_length=100, blank=True)
    responsibilities = models.JSONField(
        default=list,
        blank=True,
        help_text="Specific responsibilities during inspection"
    )
    
    class Meta:
        db_table = 'fitness_inspection_team_members'
        unique_together = [['inspection_schedule', 'inspector']]
        verbose_name = 'Inspection Team Member'
        verbose_name_plural = 'Inspection Team Members'

    def __str__(self):
        return f"{self.inspection_schedule.schedule_id} - {self.inspector.get_full_name()} ({self.role})"


class CertificateRenewal(BaseModel, StatusMixin, AuditMixin):
    """
    Track certificate renewal processes
    """
    class RenewalStatus(models.TextChoices):
        INITIATED = 'INITIATED', 'Renewal Initiated'
        SCHEDULED = 'SCHEDULED', 'Inspection Scheduled'
        IN_PROGRESS = 'IN_PROGRESS', 'Renewal In Progress'
        COMPLETED = 'COMPLETED', 'Renewal Completed'
        REJECTED = 'REJECTED', 'Renewal Rejected'
        CANCELLED = 'CANCELLED', 'Renewal Cancelled'

    # Original certificate being renewed
    original_certificate = models.ForeignKey(
        FitnessCertificate,
        on_delete=models.CASCADE,
        related_name='renewals'
    )
    
    # New certificate (created after successful renewal)
    new_certificate = models.ForeignKey(
        FitnessCertificate,
        on_delete=models.SET_NULL,
        related_name='renewal_source',
        null=True,
        blank=True
    )
    
    # Renewal process details
    renewal_status = models.CharField(
        max_length=20,
        choices=RenewalStatus.choices,
        default=RenewalStatus.INITIATED
    )
    initiated_date = models.DateField(default=date.today)
    initiated_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='initiated_renewals'
    )
    
    # Renewal requirements
    requires_full_inspection = models.BooleanField(default=True)
    requires_documentation_review = models.BooleanField(default=True)
    requires_performance_testing = models.BooleanField(default=False)
    
    # Associated inspection
    inspection_schedule = models.ForeignKey(
        InspectionSchedule,
        on_delete=models.SET_NULL,
        related_name='certificate_renewals',
        null=True,
        blank=True
    )
    
    # Process tracking
    documentation_submitted = models.BooleanField(default=False)
    documentation_approved = models.BooleanField(default=False)
    inspection_completed = models.BooleanField(default=False)
    renewal_approved = models.BooleanField(default=False)
    
    # Renewal decision
    approved_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='approved_renewals',
        null=True,
        blank=True
    )
    approval_date = models.DateField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    
    # Cost tracking
    renewal_fee = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal('0.00')
    )
    inspection_cost = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal('0.00')
    )
    
    # Process notes
    notes = models.TextField(blank=True)
    conditions_for_renewal = models.TextField(blank=True)
    
    class Meta:
        db_table = 'fitness_certificate_renewals'
        verbose_name = 'Certificate Renewal'
        verbose_name_plural = 'Certificate Renewals'
        ordering = ['-initiated_date']
        indexes = [
            models.Index(fields=['original_certificate', 'renewal_status']),
            models.Index(fields=['initiated_date']),
        ]

    def __str__(self):
        return f"Renewal of {self.original_certificate.certificate_number}"

    def approve_renewal(self, user, new_expiry_date):
        """Approve the renewal and create new certificate"""
        # Create new certificate
        new_cert = FitnessCertificate.objects.create(
            certificate_type=self.original_certificate.certificate_type,
            trainset=self.original_certificate.trainset,
            issue_date=date.today(),
            expiry_date=new_expiry_date,
            issued_by=user,
            status=FitnessCertificate.CertificateStatus.ISSUED,
            compliance_status=FitnessCertificate.ComplianceStatus.COMPLIANT,
            created_by=user
        )
        
        # Update renewal record
        self.new_certificate = new_cert
        self.renewal_status = self.RenewalStatus.COMPLETED
        self.approved_by = user
        self.approval_date = date.today()
        self.renewal_approved = True
        
        # Mark original certificate as renewed
        self.original_certificate.status = FitnessCertificate.CertificateStatus.RENEWED
        self.original_certificate.save()
        
        self.save()
        return new_cert


class CertificateCompliance(BaseModel):
    """
    Track compliance status and requirements for trainsets
    """
    class ComplianceLevel(models.TextChoices):
        FULL_COMPLIANCE = 'FULL', 'Full Compliance'
        CONDITIONAL_COMPLIANCE = 'CONDITIONAL', 'Conditional Compliance'  
        NON_COMPLIANCE = 'NON_COMPLIANT', 'Non-Compliant'
        UNDER_REVIEW = 'REVIEW', 'Under Review'
        GRACE_PERIOD = 'GRACE', 'Grace Period'

    trainset = models.OneToOneField(
        'fleet_management.Trainset',
        on_delete=models.CASCADE,
        related_name='certificate_compliance'
    )
    
    # Overall compliance status
    overall_compliance = models.CharField(
        max_length=20,
        choices=ComplianceLevel.choices,
        default=ComplianceLevel.UNDER_REVIEW
    )
    last_assessment_date = models.DateField(auto_now=True)
    next_assessment_due = models.DateField()
    
    # Mandatory certificates status
    rolling_stock_compliant = models.BooleanField(default=False)
    signalling_compliant = models.BooleanField(default=False)
    telecom_compliant = models.BooleanField(default=False)
    
    # Certificate counts
    total_certificates_required = models.PositiveIntegerField(default=0)
    valid_certificates_count = models.PositiveIntegerField(default=0)
    expired_certificates_count = models.PositiveIntegerField(default=0)
    expiring_soon_count = models.PositiveIntegerField(default=0)
    
    # Service eligibility
    eligible_for_revenue_service = models.BooleanField(default=False)
    service_restrictions = models.JSONField(
        default=list,
        blank=True,
        help_text="Any restrictions on service operations"
    )
    
    # Risk assessment
    compliance_risk_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Risk score based on certificate status (0-100)"
    )
    
    # Key dates
    earliest_certificate_expiry = models.DateField(null=True, blank=True)
    latest_certificate_expiry = models.DateField(null=True, blank=True)
    
    # Notifications
    warnings_sent = models.PositiveIntegerField(default=0)
    last_warning_sent = models.DateField(null=True, blank=True)
    
    class Meta:
        db_table = 'fitness_certificate_compliance'
        verbose_name = 'Certificate Compliance'
        verbose_name_plural = 'Certificate Compliance'

    def __str__(self):
        return f"{self.trainset.trainset_number} - {self.overall_compliance}"

    def update_compliance_status(self):
        """Recalculate compliance status based on current certificates"""
        active_certificates = self.trainset.fitness_certificates.filter(
            status=FitnessCertificate.CertificateStatus.ISSUED
        )
        
        today = date.today()
        valid_certs = []
        expired_certs = []
        expiring_soon_certs = []
        
        for cert in active_certificates:
            if cert.is_valid:
                valid_certs.append(cert)
                # Check if expiring within 30 days
                if cert.days_to_expiry and cert.days_to_expiry <= 30:
                    expiring_soon_certs.append(cert)
            elif cert.expiry_date < today:
                if cert.is_in_grace_period:
                    valid_certs.append(cert)  # Still valid in grace period
                else:
                    expired_certs.append(cert)
        
        # Update counts
        self.valid_certificates_count = len(valid_certs)
        self.expired_certificates_count = len(expired_certs)
        self.expiring_soon_count = len(expiring_soon_certs)
        
        # Check mandatory certificate categories
        mandatory_categories = ['ROLLING_STOCK', 'SIGNALLING', 'TELECOM']
        self.rolling_stock_compliant = self._has_valid_certificate('ROLLING_STOCK')
        self.signalling_compliant = self._has_valid_certificate('SIGNALLING')
        self.telecom_compliant = self._has_valid_certificate('TELECOM')
        
        # Determine overall compliance
        if self.expired_certificates_count > 0:
            # Check if any expired certificates are mandatory
            mandatory_expired = any(
                cert.certificate_type.category.category_type in mandatory_categories
                for cert in expired_certs
            )
            if mandatory_expired:
                self.overall_compliance = self.ComplianceLevel.NON_COMPLIANCE
            else:
                self.overall_compliance = self.ComplianceLevel.CONDITIONAL_COMPLIANCE
        elif self.expiring_soon_count > 0:
            self.overall_compliance = self.ComplianceLevel.CONDITIONAL_COMPLIANCE
        else:
            if (self.rolling_stock_compliant and 
                self.signalling_compliant and 
                self.telecom_compliant):
                self.overall_compliance = self.ComplianceLevel.FULL_COMPLIANCE
            else:
                self.overall_compliance = self.ComplianceLevel.NON_COMPLIANCE
        
        # Update service eligibility
        self.eligible_for_revenue_service = (
            self.overall_compliance in [
                self.ComplianceLevel.FULL_COMPLIANCE,
                self.ComplianceLevel.CONDITIONAL_COMPLIANCE
            ] and
            self.rolling_stock_compliant and
            self.signalling_compliant and
            self.telecom_compliant
        )
        
        # Calculate risk score
        self.compliance_risk_score = self._calculate_risk_score()
        
        # Update key dates
        if valid_certs:
            expiry_dates = [cert.expiry_date for cert in valid_certs if cert.expiry_date]
            if expiry_dates:
                self.earliest_certificate_expiry = min(expiry_dates)
                self.latest_certificate_expiry = max(expiry_dates)
        
        self.save()

    def _has_valid_certificate(self, category_type):
        """Check if trainset has valid certificate for category"""
        return self.trainset.fitness_certificates.filter(
            certificate_type__category__category_type=category_type,
            status=FitnessCertificate.CertificateStatus.ISSUED,
            expiry_date__gte=date.today()
        ).exists()

    def _calculate_risk_score(self):
        """Calculate compliance risk score"""
        base_score = 0
        
        # Add points for expired certificates
        base_score += self.expired_certificates_count * 25
        
        # Add points for expiring certificates
        base_score += self.expiring_soon_count * 10
        
        # Add points for missing mandatory certificates
        if not self.rolling_stock_compliant:
            base_score += 30
        if not self.signalling_compliant:
            base_score += 25
        if not self.telecom_compliant:
            base_score += 20
        
        return min(Decimal('100.00'), Decimal(str(base_score)))


class CertificateNotification(BaseModel):
    """
    Track notifications sent for certificate-related events
    """
    class NotificationType(models.TextChoices):
        EXPIRY_WARNING = 'EXPIRY_WARNING', 'Certificate Expiring'
        EXPIRED = 'EXPIRED', 'Certificate Expired'
        RENEWAL_DUE = 'RENEWAL_DUE', 'Renewal Required'
        INSPECTION_SCHEDULED = 'INSPECTION_SCHEDULED', 'Inspection Scheduled'
        CERTIFICATE_ISSUED = 'CERTIFICATE_ISSUED', 'Certificate Issued'
        CERTIFICATE_SUSPENDED = 'CERTIFICATE_SUSPENDED', 'Certificate Suspended'
        CERTIFICATE_REVOKED = 'CERTIFICATE_REVOKED', 'Certificate Revoked'
        COMPLIANCE_ISSUE = 'COMPLIANCE_ISSUE', 'Compliance Issue'
        
    class NotificationChannel(models.TextChoices):
        EMAIL = 'EMAIL', 'Email'
        SMS = 'SMS', 'SMS'
        WHATSAPP = 'WHATSAPP', 'WhatsApp'
        SYSTEM = 'SYSTEM', 'System Notification'
        DASHBOARD = 'DASHBOARD', 'Dashboard Alert'

    # Notification details
    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    
    # Associated entities
    certificate = models.ForeignKey(
        FitnessCertificate,
        on_delete=models.CASCADE,
        related_name='notifications',
        null=True,
        blank=True
    )
    trainset = models.ForeignKey(
        'fleet_management.Trainset',
        on_delete=models.CASCADE,
        related_name='certificate_notifications',
        null=True,
        blank=True
    )
    inspection_schedule = models.ForeignKey(
        InspectionSchedule,
        on_delete=models.CASCADE,
        related_name='notifications',
        null=True,
        blank=True
    )
    
    # Recipients
    recipient_users = models.ManyToManyField(
        'accounts.User',
        related_name='certificate_notifications',
        blank=True
    )
    recipient_departments = models.ManyToManyField(
        'accounts.Department',
        related_name='certificate_notifications',
        blank=True
    )
    
    # Delivery tracking
    channel = models.CharField(
        max_length=20,
        choices=NotificationChannel.choices
    )
    sent_at = models.DateTimeField(auto_now_add=True)
    delivery_status = models.CharField(
        max_length=20,
        choices=[
            ('PENDING', 'Pending'),
            ('SENT', 'Sent'),
            ('DELIVERED', 'Delivered'),
            ('FAILED', 'Failed'),
            ('READ', 'Read'),
        ],
        default='PENDING'
    )
    
    # Priority and scheduling
    priority = models.CharField(
        max_length=10,
        choices=[
            ('LOW', 'Low'),
            ('MEDIUM', 'Medium'),
            ('HIGH', 'High'),
            ('URGENT', 'Urgent'),
        ],
        default='MEDIUM'
    )
    scheduled_for = models.DateTimeField(null=True, blank=True)
    
    # Response tracking
    requires_response = models.BooleanField(default=False)
    response_deadline = models.DateTimeField(null=True, blank=True)
    responses_received = models.PositiveIntegerField(default=0)
    
    # Additional data
    additional_data = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional notification data"
    )
    
    class Meta:
        db_table = 'fitness_certificate_notifications'
        verbose_name = 'Certificate Notification'
        verbose_name_plural = 'Certificate Notifications'
        ordering = ['-sent_at']
        indexes = [
            models.Index(fields=['notification_type', 'delivery_status']),
            models.Index(fields=['sent_at']),
            models.Index(fields=['priority']),
        ]

    def __str__(self):
        return f"{self.notification_type} - {self.title}"

    def mark_as_delivered(self):
        """Mark notification as delivered"""
        self.delivery_status = 'DELIVERED'
        self.save(update_fields=['delivery_status'])

    def mark_as_read(self, user):
        """Mark notification as read by user"""
        self.delivery_status = 'READ'
        # Create read receipt record if needed
        self.save(update_fields=['delivery_status'])


class CertificateTemplate(BaseModel):
    """
    Templates for generating certificates with consistent formatting
    """
    certificate_type = models.ForeignKey(
        CertificateType,
        on_delete=models.CASCADE,
        related_name='templates'
    )
    template_name = models.CharField(max_length=100)
    version = models.CharField(max_length=20, default='1.0')
    
    # Template content
    header_content = models.TextField(help_text="Certificate header content")
    body_template = models.TextField(help_text="Main certificate body with placeholders")
    footer_content = models.TextField(help_text="Certificate footer content")
    
    # Formatting settings
    page_size = models.CharField(max_length=20, default='A4')
    orientation = models.CharField(
        max_length=20,
        choices=[('PORTRAIT', 'Portrait'), ('LANDSCAPE', 'Landscape')],
        default='PORTRAIT'
    )
    font_family = models.CharField(max_length=50, default='Arial')
    font_size = models.PositiveIntegerField(default=12)
    
    # Logo and branding
    logo_url = models.URLField(blank=True)
    watermark_text = models.CharField(max_length=100, blank=True)
    color_scheme = models.JSONField(
        default=dict,
        blank=True,
        help_text="Color scheme for certificate"
    )
    
    # Digital features
    includes_qr_code = models.BooleanField(default=True)
    qr_code_position = models.CharField(max_length=50, default='bottom-right')
    digital_signature_required = models.BooleanField(default=True)
    
    # Usage tracking
    is_active = models.BooleanField(default=True)
    usage_count = models.PositiveIntegerField(default=0)
    
    class Meta:
        db_table = 'fitness_certificate_templates'
        verbose_name = 'Certificate Template'
        verbose_name_plural = 'Certificate Templates'
        unique_together = [['certificate_type', 'template_name', 'version']]

    def __str__(self):
        return f"{self.certificate_type.name} - {self.template_name} v{self.version}"