from django_filters import rest_framework as django_filters
from django.db.models import Q
from rest_framework import filters as drf_filters
from api.models import Teacher

class TeacherFilter(django_filters.FilterSet):
    min_rate = django_filters.NumberFilter(field_name='hourly_rate', lookup_expr='gte')
    max_rate = django_filters.NumberFilter(field_name='hourly_rate', lookup_expr='lte')
    subject = django_filters.CharFilter(method='filter_subject')
    min_rating = django_filters.NumberFilter(method='filter_min_rating')

    class Meta:
        model = Teacher
        fields = ['min_rate', 'max_rate', 'subject', 'min_rating']

    def filter_subject(self, queryset, name, value):
        if not value:
            return queryset
        return queryset.filter(
            Q(categories__icontains=value) |
            Q(subjects__icontains=value)
        )

    def filter_min_rating(self, queryset, name, value):
        if not value:
            return queryset
        try:
            val_float = float(value)
            # Match ratings >= minimum OR default 0.0 rating for new teachers
            return queryset.filter(
                Q(rating__gte=val_float) | Q(rating=0.0)
            )
        except ValueError:
            return queryset


class TeacherOrderingFilter(drf_filters.OrderingFilter):
    def get_ordering(self, request, queryset, view):
        params = request.query_params.get(self.ordering_param)
        if params:
            fields = [param.strip() for param in params.split(',')]
            # Map custom frontend fields to DB fields
            mapping = {
                'price_asc': 'hourly_rate',
                'price_desc': '-hourly_rate',
                'reviews': '-total_reviews',
                'total_reviews': '-total_reviews',
                '-total_reviews': '-total_reviews',
                'rating': '-rating',
                '-rating': '-rating',
                'created_at': '-created_at',
                '-created_at': '-created_at',
            }
            ordering = []
            for field in fields:
                if field in mapping:
                    ordering.append(mapping[field])
                elif field == 'relevance':
                    ordering.append('-rating')
                else:
                    # Only append if it's a valid field on the Teacher model to avoid server crashes
                    clean_field = field.lstrip('-')
                    try:
                        Teacher._meta.get_field(clean_field)
                        ordering.append(field)
                    except Exception:
                        ordering.append('-rating')
            return ordering
        # Default ordering if no param is provided: -rating
        return ['-rating']
