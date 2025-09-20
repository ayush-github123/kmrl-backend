"""
Common filters for KMRL Train Induction System
"""

import django_filters
from django import forms
from django.db.models import Q
from django.utils import timezone
from datetime import datetime, timedelta
from rest_framework import filters


class DateRangeFilter(django_filters.FilterSet):
    """
    Base filter for date range filtering
    """
    date_from = django_filters.DateFilter(
        field_name='created_at',
        lookup_expr='gte',
        widget=forms.DateInput(attrs={'type': 'date'}),
        label='From Date'
    )
    
    date_to = django_filters.DateFilter(
        field_name='created_at',
        lookup_expr='lte',
        widget=forms.DateInput(attrs={'type': 'date'}),
        label='To Date'
    )
    
    # Predefined date ranges
    date_range = django_filters.ChoiceFilter(
        method='filter_by_date_range',
        choices=[
            ('today', 'Today'),
            ('yesterday', 'Yesterday'),
            ('this_week', 'This Week'),
            ('last_week', 'Last Week'),
            ('this_month', 'This Month'),
            ('last_month', 'Last Month'),
            ('last_7_days', 'Last 7 Days'),
            ('last_30_days', 'Last 30 Days'),
            ('last_90_days', 'Last 90 Days'),
        ],
        label='Date Range'
    )
    
    class Meta:
        abstract = True
    
    def filter_by_date_range(self, queryset, name, value):
        """Filter by predefined date ranges"""
        today = timezone.now().date()
        
        if value == 'today':
            return queryset.filter(created_at__date=today)
        elif value == 'yesterday':
            yesterday = today - timedelta(days=1)
            return queryset.filter(created_at__date=yesterday)
        elif value == 'this_week':
            week_start = today - timedelta(days=today.weekday())
            return queryset.filter(created_at__date__gte=week_start)
        elif value == 'last_week':
            week_start = today - timedelta(days=today.weekday() + 7)
            week_end = week_start + timedelta(days=6)
            return queryset.filter(
                created_at__date__gte=week_start,
                created_at__date__lte=week_end
            )
        elif value == 'this_month':
            return queryset.filter(
                created_at__year=today.year,
                created_at__month=today.month
            )
        elif value == 'last_month':
            if today.month == 1:
                last_month = 12
                year = today.year - 1
            else:
                last_month = today.month - 1
                year = today.year
            return queryset.filter(
                created_at__year=year,
                created_at__month=last_month
            )
        elif value == 'last_7_days':
            start_date = today - timedelta(days=7)
            return queryset.filter(created_at__date__gte=start_date)
        elif value == 'last_30_days':
            start_date = today - timedelta(days=30)
            return queryset.filter(created_at__date__gte=start_date)
        elif value == 'last_90_days':
            start_date = today - timedelta(days=90)
            return queryset.filter(created_at__date__gte=start_date)
        
        return queryset


# class NumericRangeFilter(django_filters.FilterSet):
#     """
#     Base filter for numeric range filtering
#     """
#     min_value = django_filters.NumberFilter(
#         method='filter_min_value',
#         label='Minimum Value'
#     )
    
#     max_value = django_filters.NumberFilter(
#         method='filter_max_value',
#         label='Maximum Value'
#     )
    
#     class Meta:
#         abstract = True
    
#     def filter_min_value(self, queryset, name, value):
#         """Override in subclasses to specify field"""
#         raise NotImplementedError("Subclasses must implement filter_min_value")
    
#     def filter_max_value(self, queryset, name, value):
#         """Override in subclasses to specify field"""
#         raise NotImplementedError("Subclasses must implement filter_max_value")


# class ActiveStatusFilter(django_filters.FilterSet):
#     """
#     Filter for active/inactive records
#     """
#     status = django_filters.ChoiceFilter(
#         method='filter_by_status',
#         choices=[
#             ('active', 'Active Only'),
#             ('inactive', 'Inactive Only'),
#             ('all', 'All Records'),
#         ],
#         label='Status Filter'
#     )
    
#     class Meta:
#         abstract = True
    
#     def filter_by_status(self, queryset, name, value):
#         """Filter by active status"""
#         if value == 'active':
#             return queryset.filter(is_active=True)
#         elif value == 'inactive':
#             return queryset.filter(is_active=False)
#         # 'all' returns unfiltered queryset
#         return queryset


# class SearchFilter(filters.SearchFilter):
#     """
#     Enhanced search filter with configurable fields
#     """
#     search_param = 'search'
#     search_title = 'Search'
#     search_description = 'A search term.'
    
