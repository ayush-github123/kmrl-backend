"""
URL Configuration for Fitness Certificate App
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

# Create router and register viewsets
router = DefaultRouter()
router.register(r'categories', views.CertificateCategoryViewSet)
router.register(r'types', views.CertificateTypeViewSet)
router.register(r'certificates', views.FitnessCertificateViewSet)
router.register(r'inspections', views.InspectionScheduleViewSet)
router.register(r'renewals', views.CertificateRenewalViewSet)
router.register(r'compliance', views.CertificateComplianceViewSet)
router.register(r'notifications', views.CertificateNotificationViewSet)
router.register(r'templates', views.CertificateTemplateViewSet)

app_name = 'fitness_certificate'

urlpatterns = [
    # Router URLs
    path('', include(router.urls)),
    
    # Custom API endpoints
    path('trainset-status/', 
         views.TrainsetCertificateStatusView.as_view(), 
         name='trainset-certificate-status'),
    
    path('expiry-alerts/', 
         views.CertificateExpiryAlertView.as_view(), 
         name='certificate-expiry-alerts'),
    
    path('analytics/', 
         views.CertificateAnalyticsView.as_view(), 
         name='certificate-analytics'),
    
    path('bulk-operations/', 
         views.CertificateBulkOperationsView.as_view(), 
         name='certificate-bulk-operations'),
    
    path('reports/', 
         views.CertificateReportView.as_view(), 
         name='certificate-reports'),
]