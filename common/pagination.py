"""
Common pagination classes for KMRL Train Induction System
"""

from rest_framework import pagination
from rest_framework.response import Response
from collections import OrderedDict
from django.core.paginator import Paginator
from django.db.models import Count
import math


class StandardResultsSetPagination(pagination.PageNumberPagination):
    """
    Standard pagination class for most API endpoints
    """
    page_size = 20
    page_size_query_param = 'page_size'
    page_query_param = 'page'
    max_page_size = 100
    
    def get_paginated_response(self, data):
        """
        Return a paginated style Response object
        """
        return Response(OrderedDict([
            ('count', self.page.paginator.count),
            ('pages', self.page.paginator.num_pages),
            ('current_page', self.page.number),
            ('page_size', self.get_page_size(self.request)),
            ('next', self.get_next_link()),
            ('previous', self.get_previous_link()),
            ('has_next', self.page.has_next()),
            ('has_previous', self.page.has_previous()),
            ('results', data)
        ]))
    
    def get_page_size(self, request):
        """
        Return the page size to use with this pagination instance
        """
        if self.page_size_query_param:
            try:
                page_size = int(request.query_params[self.page_size_query_param])
                if page_size > 0:
                    return min(page_size, self.max_page_size)
            except (KeyError, ValueError):
                pass
        return self.page_size


class LargeResultsSetPagination(StandardResultsSetPagination):
    """
    Pagination class for endpoints with large result sets
    """
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 200


class SmallResultsSetPagination(StandardResultsSetPagination):
    """
    Pagination class for endpoints with small result sets
    """
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 50