#     def get_search_fields(self, view, request):
#         """
#         Get search fields from view or use default
#         """
#         search_fields = getattr(view, 'search_fields', [])
#         if not search_fields:
#             # Default search fields for common models
#             if hasattr(view, 'queryset') and view.queryset is not None:
#                 model = view.queryset.model
#                 # Add common searchable fields based on model
#                 default_fields = []
#                 for field in model._meta.fields:
#                     if field.name in ['name', 'title', 'number', 'code', 'description']:
#                         default_fields.append(field.name)
#                 return default_fields
#         return search_fields


# class OrderingFilter(filters.OrderingFilter):
#     """
#     Enhanced ordering filter with predefined options
#     """
#     ordering_param = 'ordering'
    
#     def get_valid_fields(self, queryset, view, context={}):
#         """
#         Get valid ordering fields
#         """
#         valid_fields = getattr(view, 'ordering_fields', [])
#         if not valid_fields:
#             # Get all model fields that are suitable for ordering
#             model = queryset.model
#             valid_fields = []
#             for field in model._meta.fields:
#                 if field.name in ['created_at', 'updated_at', 'name', 'number', 'date', 'priority']:
#                     valid_fields.append(field.name)
        
#         # Convert to format expected by parent class
#         return [(field, field) for field in valid_fields]


# class MultiSelectFilter(django_filters.MultipleChoiceFilter):
#     """
#     Filter for multiple selection with custom widget
#     """
    
#     def __init__(self, *args, **kwargs):
#         kwargs.setdefault('widget', forms.CheckboxSelectMultiple)
#         super().__init__(*args, **kwargs)


# class BooleanFilter(django_filters.BooleanFilter):
#     """
#     Enhanced boolean filter with custom widget
#     """
    
#     def __init__(self, *args, **kwargs):
#         kwargs.setdefault('widget', forms.CheckboxInput)
#         super().__init__(*args, **kwargs)


# class DateTimeRangeFilter(django_filters.FilterSet):
#     """
#     DateTime range filter with time support
#     """
#     datetime_from = django_filters.DateTimeFilter(
#         field_name='created_at',
#         lookup_expr='gte',
#         widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
#         label='From DateTime'
#     )
    
#     datetime_to = django_filters.DateTimeFilter(
#         field_name='created_at',
#         lookup_expr='lte',
#         widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
#         label='To DateTime'
#     )
    
#     # Predefined time ranges
#     time_range = django_filters.ChoiceFilter(
#         method='filter_by_time_range',
#         choices=[
#             ('last_hour', 'Last Hour'),
#             ('last_4_hours', 'Last 4 Hours'),
#             ('last_12_hours', 'Last 12 Hours'),
#             ('last_24_hours', 'Last 24 Hours'),
#         ],
#         label='Time Range'
#     )
    
#     class Meta:
#         abstract = True
    
#     def filter_by_time_range(self, queryset, name, value):
#         """Filter by predefined time ranges"""
#         now = timezone.now()
        
#         time_deltas = {
#             'last_hour': timedelta(hours=1),
#             'last_4_hours': timedelta(hours=4),
#             'last_12_hours': timedelta(hours=12),
#             'last_24_hours': timedelta(hours=24),
#         }
        
#         if value in time_deltas:
#             start_time = now - time_deltas[value]
#             return queryset.filter(created_at__gte=start_time)
        
#         return queryset


# # class PriorityFilter(django_filters.FilterSet):
# #     """
# #     Filter for priority-based records
# #     """
# #     priority = django_filters.MultipleChoiceFilter(
# #         choices=[
# #             (1, 'Low'),
# #             (2, 'Normal'),
# #             (3, 'High'),
# #             (4, 'Critical'),
# #             (5, 'Urgent'),
# #         ],
# #         widget=forms.CheckboxSelectMultiple,
# #         label='Priority Levels'
# #     )
    
# #     min_priority = django_filters.NumberFilter(
# #         field_name='priority',
# #         lookup_expr='gte',
# #         label='Minimum Priority'
# #     )
    
# #     max_priority = django_filters.NumberFilter(
# #         field_name='priority',
# #         lookup_expr='lte',
# #         label='Maximum Priority'
# #     )
    
# #     class Meta:
# #         abstract = True


# # class PerformanceFilter(django_filters.FilterSet):
# #     """
# #     Filter for performance-related metrics
# #     """
# #     # Performance threshold filters
# #     min_performance = django_filters.NumberFilter(
# #         method='filter_min_performance',
# #         label='Minimum Performance (%)'
# #     )
    
# #     performance_category = django_filters.ChoiceFilter(
# #         method='filter_performance_category',
# #         choices=[
# #             ('excellent', 'Excellent (95-100%)'),
# #             ('good', 'Good (85-94%)'),
# #             ('average', 'Average (70-84%)'),
# #             ('poor', 'Poor (50-69%)'),
# #             ('critical', 'Critical (<50%)'),
# #         ],
# #         label='Performance Category'
# #     )
    
