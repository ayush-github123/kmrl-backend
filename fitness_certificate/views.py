"""
Fitness Certificate Views for KMRL Train Induction System
"""

from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.authentication import TokenAuthentication
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q, Count, Avg, Sum
from django.utils import timezone
from datetime import date, timedelta
from decimal import Decimal

from .models import (
    CertificateCategory, CertificateType, FitnessCertificate, CertificateAction,
    InspectionSchedule, InspectionTeamMember, CertificateRenewal,
    CertificateCompliance, CertificateNotification, CertificateTemplate
)
from .serializers import (
    CertificateCategorySerializer, CertificateTypeSerializer, CertificateTypeSimpleSerializer,
    FitnessCertificateSerializer, FitnessCertificateSummarySerializer, CertificateActionSerializer,
    InspectionScheduleSerializer, InspectionScheduleSummarySerializer, InspectionTeamMemberSerializer,
    CertificateRenewalSerializer, CertificateComplianceSerializer, CertificateNotificationSerializer,
    CertificateTemplateSerializer, TrainsetCertificateStatusSerializer, CertificateExpiryAlertSerializer,
    InspectionCapacitySerializer, CertificateValidationSerializer, CertificateValidationResponseSerializer,
    CertificateCreateSerializer, InspectionScheduleCreateSerializer
)
from common.permissions import IsOwnerOrReadOnly, DepartmentPermission
from common.filters import DateRangeFilter
from common.pagination import StandardResultsSetPagination
from common.utils import generate_qr_code, send_notification


class CertificateCategoryViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing certificate categories
    """
    queryset = CertificateCategory.objects.all()
    serializer_class = CertificateCategorySerializer
    permission_classes = [IsAuthenticated, DepartmentPermission]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category_type', 'is_mandatory', 'issuing_department']
    search_fields = ['name', 'code', 'description']
    ordering_fields = ['name', 'priority_level', 'created_at']
    ordering = ['category_type', 'priority_level']
    
    @action(detail=True, methods=['get'])
    def certificate_types(self, request, pk=None):
        """Get all certificate types for this category"""
        category = self.get_object()
        certificate_types = category.certificate_types.filter(is_active=True)
        serializer = CertificateTypeSimpleSerializer(certificate_types, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def by_department(self, request):
        """Get categories grouped by department"""
        categories = self.get_queryset().select_related('issuing_department')
        department_groups = {}
        
        for category in categories:
            dept_name = category.issuing_department.name
            if dept_name not in department_groups:
                department_groups[dept_name] = []
            department_groups[dept_name].append(
                CertificateCategorySerializer(category).data
            )
        
        return Response(department_groups)


class CertificateTypeViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing certificate types
    """
    queryset = CertificateType.objects.select_related('category', 'category__issuing_department')
    serializer_class = CertificateTypeSerializer
    permission_classes = [IsAuthenticated, DepartmentPermission]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category', 'inspection_level', 'requires_static_testing', 'requires_dynamic_testing']
    search_fields = ['name', 'code', 'description']
    ordering_fields = ['name', 'validity_period_days']
    ordering = ['category']
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action in ['list', 'simple']:
            return CertificateTypeSimpleSerializer
        return CertificateTypeSerializer
    
    @action(detail=False, methods=['get'])
    def simple(self, request):
        """Get simplified list for dropdowns"""
        queryset = self.get_queryset().filter(is_active=True)
        serializer = CertificateTypeSimpleSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def active_certificates(self, request, pk=None):
        """Get active certificates of this type"""
        certificate_type = self.get_object()
        certificates = certificate_type.certificates.filter(
            status=FitnessCertificate.CertificateStatus.ISSUED
        ).select_related('trainset')
        
        serializer = FitnessCertificateSummarySerializer(certificates, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def statistics(self, request, pk=None):
        """Get statistics for this certificate type"""
        certificate_type = self.get_object()
        certificates = certificate_type.certificates.all()
        
        stats = {
            'total_certificates': certificates.count(),
            'active_certificates': certificates.filter(
                status=FitnessCertificate.CertificateStatus.ISSUED
            ).count(),
            'expired_certificates': certificates.filter(
                status=FitnessCertificate.CertificateStatus.EXPIRED
            ).count(),
            'average_compliance_score': certificates.filter(
                compliance_score__isnull=False
            ).aggregate(avg_score=Avg('compliance_score'))['avg_score'] or 0,
            'total_inspection_cost': certificates.aggregate(
                total_cost=Sum('inspection_cost')
            )['total_cost'] or 0,
            'average_validity_days': certificate_type.validity_period_days,
        }
        
        return Response(stats)


class FitnessCertificateViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing fitness certificates
    """
    queryset = FitnessCertificate.objects.select_related(
        'certificate_type', 'certificate_type__category', 'trainset', 
        'issued_by', 'inspector', 'approved_by'
    )
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'compliance_status', 'trainset', 'certificate_type', 'issued_by']
    search_fields = ['certificate_number', 'trainset__trainset_number']
    ordering_fields = ['issue_date', 'expiry_date', 'compliance_score']
    ordering = ['-issue_date']
    pagination_class = StandardResultsSetPagination
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'create':
            return CertificateCreateSerializer
        elif self.action in ['list', 'summary']:
            return FitnessCertificateSummarySerializer
        return FitnessCertificateSerializer
    
    def get_queryset(self):
        """Filter queryset based on user permissions"""
        queryset = super().get_queryset()
        
        # Add date range filtering
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        
        if date_from:
            queryset = queryset.filter(issue_date__gte=date_from)
        if date_to:
            queryset = queryset.filter(issue_date__lte=date_to)
        
        # Filter by expiry status
        expiry_filter = self.request.query_params.get('expiry_status')
        if expiry_filter == 'expiring_soon':
            soon_date = date.today() + timedelta(days=30)
            queryset = queryset.filter(
                expiry_date__lte=soon_date,
                expiry_date__gte=date.today()
            )
        elif expiry_filter == 'expired':
            queryset = queryset.filter(expiry_date__lt=date.today())
        elif expiry_filter == 'valid':
            queryset = queryset.filter(expiry_date__gte=date.today())
        
        return queryset
    
    def perform_create(self, serializer):
        """Set creator and auto-generate certificate number"""
        certificate = serializer.save(created_by=self.request.user)
        
        # Generate QR code for certificate
        qr_data = {
            'certificate_number': certificate.certificate_number,
            'trainset': certificate.trainset.trainset_number,
            'expiry_date': certificate.expiry_date.isoformat(),
            'issue_date': certificate.issue_date.isoformat() if certificate.issue_date else None
        }
        certificate.qr_code_data = generate_qr_code(qr_data)
        certificate.save()
    
    @action(detail=True, methods=['post'])
    def issue(self, request, pk=None):
        """Issue the certificate"""
        certificate = self.get_object()
        inspection_data = request.data.get('inspection_data', {})
        
        try:
            certificate.issue_certificate(request.user, inspection_data)
            
            # Send notification
            send_notification(
                notification_type='CERTIFICATE_ISSUED',
                title=f'Certificate {certificate.certificate_number} Issued',
                message=f'Fitness certificate for {certificate.trainset.trainset_number} has been issued',
                certificate=certificate,
                recipient_users=[certificate.trainset.assigned_supervisor] if certificate.trainset.assigned_supervisor else []
            )
            
            return Response({'status': 'Certificate issued successfully'})
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def suspend(self, request, pk=None):
        """Suspend the certificate"""
        certificate = self.get_object()
        reason = request.data.get('reason', '')
        
        if not reason:
            return Response(
                {'error': 'Reason is required for suspension'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            certificate.suspend_certificate(request.user, reason)
            return Response({'status': 'Certificate suspended successfully'})
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def revoke(self, request, pk=None):
        """Revoke the certificate"""
        certificate = self.get_object()
        reason = request.data.get('reason', '')
        
        if not reason:
            return Response(
                {'error': 'Reason is required for revocation'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            certificate.revoke_certificate(request.user, reason)
            return Response({'status': 'Certificate revoked successfully'})
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['get'])
    def history(self, request, pk=None):
        """Get certificate action history"""
        certificate = self.get_object()
        actions = certificate.actions.all().select_related('performed_by')
        serializer = CertificateActionSerializer(actions, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def expiring_soon(self, request):
        """Get certificates expiring soon"""
        days = int(request.query_params.get('days', 30))
        expiring_date = date.today() + timedelta(days=days)
        
        certificates = self.get_queryset().filter(
            expiry_date__lte=expiring_date,
            expiry_date__gte=date.today(),
            status=FitnessCertificate.CertificateStatus.ISSUED
        ).order_by('expiry_date')
        
        serializer = self.get_serializer(certificates, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def expired(self, request):
        """Get expired certificates"""
        certificates = self.get_queryset().filter(
            expiry_date__lt=date.today(),
            status=FitnessCertificate.CertificateStatus.ISSUED
        ).order_by('-expiry_date')
        
        serializer = self.get_serializer(certificates, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def validate_certificate(self, request):
        """Validate certificate by number and trainset"""
        validation_serializer = CertificateValidationSerializer(data=request.data)
        
        if not validation_serializer.is_valid():
            return Response(
                validation_serializer.errors, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        certificate = validation_serializer.validated_data['certificate']
        
        response_data = {
            'is_valid': certificate.is_valid,
            'certificate_status': certificate.status,
            'compliance_status': certificate.compliance_status,
            'expiry_date': certificate.expiry_date,
            'days_to_expiry': certificate.days_to_expiry,
            'validation_timestamp': timezone.now(),
            'validated_by': request.user.get_full_name(),
            'certificate_type': certificate.certificate_type.name,
            'category': certificate.certificate_type.category.name,
            'issue_date': certificate.issue_date,
            'conditions': certificate.conditions or '',
            'operational_limitations': certificate.operational_limitations,
            'warnings': []
        }
        
        # Add warnings
        if certificate.days_to_expiry and certificate.days_to_expiry <= 30:
            response_data['warnings'].append(f'Certificate expires in {certificate.days_to_expiry} days')
        
        if certificate.is_in_grace_period:
            response_data['warnings'].append('Certificate is in grace period')
        
        if certificate.defects_found:
            response_data['warnings'].append('Certificate has recorded defects')
        
        response_serializer = CertificateValidationResponseSerializer(data=response_data)
        response_serializer.is_valid(raise_exception=True)
        
        return Response(response_serializer.data)
    
    @action(detail=False, methods=['get'])
    def dashboard_summary(self, request):
        """Get dashboard summary for certificates"""
        today = date.today()
        certificates = self.get_queryset()
        
        summary = {
            'total_certificates': certificates.count(),
            'active_certificates': certificates.filter(
                status=FitnessCertificate.CertificateStatus.ISSUED
            ).count(),
            'expiring_this_week': certificates.filter(
                expiry_date__gte=today,
                expiry_date__lte=today + timedelta(days=7),
                status=FitnessCertificate.CertificateStatus.ISSUED
            ).count(),
            'expiring_this_month': certificates.filter(
                expiry_date__gte=today,
                expiry_date__lte=today + timedelta(days=30),
                status=FitnessCertificate.CertificateStatus.ISSUED
            ).count(),
            'expired_certificates': certificates.filter(
                expiry_date__lt=today,
                status=FitnessCertificate.CertificateStatus.ISSUED
            ).count(),
            'compliance_score_avg': certificates.filter(
                compliance_score__isnull=False
            ).aggregate(avg_score=Avg('compliance_score'))['avg_score'] or 0,
        }
        
        # Category breakdown
        category_stats = certificates.values(
            'certificate_type__category__name'
        ).annotate(
            count=Count('id')
        ).order_by('-count')
        
        summary['category_breakdown'] = list(category_stats)
        
        return Response(summary)


class InspectionScheduleViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing inspection schedules
    """
    queryset = InspectionSchedule.objects.select_related(
        'trainset', 'depot', 'inspection_bay', 'lead_inspector'
    ).prefetch_related('certificate_types', 'team_members')
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'inspection_type', 'trainset', 'lead_inspector', 'depot']
    search_fields = ['schedule_id', 'trainset__trainset_number']
    ordering_fields = ['scheduled_date', 'scheduled_time', 'created_at']
    ordering = ['scheduled_date', 'scheduled_time']
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'create':
            return InspectionScheduleCreateSerializer
        elif self.action in ['list', 'calendar']:
            return InspectionScheduleSummarySerializer
        return InspectionScheduleSerializer
    
    def perform_create(self, serializer):
        """Set creator when creating schedule"""
        serializer.save(created_by=self.request.user)
    
    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        """Start the inspection"""
        schedule = self.get_object()
        
        try:
            schedule.start_inspection(request.user)
            return Response({'status': 'Inspection started successfully'})
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Complete the inspection with results"""
        schedule = self.get_object()
        results = request.data.get('results', {})
        
        if not results:
            return Response(
                {'error': 'Inspection results are required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            schedule.complete_inspection(results, request.user)
            return Response({'status': 'Inspection completed successfully'})
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancel the inspection"""
        schedule = self.get_object()
        reason = request.data.get('reason', '')
        
        schedule.status = InspectionSchedule.ScheduleStatus.CANCELLED
        schedule.save()
        
        # Log the cancellation
        CertificateAction.objects.create(
            certificate=None,  # No specific certificate
            action_type=CertificateAction.ActionType.CANCEL,
            performed_by=request.user,
            reason=reason,
            created_by=request.user
        )
        
        return Response({'status': 'Inspection cancelled successfully'})
    
    @action(detail=False, methods=['get'])
    def calendar(self, request):
        """Get inspection schedules for calendar view"""
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        queryset = self.get_queryset()
        
        if start_date:
            queryset = queryset.filter(scheduled_date__gte=start_date)
        if end_date:
            queryset = queryset.filter(scheduled_date__lte=end_date)
        
        serializer = InspectionScheduleSummarySerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def capacity(self, request):
        """Get inspection capacity analysis"""
        target_date = request.query_params.get('date', date.today())
        
        # Get schedules for the date
        schedules = self.get_queryset().filter(
            scheduled_date=target_date,
            status__in=[
                InspectionSchedule.ScheduleStatus.SCHEDULED,
                InspectionSchedule.ScheduleStatus.CONFIRMED,
                InspectionSchedule.ScheduleStatus.IN_PROGRESS
            ]
        )
        
        # Calculate capacity metrics
        total_estimated_hours = sum(
            float(s.estimated_duration_hours) for s in schedules
        )
        
        capacity_data = {
            'date': target_date,
            'available_slots': 8,  # Example: 8 slots per day
            'scheduled_inspections': schedules.count(),
            'capacity_utilization': round(
                (schedules.count() / 8 * 100), 2
            ) if schedules.count() <= 8 else 100,
            'available_inspectors': 5,  # This should come from actual data
            'available_bays': 3,  # This should come from actual data
            'new_certificate_inspections': schedules.filter(
                inspection_type=InspectionSchedule.InspectionType.NEW_CERTIFICATE
            ).count(),
            'renewal_inspections': schedules.filter(
                inspection_type=InspectionSchedule.InspectionType.RENEWAL
            ).count(),
            'follow_up_inspections': schedules.filter(
                inspection_type=InspectionSchedule.InspectionType.FOLLOW_UP
            ).count(),
            'total_estimated_hours': total_estimated_hours,
            'overtime_hours_required': max(0, total_estimated_hours - 40),  # 40 = 8 hours * 5 inspectors
        }
        
        serializer = InspectionCapacitySerializer(data=capacity_data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data)


class CertificateRenewalViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing certificate renewals
    """
    queryset = CertificateRenewal.objects.select_related(
        'original_certificate', 'new_certificate', 'initiated_by', 
        'approved_by', 'inspection_schedule'
    )
    serializer_class = CertificateRenewalSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['renewal_status', 'initiated_by', 'requires_full_inspection']
    search_fields = ['original_certificate__certificate_number']
    ordering_fields = ['initiated_date', 'approval_date']
    ordering = ['-initiated_date']
    
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve the renewal"""
        renewal = self.get_object()
        new_expiry_date = request.data.get('new_expiry_date')
        
        if not new_expiry_date:
            return Response(
                {'error': 'New expiry date is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            new_cert = renewal.approve_renewal(request.user, new_expiry_date)
            return Response({
                'status': 'Renewal approved successfully',
                'new_certificate_number': new_cert.certificate_number
            })
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        """Reject the renewal"""
        renewal = self.get_object()
        reason = request.data.get('reason', '')
        
        if not reason:
            return Response(
                {'error': 'Rejection reason is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        renewal.renewal_status = CertificateRenewal.RenewalStatus.REJECTED
        renewal.rejection_reason = reason
        renewal.save()
        
        return Response({'status': 'Renewal rejected successfully'})
    
    @action(detail=False, methods=['get'])
    def pending(self, request):
        """Get pending renewals requiring action"""
        pending_renewals = self.get_queryset().filter(
            renewal_status__in=[
                CertificateRenewal.RenewalStatus.INITIATED,
                CertificateRenewal.RenewalStatus.SCHEDULED,
                CertificateRenewal.RenewalStatus.IN_PROGRESS
            ]
        ).order_by('initiated_date')
        
        serializer = self.get_serializer(pending_renewals, many=True)
        return Response(serializer.data)


class CertificateComplianceViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for certificate compliance tracking (read-only)
    """
    queryset = CertificateCompliance.objects.select_related('trainset')
    serializer_class = CertificateComplianceSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['overall_compliance', 'eligible_for_revenue_service']
    ordering_fields = ['compliance_risk_score', 'last_assessment_date']
    ordering = ['-compliance_risk_score']
    
    @action(detail=True, methods=['post'])
    def update_status(self, request, pk=None):
        """Manually trigger compliance status update"""
        compliance = self.get_object()
        
        try:
            compliance.update_compliance_status()
            return Response({'status': 'Compliance status updated successfully'})
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['get'])
    def summary(self, request):
        """Get compliance summary across all trainsets"""
        compliances = self.get_queryset()
        
        summary = {
            'total_trainsets': compliances.count(),
            'fully_compliant': compliances.filter(
                overall_compliance=CertificateCompliance.ComplianceLevel.FULL_COMPLIANCE
            ).count(),
            'conditionally_compliant': compliances.filter(
                overall_compliance=CertificateCompliance.ComplianceLevel.CONDITIONAL_COMPLIANCE
            ).count(),
            'non_compliant': compliances.filter(
                overall_compliance=CertificateCompliance.ComplianceLevel.NON_COMPLIANCE
            ).count(),
            'eligible_for_service': compliances.filter(
                eligible_for_revenue_service=True
            ).count(),
            'average_risk_score': compliances.aggregate(
                avg_risk=Avg('compliance_risk_score')
            )['avg_risk'] or 0,
        }
        
        return Response(summary)
    
    @action(detail=False, methods=['get'])
    def high_risk(self, request):
        """Get high-risk compliance cases"""
        high_risk = self.get_queryset().filter(
            compliance_risk_score__gte=75
        ).order_by('-compliance_risk_score')
        
        serializer = self.get_serializer(high_risk, many=True)
        return Response(serializer.data)


class CertificateNotificationViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing certificate notifications
    """
    queryset = CertificateNotification.objects.select_related(
        'certificate', 'trainset', 'inspection_schedule'
    ).prefetch_related('recipient_users', 'recipient_departments')
    serializer_class = CertificateNotificationSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['notification_type', 'delivery_status', 'priority', 'channel']
    ordering_fields = ['sent_at', 'priority']
    ordering = ['-sent_at']
    
    @action(detail=True, methods=['post'])
    def mark_delivered(self, request, pk=None):
        """Mark notification as delivered"""
        notification = self.get_object()
        notification.mark_as_delivered()
        return Response({'status': 'Notification marked as delivered'})
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """Mark notification as read"""
        notification = self.get_object()
        notification.mark_as_read(request.user)
        return Response({'status': 'Notification marked as read'})
    
    @action(detail=False, methods=['get'])
    def unread(self, request):
        """Get unread notifications for current user"""
        unread = self.get_queryset().filter(
            recipient_users=request.user,
            delivery_status__in=['SENT', 'DELIVERED']
        )
        
        serializer = self.get_serializer(unread, many=True)
        return Response(serializer.data)


class CertificateTemplateViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing certificate templates
    """
    queryset = CertificateTemplate.objects.select_related(
        'certificate_type', 'certificate_type__category'
    )
    serializer_class = CertificateTemplateSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['certificate_type', 'is_active']
    search_fields = ['template_name', 'certificate_type__name']
    ordering_fields = ['template_name', 'version', 'usage_count']
    ordering = ['certificate_type', 'template_name']
    
    @action(detail=True, methods=['post'])
    def generate_certificate(self, request, pk=None):
        """Generate certificate from template"""
        template = self.get_object()
        certificate_id = request.data.get('certificate_id')
        
        if not certificate_id:
            return Response(
                {'error': 'Certificate ID is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            certificate = FitnessCertificate.objects.get(id=certificate_id)
            
            # Generate certificate document (this would involve PDF generation)
            # This is a placeholder for actual PDF generation logic
            certificate_data = {
                'certificate_number': certificate.certificate_number,
                'trainset_number': certificate.trainset.trainset_number,
                'certificate_type': certificate.certificate_type.name,
                'issue_date': certificate.issue_date,
                'expiry_date': certificate.expiry_date,
                'issued_by': certificate.issued_by.get_full_name() if certificate.issued_by else '',
                'qr_code_data': certificate.qr_code_data
            }
            
            # Update template usage count
            template.usage_count += 1
            template.save()
            
            return Response({
                'status': 'Certificate generated successfully',
                'certificate_data': certificate_data
            })
        except FitnessCertificate.DoesNotExist:
            return Response(
                {'error': 'Certificate not found'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )


# Additional API Views for specialized functionality

from rest_framework.views import APIView
from django.db.models import F, Case, When, IntegerField


class TrainsetCertificateStatusView(APIView):
    """
    Get comprehensive certificate status for trainsets
    """
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]

    def get(self, request):
        """Get certificate status for all trainsets or specific trainset"""
        trainset_id = request.query_params.get('trainset_id')
        
        # Base query for trainsets
        from fleet_management.models import Trainset
        trainsets = Trainset.objects.select_related('current_depot').prefetch_related(
            'fitness_certificates__certificate_type__category',
            'certificate_compliance'
        )
        
        if trainset_id:
            trainsets = trainsets.filter(id=trainset_id)
        
        results = []
        
        for trainset in trainsets:
            # Get compliance record
            try:
                compliance = trainset.certificate_compliance
            except CertificateCompliance.DoesNotExist:
                compliance = None
            
            # Get certificates by category
            certificates = trainset.fitness_certificates.filter(
                status=FitnessCertificate.CertificateStatus.ISSUED
            )
            
            def get_category_status(category_type):
                category_certs = certificates.filter(
                    certificate_type__category__category_type=category_type
                )
                
                valid_count = sum(1 for cert in category_certs if cert.is_valid)
                expired_count = sum(1 for cert in category_certs if not cert.is_valid)
                expiring_soon = sum(1 for cert in category_certs 
                                  if cert.days_to_expiry and cert.days_to_expiry <= 30)
                
                return {
                    'total': category_certs.count(),
                    'valid': valid_count,
                    'expired': expired_count,
                    'expiring_soon': expiring_soon,
                    'compliant': valid_count > 0 and expired_count == 0
                }
            
            # Calculate next key dates
            valid_certificates = [cert for cert in certificates if cert.is_valid]
            next_expiry = min([cert.expiry_date for cert in valid_certificates]) if valid_certificates else None
            next_renewal = min([cert.expiry_date - timedelta(days=cert.certificate_type.renewal_period_days) 
                               for cert in valid_certificates]) if valid_certificates else None
            
            trainset_data = {
                'trainset_id': trainset.id,
                'trainset_number': trainset.trainset_number,
                'overall_compliance': compliance.overall_compliance if compliance else 'UNKNOWN',
                'eligible_for_service': compliance.eligible_for_revenue_service if compliance else False,
                'rolling_stock_status': get_category_status('ROLLING_STOCK'),
                'signalling_status': get_category_status('SIGNALLING'),
                'telecom_status': get_category_status('TELECOM'),
                'total_certificates': certificates.count(),
                'valid_certificates': len(valid_certificates),
                'expiring_certificates': sum(1 for cert in valid_certificates 
                                           if cert.days_to_expiry and cert.days_to_expiry <= 30),
                'expired_certificates': certificates.count() - len(valid_certificates),
                'next_expiry_date': next_expiry,
                'next_renewal_due': next_renewal,
                'compliance_score': compliance.compliance_risk_score if compliance else Decimal('0.00'),
                'risk_level': self._get_risk_level(compliance.compliance_risk_score if compliance else Decimal('100.00'))
            }
            
            results.append(trainset_data)
        
        if trainset_id and results:
            # Return single trainset data
            serializer = TrainsetCertificateStatusSerializer(data=results[0])
            serializer.is_valid(raise_exception=True)
            return Response(serializer.data)
        else:
            # Return list of trainsets
            serializers = [TrainsetCertificateStatusSerializer(data=result) 
                          for result in results]
            for serializer in serializers:
                serializer.is_valid(raise_exception=True)
            return Response([s.data for s in serializers])
    
    def _get_risk_level(self, score):
        """Determine risk level from compliance score"""
        score = float(score)
        if score >= 75:
            return 'HIGH'
        elif score >= 50:
            return 'MEDIUM'
        elif score >= 25:
            return 'LOW'
        return 'MINIMAL'


class CertificateExpiryAlertView(APIView):
    """
    Get certificate expiry alerts
    """
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    
    def get(self, request):
        """Get certificates expiring alerts"""
        alert_type = request.query_params.get('type', 'EXPIRING_SOON')
        days = int(request.query_params.get('days', 30))
        
        today = date.today()
        certificates = FitnessCertificate.objects.select_related(
            'trainset', 'certificate_type', 'certificate_type__category'
        ).filter(
            status=FitnessCertificate.CertificateStatus.ISSUED
        )
        
        if alert_type == 'EXPIRING_SOON':
            target_date = today + timedelta(days=days)
            filtered_certs = certificates.filter(
                expiry_date__gte=today,
                expiry_date__lte=target_date
            )
        elif alert_type == 'EXPIRED':
            filtered_certs = certificates.filter(expiry_date__lt=today)
        elif alert_type == 'RENEWAL_DUE':
            # Certificates where renewal period has started
            filtered_certs = certificates.filter(
                expiry_date__lte=today + timedelta(days=60)  # Assuming 60 days renewal period
            )
        else:
            filtered_certs = certificates.none()
        
        # Group by time periods
        expiring_today = filtered_certs.filter(expiry_date=today).count()
        expiring_this_week = filtered_certs.filter(
            expiry_date__gte=today,
            expiry_date__lte=today + timedelta(days=7)
        ).count()
        expiring_this_month = filtered_certs.filter(
            expiry_date__gte=today,
            expiry_date__lte=today + timedelta(days=30)
        ).count()
        
        # Priority breakdown
        high_priority = filtered_certs.filter(
            certificate_type__priority_level=1
        ).count()
        medium_priority = filtered_certs.filter(
            certificate_type__priority_level__in=[2, 3]
        ).count()
        low_priority = filtered_certs.filter(
            certificate_type__priority_level__in=[4, 5]
        ).count()
        
        # Get unique trainsets affected
        trainset_count = filtered_certs.values('trainset').distinct().count()
        
        alert_data = {
            'alert_type': alert_type,
            'certificates': FitnessCertificateSummarySerializer(
                filtered_certs.order_by('expiry_date'), many=True
            ).data,
            'trainset_count': trainset_count,
            'total_certificates': filtered_certs.count(),
            'expiring_today': expiring_today,
            'expiring_this_week': expiring_this_week,
            'expiring_this_month': expiring_this_month,
            'high_priority_count': high_priority,
            'medium_priority_count': medium_priority,
            'low_priority_count': low_priority
        }
        
        serializer = CertificateExpiryAlertSerializer(data=alert_data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data)


class CertificateAnalyticsView(APIView):
    """
    Advanced analytics for certificate management
    """
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    
    def get(self, request):
        """Get certificate analytics"""
        # Date range filtering
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        certificates = FitnessCertificate.objects.select_related(
            'certificate_type__category', 'trainset'
        )
        
        if start_date:
            certificates = certificates.filter(issue_date__gte=start_date)
        if end_date:
            certificates = certificates.filter(issue_date__lte=end_date)
        
        # Basic metrics
        total_certificates = certificates.count()
        active_certificates = certificates.filter(
            status=FitnessCertificate.CertificateStatus.ISSUED
        ).count()
        
        # Certificate lifecycle metrics
        avg_processing_time = certificates.filter(
            issue_date__isnull=False,
            created_at__isnull=False
        ).annotate(
            processing_days=F('issue_date') - F('created_at')
        ).aggregate(
            avg_days=Avg('processing_days')
        )['avg_days']
        
        # Cost analysis
        cost_analysis = certificates.aggregate(
            total_inspection_cost=Sum('inspection_cost'),
            total_certification_fee=Sum('certification_fee'),
            avg_inspection_cost=Avg('inspection_cost'),
            avg_certification_fee=Avg('certification_fee')
        )
        
        # Compliance trends
        compliance_trends = certificates.values(
            'compliance_status'
        ).annotate(
            count=Count('id')
        ).order_by('compliance_status')
        
        # Department performance
        department_performance = certificates.values(
            'certificate_type__category__issuing_department__name'
        ).annotate(
            certificates_issued=Count('id'),
            avg_compliance_score=Avg('compliance_score'),
            avg_processing_time=Avg(
                Case(
                    When(issue_date__isnull=False, 
                         then=F('issue_date') - F('created_at')),
                    output_field=IntegerField()
                )
            )
        ).order_by('-certificates_issued')
        
        # Monthly trends
        monthly_trends = certificates.filter(
            issue_date__isnull=False
        ).extra(
            select={'month': 'EXTRACT(month FROM issue_date)',
                   'year': 'EXTRACT(year FROM issue_date)'}
        ).values('year', 'month').annotate(
            certificates_issued=Count('id'),
            avg_compliance_score=Avg('compliance_score')
        ).order_by('year', 'month')
        
        # Risk analysis
        risk_analysis = {
            'high_risk_certificates': certificates.filter(
                compliance_score__lt=70
            ).count(),
            'certificates_with_defects': certificates.filter(
                defects_found__isnull=False
            ).exclude(defects_found=[]).count(),
            'suspended_certificates': certificates.filter(
                status=FitnessCertificate.CertificateStatus.SUSPENDED
            ).count(),
            'revoked_certificates': certificates.filter(
                status=FitnessCertificate.CertificateStatus.REVOKED
            ).count()
        }
        
        analytics_data = {
            'summary': {
                'total_certificates': total_certificates,
                'active_certificates': active_certificates,
                'avg_processing_days': avg_processing_time.days if avg_processing_time else 0,
                'total_cost': (cost_analysis['total_inspection_cost'] or 0) + 
                             (cost_analysis['total_certification_fee'] or 0)
            },
            'cost_analysis': cost_analysis,
            'compliance_trends': list(compliance_trends),
            'department_performance': list(department_performance),
            'monthly_trends': list(monthly_trends),
            'risk_analysis': risk_analysis
        }
        
        return Response(analytics_data)


class CertificateBulkOperationsView(APIView):
    """
    Bulk operations for certificates
    """
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    
    def post(self, request):
        """Perform bulk operations on certificates"""
        operation = request.data.get('operation')
        certificate_ids = request.data.get('certificate_ids', [])
        
        if not operation or not certificate_ids:
            return Response(
                {'error': 'Operation and certificate IDs are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        certificates = FitnessCertificate.objects.filter(id__in=certificate_ids)
        
        if not certificates.exists():
            return Response(
                {'error': 'No valid certificates found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        results = {
            'operation': operation,
            'processed_count': 0,
            'successful_count': 0,
            'failed_count': 0,
            'errors': []
        }
        
        try:
            if operation == 'bulk_suspend':
                reason = request.data.get('reason', 'Bulk suspension')
                for cert in certificates:
                    try:
                        cert.suspend_certificate(request.user, reason)
                        results['successful_count'] += 1
                    except Exception as e:
                        results['failed_count'] += 1
                        results['errors'].append(f"Certificate {cert.certificate_number}: {str(e)}")
                    results['processed_count'] += 1
            
            elif operation == 'bulk_renew':
                for cert in certificates:
                    try:
                        # Create renewal request
                        CertificateRenewal.objects.get_or_create(
                            original_certificate=cert,
                            defaults={
                                'initiated_by': request.user,
                                'created_by': request.user
                            }
                        )
                        results['successful_count'] += 1
                    except Exception as e:
                        results['failed_count'] += 1
                        results['errors'].append(f"Certificate {cert.certificate_number}: {str(e)}")
                    results['processed_count'] += 1
            
            elif operation == 'bulk_export':
                # Export certificates to CSV/Excel format
                # This would implement actual export logic
                results['successful_count'] = certificates.count()
                results['processed_count'] = certificates.count()
                results['export_url'] = '/api/certificates/export/bulk_export.csv'  # Placeholder
            
            else:
                return Response(
                    {'error': f'Unknown operation: {operation}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            return Response(results)
            
        except Exception as e:
            return Response(
                {'error': f'Bulk operation failed: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class CertificateReportView(APIView):
    """
    Generate various certificate reports
    """
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]

    def get(self, request):
        """Generate certificate reports"""
        report_type = request.query_params.get('type', 'summary')
        format_type = request.query_params.get('format', 'json')  # json, csv, pdf
        
        # Date filtering
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        certificates = FitnessCertificate.objects.select_related(
            'certificate_type__category', 'trainset', 'issued_by'
        )
        
        if start_date:
            certificates = certificates.filter(issue_date__gte=start_date)
        if end_date:
            certificates = certificates.filter(issue_date__lte=end_date)
        
        if report_type == 'summary':
            report_data = self._generate_summary_report(certificates)
        elif report_type == 'expiry':
            report_data = self._generate_expiry_report(certificates)
        elif report_type == 'compliance':
            report_data = self._generate_compliance_report(certificates)
        elif report_type == 'cost':
            report_data = self._generate_cost_report(certificates)
        else:
            return Response(
                {'error': f'Unknown report type: {report_type}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if format_type == 'json':
            return Response(report_data)
        elif format_type == 'csv':
            # Implement CSV export
            return Response({'message': 'CSV export not implemented yet'})
        elif format_type == 'pdf':
            # Implement PDF export
            return Response({'message': 'PDF export not implemented yet'})
        else:
            return Response(
                {'error': f'Unknown format: {format_type}'},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def _generate_summary_report(self, certificates):
        """Generate summary report"""
        return {
            'report_type': 'summary',
            'generated_at': timezone.now(),
            'total_certificates': certificates.count(),
            'by_status': list(certificates.values('status').annotate(count=Count('id'))),
            'by_category': list(certificates.values(
                'certificate_type__category__name'
            ).annotate(count=Count('id'))),
            'by_trainset': list(certificates.values(
                'trainset__trainset_number'
            ).annotate(count=Count('id')).order_by('-count')[:10])
        }
    
    def _generate_expiry_report(self, certificates):
        """Generate expiry report"""
        today = date.today()
        return {
            'report_type': 'expiry',
            'generated_at': timezone.now(),
            'expired': certificates.filter(expiry_date__lt=today).count(),
            'expiring_30_days': certificates.filter(
                expiry_date__gte=today,
                expiry_date__lte=today + timedelta(days=30)
            ).count(),
            'expiring_90_days': certificates.filter(
                expiry_date__gte=today,
                expiry_date__lte=today + timedelta(days=90)
            ).count(),
            'expiry_details': list(certificates.filter(
                expiry_date__gte=today,
                expiry_date__lte=today + timedelta(days=30)
            ).values(
                'certificate_number', 'trainset__trainset_number',
                'certificate_type__name', 'expiry_date'
            ).order_by('expiry_date'))
        }
    
    def _generate_compliance_report(self, certificates):
        """Generate compliance report"""
        return {
            'report_type': 'compliance',
            'generated_at': timezone.now(),
            'by_compliance_status': list(certificates.values(
                'compliance_status'
            ).annotate(count=Count('id'))),
            'average_compliance_score': certificates.aggregate(
                avg_score=Avg('compliance_score')
            )['avg_score'] or 0,
            'certificates_with_defects': certificates.filter(
                defects_found__isnull=False
            ).exclude(defects_found=[]).count(),
            'high_risk_certificates': certificates.filter(
                compliance_score__lt=70
            ).count()
        }
    
    def _generate_cost_report(self, certificates):
        """Generate cost report"""
        cost_data = certificates.aggregate(
            total_inspection_cost=Sum('inspection_cost'),
            total_certification_fee=Sum('certification_fee'),
            avg_inspection_cost=Avg('inspection_cost'),
            avg_certification_fee=Avg('certification_fee')
        )
        
        return {
            'report_type': 'cost',
            'generated_at': timezone.now(),
            'cost_summary': cost_data,
            'cost_by_category': list(certificates.values(
                'certificate_type__category__name'
            ).annotate(
                total_cost=Sum(F('inspection_cost') + F('certification_fee')),
                avg_cost=Avg(F('inspection_cost') + F('certification_fee')),
                count=Count('id')
            ).order_by('-total_cost')),
            'monthly_cost_trend': list(certificates.filter(
                issue_date__isnull=False
            ).extra(
                select={'month': 'EXTRACT(month FROM issue_date)',
                       'year': 'EXTRACT(year FROM issue_date)'}
            ).values('year', 'month').annotate(
                total_cost=Sum(F('inspection_cost') + F('certification_fee')),
                certificate_count=Count('id')
            ).order_by('year', 'month'))
        }