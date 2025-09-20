from django.contrib import admin
from fitness_certificate.models import CertificateAction, CertificateCategory, CertificateCompliance, CertificateNotification, CertificateRenewal, CertificateTemplate, CertificateType, FitnessCertificate

admin.site.register(CertificateType)
admin.site.register(CertificateCategory)
admin.site.register(FitnessCertificate)
admin.site.register(CertificateAction)
admin.site.register(CertificateCompliance)
admin.site.register(CertificateTemplate)