class CustomLimitOffsetPagination(pagination.LimitOffsetPagination):
    """
    Custom limit/offset pagination with enhanced response
    """
    default_limit = 20
    limit_query_param = 'limit'
    offset_query_param = 'offset'
    max_limit = 100
    
    def get_paginated_response(self, data):
        """
        Return a paginated style Response object
        """
        total_count = self.count
        limit = self.get_limit(self.request)
        offset = self.get_offset(self.request)
        
        return Response(OrderedDict([
            ('count', total_count),
            ('limit', limit),
            ('offset', offset),
            ('pages', math.ceil(total_count / limit) if limit else 1),
            ('current_page', (offset // limit) + 1 if limit else 1),
            ('next', self.get_next_link()),
            ('previous', self.get_previous_link()),
            ('results', data)
        ]))


class CursorPaginationWithCount(pagination.CursorPagination):
    """
    Cursor pagination with count information (for real-time data)
    """
    page_size = 20
    page_size_query_param = 'page_size'
    cursor_query_param = 'cursor'
    ordering = '-created_at'
    max_page_size = 100
    
    def get_paginated_response(self, data):
        """
        Return a paginated style Response object with cursor info
        """
        return Response(OrderedDict([
            ('next', self.get_next_link()),
            ('previous', self.get_previous_link()),
            ('page_size', self.get_page_size(self.request)),
            ('has_next', self.has_next),
            ('has_previous', self.has_previous),
            ('results', data)
        ]))


class AnalyticsPagination(pagination.PageNumberPagination):
    """
    Specialized pagination for analytics endpoints
    """
    page_size = 100
    page_size_query_param = 'page_size'
    max_page_size = 500
    
    def get_paginated_response(self, data):
        """
        Enhanced response with analytics metadata
        """
        # Calculate some basic analytics if data contains numeric fields
        analytics = self.calculate_analytics(data)
        
        return Response(OrderedDict([
            ('count', self.page.paginator.count),
            ('pages', self.page.paginator.num_pages),
            ('current_page', self.page.number),
            ('page_size', self.get_page_size(self.request)),
            ('next', self.get_next_link()),
            ('previous', self.get_previous_link()),
            ('analytics', analytics),
            ('results', data)
        ]))
    
    def calculate_analytics(self, data):
        """
        Calculate basic analytics for the current page
        """
        if not data:
            return {}
        
        analytics = {
            'page_count': len(data),
            'total_records': self.page.paginator.count
        }
        
        # Add field-specific analytics if applicable
        if isinstance(data, list) and data:
            first_item = data[0]
            if isinstance(first_item, dict):
                # Look for common numeric fields
                numeric_fields = ['total_mileage', 'service_availability', 'health_score', 'distance_covered']
                for field in numeric_fields:
                    if field in first_item:
                        values = [item.get(field, 0) for item in data if item.get(field) is not None]
                        if values:
                            analytics[f'{field}_avg'] = round(sum(values) / len(values), 2)
                            analytics[f'{field}_min'] = min(values)
                            analytics[f'{field}_max'] = max(values)
        
        return analytics


class NoCountPagination(pagination.PageNumberPagination):
    """
    Pagination without count query for performance optimization
    """
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100
    
    def get_paginated_response(self, data):
        """
        Return paginated response without count information
        """
        return Response(OrderedDict([
            ('page_size', self.get_page_size(self.request)),
            ('current_page', self.page.number),
            ('next', self.get_next_link()),
            ('previous', self.get_previous_link()),
            ('has_next', self.page.has_next()),
            ('has_previous', self.page.has_previous()),
            ('results', data)
        ]))


class CustomPageNumberPagination(pagination.PageNumberPagination):
    """
    Customizable pagination class with dynamic page sizes
    """
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100
    
    def __init__(self, default_page_size=None, max_page_size=None):
        if default_page_size:
            self.page_size = default_page_size
        if max_page_size:
            self.max_page_size = max_page_size
    
    def get_paginated_response(self, data):
        """
        Enhanced paginated response with metadata
        """
        # Get pagination metadata
        page_info = {
            'count': self.page.paginator.count,
            'pages': self.page.paginator.num_pages,
            'current_page': self.page.number,
            'page_size': self.get_page_size(self.request),
            'start_index': self.page.start_index(),
            'end_index': self.page.end_index(),
        }
        
        # Add navigation info
        navigation = {
            'next': self.get_next_link(),
            'previous': self.get_previous_link(),
            'has_next': self.page.has_next(),
            'has_previous': self.page.has_previous(),
            'first': self.request.build_absolute_uri(
                f"?{self.page_query_param}=1"
            ) if self.page.number > 1 else None,
            'last': self.request.build_absolute_uri(
                f"?{self.page_query_param}={self.page.paginator.num_pages}"
            ) if self.page.number < self.page.paginator.num_pages else None,
        }
        
        return Response(OrderedDict([
            ('pagination', page_info),
            ('navigation', navigation),
            ('results', data)
        ]))


# Utility functions for pagination
def get_paginated_response(queryset, request, serializer_class, pagination_class=StandardResultsSetPagination):
    """
    Utility function to get paginated response for custom views
    """
    paginator = pagination_class()
    page = paginator.paginate_queryset(queryset, request)
    
    if page is not None:
        serializer = serializer_class(page, many=True, context={'request': request})
        return paginator.get_paginated_response(serializer.data)
    
    serializer = serializer_class(queryset, many=True, context={'request': request})
    return Response(serializer.data)


def calculate_pagination_range(current_page, total_pages, window_size=5):
    """
    Calculate pagination range for UI display
    """
    if total_pages <= window_size:
        return list(range(1, total_pages + 1))
    
    # Calculate start and end of pagination window
    half_window = window_size // 2
    start = max(1, current_page - half_window)
    end = min(total_pages, current_page + half_window)
    
    # Adjust if we're at the beginning or end
    if end - start + 1 < window_size:
        if start == 1:
            end = min(total_pages, start + window_size - 1)
        else:
            start = max(1, end - window_size + 1)
    
    return list(range(start, end + 1))


class InfinitePagination(pagination.PageNumberPagination):
    """
    Pagination for infinite scroll interfaces
    """
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100
    
    def get_paginated_response(self, data):
        """
        Return response optimized for infinite scroll
        """
        has_next = self.page.has_next()
        next_page = self.page.number + 1 if has_next else None
        
        return Response(OrderedDict([
            ('has_next', has_next),
            ('next_page', next_page),
            ('current_page', self.page.number),
            ('page_size', self.get_page_size(self.request)),
            ('results', data)
        ]))


# Pagination class mapping for different use cases
PAGINATION_CLASSES = {
    'standard': StandardResultsSetPagination,
    'large': LargeResultsSetPagination,
    'small': SmallResultsSetPagination,
    'analytics': AnalyticsPagination,
    'infinite': InfinitePagination,
    'no_count': NoCountPagination,
    'cursor': CursorPaginationWithCount,
}