# #     class Meta:
# #         abstract = True
    
# #     def filter_min_performance(self, queryset, name, value):
# #         """Override in subclasses to specify performance field"""
# #         raise NotImplementedError("Subclasses must implement filter_min_performance")
    
# #     def filter_performance_category(self, queryset, name, value):
# #         """Filter by performance categories"""
# #         performance_ranges = {
# #             'excellent': (95, 100),
# #             'good': (85, 94),
# #             'average': (70, 84),
# #             'poor': (50, 69),
# #             'critical': (0, 49),
# #         }
        
# #         if value in performance_ranges:
# #             min_val, max_val = performance_ranges[value]
# #             # Override in subclasses to specify field
# #             return self.filter_performance_range(queryset, min_val, max_val)
        
# #         return queryset
    
# #     def filter_performance_range(self, queryset, min_val, max_val):
# #         """Override in subclasses to specify performance field"""
# #         raise NotImplementedError("Subclasses must implement filter_performance_range")


# # class HealthStatusFilter(django_filters.FilterSet):
# #     """
# #     Filter for health status records
# #     """
# #     health_status = django_filters.MultipleChoiceFilter(
# #         choices=[
# #             ('EXCELLENT', 'Excellent'),
# #             ('GOOD', 'Good'),
# #             ('FAIR', 'Fair'),
# #             ('POOR', 'Poor'),
# #             ('CRITICAL', 'Critical'),
# #             ('FAILED', 'Failed'),
# #         ],
# #         widget=forms.CheckboxSelectMultiple,
# #         label='Health Status'
# #     )
    
# #     health_category = django_filters.ChoiceFilter(
# #         method='filter_health_category',
# #         choices=[
# #             ('healthy', 'Healthy (Excellent/Good)'),
# #             ('warning', 'Warning (Fair)'),
# #             ('critical', 'Critical (Poor/Critical/Failed)'),
# #         ],
# #         label='Health Category'
# #     )
    
# #     min_health_score = django_filters.NumberFilter(
# #         field_name='health_score',
# #         lookup_expr='gte',
# #         label='Minimum Health Score'
# #     )
    
# #     max_health_score = django_filters.NumberFilter(
# #         field_name='health_score',
# #         lookup_expr='lte',
# #         label='Maximum Health Score'
# #     )
    
# #     class Meta:
# #         abstract = True
    
# #     def filter_health_category(self, queryset, name, value):
# #         """Filter by health categories"""
# #         if value == 'healthy':
# #             return queryset.filter(health_status__in=['EXCELLENT', 'GOOD'])
# #         elif value == 'warning':
# #             return queryset.filter(health_status='FAIR')
# #         elif value == 'critical':
# #             return queryset.filter(health_status__in=['POOR', 'CRITICAL', 'FAILED'])
        
# #         return queryset


# # class MaintenanceFilter(django_filters.FilterSet):
# #     """
# #     Filter for maintenance-related records
# #     """
# #     maintenance_status = django_filters.ChoiceFilter(
# #         method='filter_maintenance_status',
# #         choices=[
# #             ('due_now', 'Due Now'),
# #             ('due_soon', 'Due Within 7 Days'),
# #             ('overdue', 'Overdue'),
# #             ('up_to_date', 'Up to Date'),
# #         ],
# #         label='Maintenance Status'
# #     )
    
# #     days_until_maintenance = django_filters.NumberFilter(
# #         method='filter_days_until_maintenance',
# #         label='Days Until Maintenance'
# #     )
    
# #     class Meta:
# #         abstract = True
    
# #     def filter_maintenance_status(self, queryset, name, value):
# #         """Filter by maintenance status"""
# #         today = timezone.now().date()
        
# #         if value == 'due_now':
# #             return queryset.filter(next_scheduled_maintenance__lte=today)
# #         elif value == 'due_soon':
# #             soon_date = today + timedelta(days=7)
# #             return queryset.filter(
# #                 next_scheduled_maintenance__gte=today,
# #                 next_scheduled_maintenance__lte=soon_date
# #             )
# #         elif value == 'overdue':
# #             return queryset.filter(next_scheduled_maintenance__lt=today)
# #         elif value == 'up_to_date':
# #             return queryset.filter(next_scheduled_maintenance__gt=today + timedelta(days=7))
        
# #         return queryset
    
# #     def filter_days_until_maintenance(self, queryset, name, value):
# #         """Filter by days until maintenance"""
# #         target_date = timezone.now().date() + timedelta(days=value)
# #         return queryset.filter(next_scheduled_maintenance__lte=target_date)


# # class DepotFilter(django_filters.FilterSet):
# #     """
# #     Filter for depot-related records
# #     """
# #     current_depot = django_filters.ModelChoiceFilter(
# #         queryset=None,  # Set in __init__
# #         label='Current Depot'
# #     )
    
