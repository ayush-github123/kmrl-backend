# """
# Fleet Management Admin Configuration for KMRL Train Induction System
# """

# from django.contrib import admin
# from django.utils.html import format_html
# from django.urls import reverse
# from django.db.models import Count, Avg
# from .models import (
#     TrainsetType, Trainset, Car, ComponentType, Component,
#     TrainsetMileageLog, TrainsetPerformanceMetrics
# )


# @admin.register(TrainsetType)
# class TrainsetTypeAdmin(admin.ModelAdmin):
#     """Admin configuration for TrainsetType model"""
    
#     list_display = [
#         'name', 'code', 'car_count', 'trainsets_count', 'is_active', 'created_at'
#     ]
#     list_filter = ['is_active', 'car_count', 'created_at']
#     search_fields = ['name', 'code', 'description']
#     readonly_fields = ['created_at', 'updated_at']
#     ordering = ['name']
    
#     fieldsets = (
#         ('Basic Information', {
#             'fields': ('name', 'code', 'description', 'car_count')
#         }),
#         ('Specifications', {
#             'fields': ('specifications',),
#             'classes': ('collapse',)
#         }),
#         ('Status', {
#             'fields': ('is_active',)
#         }),
#         ('Timestamps', {
#             'fields': ('created_at', 'updated_at'),
#             'classes': ('collapse',)
#         }),
#     )
    
#     def trainsets_count(self, obj):
#         """Display count of trainsets of this type"""
#         count = obj.trainsets.filter(is_active=True).count()
#         if count > 0:
#             url = reverse('admin:fleet_management_trainset_changelist')
#             return format_html(
#                 '<a href="{}?trainset_type__id__exact={}">{} trainsets</a>',
#                 url, obj.id, count
#             )
#         return "0 trainsets"
#     trainsets_count.short_description = 'Active Trainsets'


# class CarInline(admin.TabularInline):
#     """Inline admin for Car model"""
#     model = Car
#     extra = 0
#     fields = ['car_number', 'car_type', 'position', 'serial_number', 'is_active']
#     readonly_fields = ['created_at']
#     ordering = ['position']


# class ComponentInline(admin.TabularInline):
#     """Inline admin for Component model (summary)"""
#     model = Component
#     extra = 0
#     fields = ['component_type', 'component_id', 'health_status', 'health_score']
#     readonly_fields = ['component_id', 'health_status', 'health_score']
#     max_num = 5  # Show only first 5 components
#     ordering = ['-health_score']
    
#     def has_add_permission(self, request, obj=None):
#         return False


# @admin.register(Trainset)
# class TrainsetAdmin(admin.ModelAdmin):
#     """Admin configuration for Trainset model"""
    
#     list_display = [
#         'trainset_number', 'trainset_type', 'service_status', 'current_depot',
#         'total_mileage', 'service_availability', 'is_revenue_service_ready',
#         'has_active_branding', 'next_scheduled_maintenance'
#     ]
#     list_filter = [
#         'service_status', 'trainset_type', 'current_depot', 'is_revenue_service_ready',
#         'has_active_branding', 'is_active', 'manufacturing_year'
#     ]
#     search_fields = ['trainset_number', 'manufacturer']
#     readonly_fields = [
#         'created_at', 'updated_at', 'is_available_for_service',
#         'mileage_since_maintenance'
#     ]
#     ordering = ['trainset_number']
#     inlines = [CarInline, ComponentInline]
    
