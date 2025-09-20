"""
Base models and common utilities for KMRL Train Induction System
"""

from django.db import models
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
import uuid


class BaseModel(models.Model):
    """
    Base model with common fields for all models
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_created'
    )
    updated_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_updated'
    )
    version = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        abstract = True
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if self.pk:
            self.version += 1
        super().save(*args, **kwargs)

    def soft_delete(self):
        """Soft delete by setting is_active to False"""
        self.is_active = False
        self.save(update_fields=['is_active', 'updated_at'])


class AuditMixin(models.Model):
    """
    Mixin for models that need detailed audit trail
    """
    audit_log = models.JSONField(default=list, blank=True)

    class Meta:
        abstract = True

    def add_audit_entry(self, action, user, details=None):
        """Add audit entry"""
        entry = {
            'action': action,
            'user': str(user) if user else 'system',
            'user_id': str(user.id) if user else None,
            'timestamp': timezone.now().isoformat(),
            'details': details or {}
        }
        
        if not isinstance(self.audit_log, list):
            self.audit_log = []
        
        self.audit_log.append(entry)
        
        # Keep only last 100 entries to prevent table bloat
        if len(self.audit_log) > 100:
            self.audit_log = self.audit_log[-100:]


class StatusMixin(models.Model):
    """
    Mixin for models with status tracking
    """
    class StatusChoices(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        ACTIVE = 'ACTIVE', 'Active'
        INACTIVE = 'INACTIVE', 'Inactive'
        CANCELLED = 'CANCELLED', 'Cancelled'
        COMPLETED = 'COMPLETED', 'Completed'
        FAILED = 'FAILED', 'Failed'

    status = models.CharField(
        max_length=20,
        choices=StatusChoices.choices,
        default=StatusChoices.DRAFT
    )
    status_changed_at = models.DateTimeField(auto_now_add=True)
    status_changed_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_status_changed'
    )
    status_reason = models.TextField(blank=True)

    class Meta:
        abstract = True

    def change_status(self, new_status, user=None, reason=''):
        """Change status with audit trail"""
        old_status = self.status
        self.status = new_status
        self.status_changed_at = timezone.now()
        self.status_changed_by = user
        self.status_reason = reason
        
        if hasattr(self, 'add_audit_entry'):
            self.add_audit_entry(
                action='STATUS_CHANGE',
                user=user,
                details={
                    'old_status': old_status,
                    'new_status': new_status,
                    'reason': reason
                }
            )


class ValidityMixin(models.Model):
    """
    Mixin for models with validity periods
    """
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if self.valid_from and self.valid_until:
            if self.valid_from >= self.valid_until:
                raise ValidationError('Valid from date must be before valid until date')

    @property
    def is_currently_valid(self):
        """Check if the record is currently valid"""
        now = timezone.now()
        return self.valid_from <= now <= self.valid_until

    @property
    def validity_status(self):
        """Get validity status"""
        now = timezone.now()
        if now < self.valid_from:
            return 'FUTURE'
        elif now > self.valid_until:
            return 'EXPIRED'
        else:
            return 'VALID'


class PriorityMixin(models.Model):
    """
    Mixin for models with priority levels
    """
    class PriorityChoices(models.IntegerChoices):
        LOW = 1, 'Low'
        NORMAL = 2, 'Normal'
        HIGH = 3, 'High'
        CRITICAL = 4, 'Critical'
        EMERGENCY = 5, 'Emergency'

    priority = models.IntegerField(
        choices=PriorityChoices.choices,
        default=PriorityChoices.NORMAL
    )

    class Meta:
        abstract = True

    @property
    def priority_label(self):
        return self.get_priority_display()


class Configuration(BaseModel):
    """
    System configuration key-value store
    """
    key = models.CharField(max_length=100, unique=True)
    value = models.JSONField()
    description = models.TextField(blank=True)
    category = models.CharField(max_length=50, default='general')
    is_sensitive = models.BooleanField(default=False)  # For passwords, API keys, etc.

    class Meta:
        db_table = 'configurations'
        verbose_name = 'Configuration'
        verbose_name_plural = 'Configurations'
        ordering = ['category', 'key']

    def __str__(self):
        return f"{self.category}.{self.key}"

    @classmethod
    def get_value(cls, key, default=None):
        """Get configuration value"""
        try:
            config = cls.objects.get(key=key, is_active=True)
            return config.value
        except cls.DoesNotExist:
            return default

    @classmethod
    def set_value(cls, key, value, description='', category='general', user=None):
        """Set configuration value"""
        config, created = cls.objects.get_or_create(
            key=key,
            defaults={
                'value': value,
                'description': description,
                'category': category,
                'created_by': user
            }
        )
        
        if not created:
            config.value = value
            config.description = description
            config.updated_by = user
            config.save()
        
        return config


class SystemHealth(BaseModel):
    """
    System health monitoring
    """
    component = models.CharField(max_length=50)
    status = models.CharField(max_length=20)
    message = models.TextField(blank=True)
    metrics = models.JSONField(default=dict)
    check_time = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'system_health'
        verbose_name = 'System Health'
        verbose_name_plural = 'System Health'
        ordering = ['-check_time']
        indexes = [
            models.Index(fields=['component', 'check_time']),
            models.Index(fields=['status', 'check_time']),
        ]

    def __str__(self):
        return f"{self.component} - {self.status} - {self.check_time}"