# #     has_depot_assigned = django_filters.BooleanFilter(
# #         method='filter_has_depot',
# #         widget=forms.CheckboxInput,
# #         label='Has Depot Assigned'
# #     )
    
# #     def __init__(self, *args, **kwargs):
# #         super().__init__(*args, **kwargs)
# #         # Dynamically set depot queryset
# #         try:
# #             from depot_management.models import Depot
# #             self.filters['current_depot'].queryset = Depot.objects.filter(is_active=True)
# #         except ImportError:
# #             pass
    
# #     class Meta:
# #         abstract = True
    
# #     def filter_has_depot(self, queryset, name, value):
# #         """Filter by depot assignment"""
# #         if value:
# #             return queryset.filter(current_depot__isnull=False)
# #         else:
# #             return queryset.filter(current_depot__isnull=True)


# # class CustomRangeFilter(django_filters.RangeFilter):
# #     """
# #     Custom range filter with better widget
# #     """
    
# #     def __init__(self, *args, **kwargs):
# #         kwargs.setdefault('widget', django_filters.widgets.RangeWidget)
# #         super().__init__(*args, **kwargs)


# # class ExactInFilter(django_filters.BaseInFilter, django_filters.CharFilter):
# #     """
# #     Filter for exact matches in a list of values
# #     """
# #     pass


# # class NumberInFilter(django_filters.BaseInFilter, django_filters.NumberFilter):
# #     """
# #     Filter for numeric values in a list
# #     """
# #     pass


# # # Utility functions for filters
# # def get_date_range_queryset(queryset, date_field, start_date, end_date):
# #     """
# #     Utility function to filter queryset by date range
# #     """
# #     filters = {}
# #     if start_date:
# #         filters[f'{date_field}__gte'] = start_date
# #     if end_date:
# #         filters[f'{date_field}__lte'] = end_date
    
# #     return queryset.filter(**filters) if filters else queryset


# # def get_numeric_range_queryset(queryset, field_name, min_value, max_value):
# #     """
# #     Utility function to filter queryset by numeric range
# #     """
# #     filters = {}
# #     if min_value is not None:
# #         filters[f'{field_name}__gte'] = min_value
# #     if max_value is not None:
# #         filters[f'{field_name}__lte'] = max_value
    
# #     return queryset.filter(**filters) if filters else queryset


# # def apply_text_search(queryset, search_term, search_fields):
# #     """
# #     Apply text search across multiple fields
# #     """
# #     if not search_term or not search_fields:
# #         return queryset
    
# #     search_query = Q()
# #     for field in search_fields:
# #         search_query |= Q(**{f'{field}__icontains': search_term})
    
# #     return queryset.filter(search_query)


# # # Common filter field configurations
# # COMMON_DATE_FILTERS = {
# #     'created_date_from': django_filters.DateFilter(
# #         field_name='created_at',
# #         lookup_expr='gte',
# #         widget=forms.DateInput(attrs={'type': 'date'})
# #     ),
# #     'created_date_to': django_filters.DateFilter(
# #         field_name='created_at',
# #         lookup_expr='lte',
# #         widget=forms.DateInput(attrs={'type': 'date'})
# #     ),
# #     'updated_date_from': django_filters.DateFilter(
# #         field_name='updated_at',
# #         lookup_expr='gte',
# #         widget=forms.DateInput(attrs={'type': 'date'})
# #     ),
# #     'updated_date_to': django_filters.DateFilter(
# #         field_name='updated_at',
# #         lookup_expr='lte',
# #         widget=forms.DateInput(attrs={'type': 'date'})
# #     ),
# # }

# # COMMON_STATUS_FILTERS = {
# #     'is_active': BooleanFilter(),
# #     'status_filter': django_filters.ChoiceFilter(
# #         method='filter_by_status',
# #         choices=[
# #             ('active', 'Active'),
# #             ('inactive', 'Inactive'),
# #             ('all', 'All'),
# #         ]
# #     ),
# # }


# # # Filter mixins for common functionality
# # class DateFilterMixin:
# #     """
# #     Mixin to add common date filters to FilterSets
# #     """
    
# #     def __init__(self, *args, **kwargs):
# #         super().__init__(*args, **kwargs)
# #         for name, filter_field in COMMON_DATE_FILTERS.items():
# #             if name not in self.filters:
# #                 self.filters[name] = filter_field


# # class StatusFilterMixin:
# #     """
# #     Mixin to add common status filters to FilterSets
# #     """
    
# #     def __init__(self, *args, **kwargs):
# #         super().__init__(*args, **kwargs)
# #         for name, filter_field in COMMON_STATUS_FILTERS.items():
# #             if name not in self.filters:
# #                 self.filters[name] = filter_field