#     fieldsets = (
#         ('Basic Information', {
#             'fields': ('trainset_number', 'trainset_type', 'manufacturer')
#         }),
#         ('Manufacturing Details', {
#             'fields': ('manufacturing_year', 'manufacturing_date', 'commissioning_date'),
#             'classes': ('collapse',)
#         }),
#         ('Current Status', {
#             'fields': ('service_status', 'current_depot', 'current_bay', 'priority_level')
#         }),
#         ('Mileage & Usage', {
#             'fields': (
#                 'total_mileage', 'monthly_mileage', 'last_service_mileage',
#                 'mileage_since_maintenance'
#             )
#         }),
#         ('Performance Metrics', {
#             'fields': ('service_availability', 'punctuality_score'),
#             'classes': ('collapse',)
#         }),
#         ('Service Dates', {
#             'fields': (
#                 'last_service_date', 'last_maintenance_date', 'next_scheduled_maintenance'
#             ),
#             'classes': ('collapse',)
#         }),
#         ('Configuration', {
#             'fields': ('is_revenue_service_ready', 'has_active_branding', 'is_active')
#         }),
#         ('Computed Fields', {
#             'fields': ('is_available_for_service',),
#             'classes': ('collapse',)
#         }),
#         ('Timestamps', {
#             'fields': ('created_at', 'updated_at'),
#             'classes': ('collapse',)
#         }),
#     )
    
#     def get_queryset(self, request):
#         """Optimize queryset with related objects"""
#         return super().get_queryset(request).select_related(
#             'trainset_type', 'current_depot', 'current_bay'
#         ).annotate(
#             car_count=Count('cars'),
#             component_count=Count('components')
#         )
    
#     actions = ['mark_available_for_service', 'mark_under_maintenance', 'reset_monthly_mileage']
    
#     def mark_available_for_service(self, request, queryset):
#         """Mark selected trainsets as available for service"""
#         updated = queryset.update(
#             service_status=Trainset.ServiceStatus.STANDBY,
#             is_revenue_service_ready=True
#         )
#         self.message_user(request, f'{updated} trainsets marked as available for service.')
#     mark_available_for_service.short_description = 'Mark as available for service'
    
#     def mark_under_maintenance(self, request, queryset):
#         """Mark selected trainsets as under maintenance"""
#         updated = queryset.update(
#             service_status=Trainset.ServiceStatus.MAINTENANCE,
#             is_revenue_service_ready=False
#         )
#         self.message_user(request, f'{updated} trainsets marked as under maintenance.')
#     mark_under_maintenance.short_description = 'Mark as under maintenance'
    
#     def reset_monthly_mileage(self, request, queryset):
#         """Reset monthly mileage for selected trainsets"""
#         updated = queryset.update(monthly_mileage=0)
#         self.message_user(request, f'Monthly mileage reset for {updated} trainsets.')
#     reset_monthly_mileage.short_description = 'Reset monthly mileage'


# @admin.register(Car)
# class CarAdmin(admin.ModelAdmin):
#     """Admin configuration for Car model"""
    
#     list_display = [
#         'trainset', 'car_number', 'car_type', 'position',
#         'passenger_capacity', 'components_count', 'is_active'
#     ]
#     list_filter = ['car_type', 'trainset__trainset_type', 'is_active', 'manufacturing_date']
#     search_fields = ['car_number', 'serial_number', 'trainset__trainset_number']
#     readonly_fields = ['created_at', 'updated_at']
#     ordering = ['trainset', 'position']
    
#     fieldsets = (
#         ('Basic Information', {
#             'fields': ('trainset', 'car_number', 'car_type', 'position')
#         }),
#         ('Manufacturing Details', {
#             'fields': ('manufacturer', 'manufacturing_date', 'serial_number'),
#             'classes': ('collapse',)
#         }),
#         ('Specifications', {
#             'fields': ('tare_weight', 'gross_weight', 'passenger_capacity'),
#             'classes': ('collapse',)
#         }),
#         ('Status', {
#             'fields': ('is_active',)
#         }),
#         ('Timestamps', {
#             'fields': ('created_at', 'updated_at'),
#             'classes': ('collapse',)
#         }),
#     )
    
