from rest_framework import serializers
from bookings.models import Booking
from users.models import Teacher
from .utils import validate_booking_slot


class BookingSerializer(serializers.ModelSerializer):
    student = serializers.HiddenField(default=serializers.CurrentUserDefault())
    student_id = serializers.ReadOnlyField(source='student.id')
    teacher_id = serializers.IntegerField(write_only=True, required=True)
    teacher_id_read = serializers.SerializerMethodField()
    teacher_name = serializers.SerializerMethodField()
    teacher_avatar = serializers.SerializerMethodField()
    student_name = serializers.SerializerMethodField()
    student_avatar = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()
    payment_method = serializers.SerializerMethodField()
    payment_transaction_id = serializers.SerializerMethodField()
    is_reviewed = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()
    review_details = serializers.SerializerMethodField()

    meeting_link = serializers.SerializerMethodField()
    relaxation_hours = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            'id', 'student', 'student_id', 'teacher_id', 'teacher_id_read', 'teacher_name', 'teacher_avatar',
            'student_name', 'student_avatar', 'subject', 'description', 'scheduled_date',
            'duration_minutes', 'status', 'amount', 'meeting_link', 'relaxation_hours', 'notes', 'rejection_reason', 'created_at', 'updated_at',
            'payment_status', 'payment_method', 'payment_transaction_id', 'tutoring_mode', 'student_address',
            'session_start_tutor', 'session_start_student', 'session_started_at',
            'session_end_tutor', 'session_end_student', 'session_ended_at',
            'extra_amount', 'extra_payment_status', 'cancellation_fee', 'refund_amount', 'payout_status', 'is_reviewed',
            'is_disputed', 'no_show_by', 'rating', 'review_details'
        ]
        read_only_fields = [
            'id', 'student', 'student_id', 'status', 'teacher_id_read', 'teacher_name', 'teacher_avatar',
            'student_name', 'student_avatar', 'rejection_reason', 'created_at', 'updated_at',
            'payment_status', 'payment_method', 'payment_transaction_id', 'relaxation_hours',
            'session_start_tutor', 'session_start_student', 'session_started_at',
            'session_end_tutor', 'session_end_student', 'session_ended_at',
            'extra_amount', 'extra_payment_status', 'cancellation_fee', 'refund_amount', 'payout_status', 'is_reviewed', 'is_disputed', 'no_show_by', 'rating', 'review_details'
        ]

    def get_meeting_link(self, obj):
        if not obj.meeting_link:
            return None
        
        from django.utils import timezone
        from django.conf import settings
        now = timezone.now()
        
        relaxation_hours = getattr(settings, 'SESSION_RELAXATION_HOURS', 6)
        if obj.scheduled_date:
            time_diff = now - obj.scheduled_date
            if time_diff.total_seconds() > (relaxation_hours * 3600):
                return None
                
        return obj.meeting_link

    def get_relaxation_hours(self, obj):
        from django.conf import settings
        return getattr(settings, 'SESSION_RELAXATION_HOURS', 6)

    def get_teacher_id_read(self, obj):
        return obj.teacher_id

    def get_teacher_name(self, obj):
        return obj.teacher.user.get_full_name() or obj.teacher.user.username

    def get_teacher_avatar(self, obj):
        profile = getattr(obj.teacher.user, 'profile', None)
        request = self.context.get('request')
        if profile and profile.profile_picture:
            return request.build_absolute_uri(profile.profile_picture.url) if request else profile.profile_picture.url
        return None

    def get_student_name(self, obj):
        return obj.student.get_full_name() or obj.student.username

    def get_student_avatar(self, obj):
        profile = getattr(obj.student, 'profile', None)
        request = self.context.get('request')
        if profile and profile.profile_picture:
            return request.build_absolute_uri(profile.profile_picture.url) if request else profile.profile_picture.url
        return None

    def get_payment_status(self, obj):
        return obj.payment.payment_status if hasattr(obj, 'payment') else 'pending'

    def get_payment_method(self, obj):
        return obj.payment.payment_method if hasattr(obj, 'payment') else None

    def get_payment_transaction_id(self, obj):
        return obj.payment.transaction_id if hasattr(obj, 'payment') else None

    def get_is_reviewed(self, obj):
        return hasattr(obj, 'review')

    def get_rating(self, obj):
        if hasattr(obj, 'review'):
            return obj.review.rating
        return None

    def get_review_details(self, obj):
        if hasattr(obj, 'review'):
            return {
                'id': obj.review.id,
                'rating': obj.review.rating,
                'title': obj.review.title,
                'comment': obj.review.comment,
                'teaching_quality': obj.review.teaching_quality,
                'communication': obj.review.communication,
                'punctuality': obj.review.punctuality,
                'created_at': obj.review.created_at.isoformat()
            }
        return None

    def validate_teacher_id(self, value):
        try:
            teacher = Teacher.objects.get(pk=value)
            if teacher.status != 'approved':
                raise serializers.ValidationError('Teacher is not available for bookings')
            
            # Prevent booking oneself
            request = self.context.get('request')
            if request and request.user == teacher.user:
                raise serializers.ValidationError('You cannot book a session with yourself')
        except Teacher.DoesNotExist:
            raise serializers.ValidationError('Teacher not found')
        return value

    def validate(self, attrs):
        teacher_id = self.initial_data.get('teacher_id')
        scheduled_date = attrs.get('scheduled_date')
        duration_minutes = attrs.get('duration_minutes', 60)

        # Enforce learning note requirement
        notes = attrs.get('notes')
        description = attrs.get('description')
        if not notes or not notes.strip():
            if description and description.strip():
                attrs['notes'] = description
            else:
                raise serializers.ValidationError({'notes': 'A learning note explaining what you want to learn is required.'})
        elif not description or not description.strip():
            attrs['description'] = notes

        # Tutoring mode validation
        tutoring_mode = attrs.get('tutoring_mode', 'remote')
        student_address = attrs.get('student_address')
        if tutoring_mode == 'in_person' and (not student_address or not student_address.strip()):
            raise serializers.ValidationError({'student_address': 'Student address is required for In-Person lessons.'})
        elif tutoring_mode == 'remote':
            attrs['student_address'] = None

        if teacher_id and scheduled_date:
            try:
                teacher = Teacher.objects.get(pk=teacher_id)
                validate_booking_slot(teacher, scheduled_date, duration_minutes)
                
                # Calculate/override amount on the backend based on subject price
                subject = attrs.get('subject')
                rate = float(teacher.hourly_rate)
                if subject and isinstance(teacher.subject_prices, dict):
                    cleaned_subject = subject.strip().lower()
                    for k, v in teacher.subject_prices.items():
                        if k.strip().lower() == cleaned_subject and v is not None:
                            try:
                                rate = float(v)
                            except (ValueError, TypeError):
                                pass
                            break
                from decimal import Decimal
                attrs['amount'] = Decimal(str(round(rate * (duration_minutes / 60.0), 2)))
            except ValueError as e:
                raise serializers.ValidationError({'scheduled_date': str(e)})
            except Teacher.DoesNotExist:
                pass
        return attrs

    def create(self, validated_data):
        teacher_id = validated_data.pop('teacher_id')
        teacher = Teacher.objects.get(pk=teacher_id)
        booking = Booking.objects.create(teacher=teacher, **validated_data)
        return booking
