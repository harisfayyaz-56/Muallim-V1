from django.utils import timezone
from datetime import timedelta
from rest_framework import serializers
from reviews.models import Review
from bookings.models import Booking

class ReviewSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField(read_only=True)
    student_avatar = serializers.SerializerMethodField(read_only=True)
    booking_subject = serializers.ReadOnlyField(source='booking.subject')

    class Meta:
        model = Review
        fields = [
            'id', 'booking', 'rating', 'title', 'comment', 
            'teaching_quality', 'communication', 'punctuality', 
            'created_at', 'updated_at', 'student_name', 'student_avatar', 'booking_subject'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_student_name(self, obj):
        return obj.student.get_full_name() or obj.student.username

    def get_student_avatar(self, obj):
        profile = getattr(obj.student, 'profile', None)
        request = self.context.get('request')
        if profile and profile.profile_picture:
            return request.build_absolute_uri(profile.profile_picture.url) if request else profile.profile_picture.url
        return None

    def validate(self, attrs):
        request = self.context.get('request')
        
        if not request or not request.user:
            raise serializers.ValidationError("Authentication credentials were not provided.")
            
        user = request.user
        
        if self.instance:
            # Update validation
            time_elapsed = timezone.now() - self.instance.created_at
            if time_elapsed > timedelta(hours=48):
                raise serializers.ValidationError("Reviews cannot be edited after 48 hours.")
            
            if 'booking' in attrs and attrs['booking'] != self.instance.booking:
                raise serializers.ValidationError({"booking": "Cannot change the booking associated with a review."})
                
            if self.instance.student != user:
                raise serializers.ValidationError("Only the author can edit this review.")
                
            return attrs
            
        else:
            # Create validation
            booking = attrs.get('booking')
            if not booking:
                raise serializers.ValidationError({"booking": "This field is required."})
                
            if booking.student != user:
                raise serializers.ValidationError("Only the student who booked this session can write a review.")
                
            if booking.status != 'completed':
                raise serializers.ValidationError("You can only review completed sessions.")
                
            if hasattr(booking, 'review'):
                raise serializers.ValidationError("You have already reviewed this session.")
                
            return attrs

    def create(self, validated_data):
        booking = validated_data.get('booking')
        validated_data['student'] = self.context['request'].user
        validated_data['teacher'] = booking.teacher
        return super().create(validated_data)