#     def components_count(self, obj):
#         """Display count of components in this car"""
#         count = obj.components.filter(is_active=True).count()
#         if count > 0:
#             url = reverse('admin:fleet_management_component_changelist')
#             return format_html(
#                 '<a href="{}?car__id__exact={}">{} components</a>',
#                 url, obj.id, count
#             )
#         return "0 components"
#     components_count.short_description = 'Active Components'


# @admin.register(ComponentType)
# class ComponentTypeAdmin(admin.ModelAdmin):
#     """Admin configuration for ComponentType model"""
    
#     list_display = [
#         'name', 'code', 'category', 'maintenance_interval_km',
#         'maintenance_interval_days', 'critical_component', 'components_count', 'is_active'
#     ]
#     list_filter = ['category', 'critical_component', 'is_active']
#     search_fields = ['name', 'code', 'category', 'description']
#     readonly_fields = ['created_at', 'updated_at']
#     ordering = ['category', 'name']
    
#     fieldsets = (
#         ('Basic Information', {
#             'fields': ('name', 'code', 'category', 'description')
#         }),
#         ('Maintenance Intervals', {
#             'fields': ('maintenance_interval_km', 'maintenance_interval_days')
#         }),
#         ('Configuration', {
#             'fields': ('critical_component', 'is_active')
#         }),
#         ('Timestamps', {
#             'fields': ('created_at', 'updated_at'),
#             'classes': ('collapse',)
#         }),
#     )
    
#     def components_count(self, obj):
#         """Display count of components of this type"""
#         count = obj.components.filter(is_active=True).count()
#         if count > 0:
#             url = reverse('admin:fleet_management_component_changelist')
#             return format_html(
#                 '<a href="{}?component_type__id__exact={}">{} components</a>',
#                 url, obj.id, count
#             )
#         return "0 components"
#     components_count.short_description = 'Active Components'


# @admin.register(Component)
# class ComponentAdmin(admin.ModelAdmin):
#     """Admin configuration for Component model"""
    
#     list_display = [
#         'component_id', 'trainset', 'car', 'component_type',
#         'health_status_colored', 'health_score', 'next_inspection_due', 'is_active'
#     ]
#     list_filter = [
#         'health_status', 'component_type', 'trainset__trainset_type',
#         'component_type__critical_component', 'is_active', 'installation_date'
#     ]
#     search_fields = [
#         'component_id', 'serial_number', 'part_number',
#         'trainset__trainset_number', 'component_type__name'
#     ]
#     readonly_fields = [
#         'created_at', 'updated_at', 'mileage_since_installation', 'is_due_for_maintenance'
#     ]
#     ordering = ['-health_score', 'next_inspection_due']
    
#     fieldsets = (
#         ('Basic Information', {
#             'fields': ('trainset', 'car', 'component_type', 'component_id')
#         }),
#         ('Identification', {
#             'fields': ('serial_number', 'part_number'),
#             'classes': ('collapse',)
#         }),
#         ('Installation Details', {
#             'fields': ('installation_date', 'installation_mileage', 'mileage_since_installation')
#         }),
#         ('Health Status', {
#             'fields': ('health_status', 'health_score', 'last_inspection_date', 'next_inspection_due')
#         }),
#         ('Usage Metrics', {
#             'fields': ('operating_hours', 'cycles_completed'),
#             'classes': ('collapse',)
#         }),
#         ('Status & Validity', {
#             'fields': ('is_active', 'valid_from', 'valid_until', 'is_due_for_maintenance'),
#             'classes': ('collapse',)
#         }),
#         ('Timestamps', {
#             'fields': ('created_at', 'updated_at'),
#             'classes': ('collapse',)
#         }),
#     )
    
#     def health_status_colored(self, obj):
#         """Display health status with color coding"""
#         color_map = {
#             'EXCELLENT': 'green',
#             'GOOD': 'lightgreen',
#             'FAIR': 'orange',
#             'POOR': 'red',
#             'CRITICAL': 'darkred',
#             'FAILED': 'black'
#         }
#         color = color_map.get(obj.health_status, 'gray')
#         return format_html(
#             '<span style="color: {}; font-weight: bold;">{}</span>',
#             color, obj.get_health_status_display()
#         )
#     health_status_colored.short_description = 'Health Status'
    
