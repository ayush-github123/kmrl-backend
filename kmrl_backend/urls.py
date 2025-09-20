from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/fleet_management/', include('fleet_management.urls')),
    path('api/v1/depot-management/', include('depot_management.urls')),
    path('api/v1/fitness-certificate/', include('fitness_certificate.urls')),
    path('api/v1/accounts/', include('accounts.urls'))
]