#     actions = ['mark_for_inspection', 'update_health_to_good']
    
#     def mark_for_inspection(self, request, queryset):
#         """Mark selected components for inspection"""
#         from django.utils import timezone
#         updated = queryset.update(next_inspection_due=timezone.now().date())
#         self.message_user(request, f'{updated} components marked for immediate inspection.')
#     mark_for_inspection.short_description = 'Mark for immediate inspection'
    
#     def update_health_to_good(self, request, queryset):
#         """Update health status to good for selected components"""
#         updated = queryset.update(
#             health_status=Component.HealthStatus.GOOD,
#             health_score=85.0
#         )
#         self.message_user(request, f'Health status updated for {updated} components.')
#     update_health_to_good.short_description = 'Update health to good'


# @admin.register(TrainsetMileageLog)
# class TrainsetMileageLogAdmin(admin.ModelAdmin):
#     """Admin configuration for TrainsetMileageLog model"""
    
#     list_display = [
#         'trainset', 'date', 'distance_covered', 'service_hours', 'starting_mileage', 'ending_mileage'
#     ]
#     list_filter = ['date', 'trainset__trainset_type']
#     search_fields = ['trainset__trainset_number']
#     readonly_fields = ['distance_covered', 'created_at', 'updated_at']
#     ordering = ['-date']
#     date_hierarchy = 'date'
    
#     fieldsets = (
#         ('Basic Information', {
#             'fields': ('trainset', 'date')
#         }),
#         ('Mileage Data', {
#             'fields': ('starting_mileage', 'ending_mileage', 'distance_covered')
#         }),
#         ('Operations Data', {
#             'fields': ('service_hours', 'route_assignments')
#         }),
#         ('Timestamps', {
#             'fields': ('created_at', 'updated_at'),
#             'classes': ('collapse',)
#         }),
#     )


# @admin.register(TrainsetPerformanceMetrics)
# class TrainsetPerformanceMetricsAdmin(admin.ModelAdmin):
#     """Admin configuration for TrainsetPerformanceMetrics model"""
    
#     list_display = [
#         'trainset', 'date', 'on_time_performance', 'service_availability',
#         'passenger_count', 'energy_per_km', 'unscheduled_maintenance_events'
#     ]
#     list_filter = ['date', 'trainset__trainset_type']
#     search_fields = ['trainset__trainset_number']
#     readonly_fields = ['created_at', 'updated_at']
#     ordering = ['-date']
#     date_hierarchy = 'date'
    
#     fieldsets = (
#         ('Basic Information', {
#             'fields': ('trainset', 'date')
#         }),
#         ('Performance Metrics', {
#             'fields': ('on_time_performance', 'service_availability', 'mean_distance_between_failures')
#         }),
#         ('Energy Efficiency', {
#             'fields': ('energy_consumption_kwh', 'energy_per_km'),
#             'classes': ('collapse',)
#         }),
#         ('Passenger Metrics', {
#             'fields': ('passenger_count', 'passenger_km'),
#             'classes': ('collapse',)
#         }),
#         ('Maintenance Impact', {
#             'fields': ('unscheduled_maintenance_events', 'maintenance_cost'),
#             'classes': ('collapse',)
#         }),
#         ('Timestamps', {
#             'fields': ('created_at', 'updated_at'),
#             'classes': ('collapse',)
#         }),
#     )
    
#     def get_queryset(self, request):
#         """Optimize queryset"""
#         return super().get_queryset(request).select_related('trainset')


# # Register additional admin customizations
# admin.site.site_header = 'KMRL Fleet Management System'
# admin.site.site_title = 'KMRL Admin'
# admin.site.index_title = 'Fleet Management Administration'