from rest_framework import serializers
from django.contrib.auth.models import User
from users.models import UserProfile, Teacher
from .utils import validate_avatar_file


class TeacherAvailabilityUpdateSerializer(serializers.Serializer):
    grid = serializers.DictField(required=False)
    session_duration = serializers.ChoiceField(choices=['30', '60'], required=False)


class UserProfileSerializer(serializers.ModelSerializer):
    """Serializer for user profile with timezone support"""
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    first_name = serializers.CharField(source='user.first_name', required=False)
    last_name = serializers.CharField(source='user.last_name', required=False)
    has_password = serializers.SerializerMethodField()
    has_teacher_profile = serializers.SerializerMethodField()
    teacher_status = serializers.SerializerMethodField()
    is_staff = serializers.BooleanField(source='user.is_staff', read_only=True)
    is_superuser = serializers.BooleanField(source='user.is_superuser', read_only=True)

    class Meta:
        model = UserProfile
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'user_type', 'phone', 'bio', 'profile_picture', 'location',
            'timezone', 'currency', 'created_at', 'updated_at', 'has_password',
            'has_teacher_profile', 'teacher_status', 'is_staff', 'is_superuser'
        ]
        read_only_fields = ['id', 'currency', 'created_at', 'updated_at']

    def get_has_password(self, obj):
        return obj.user.has_usable_password()

    def get_has_teacher_profile(self, obj):
        return hasattr(obj.user, 'teacher_profile')

    def get_teacher_status(self, obj):
        if hasattr(obj.user, 'teacher_profile'):
            return obj.user.teacher_profile.status
        return None

    def update(self, instance, validated_data):
        """Handle nested user data updates"""
        user_data = validated_data.pop('user', {})
        if user_data:
            user = instance.user
            user.first_name = user_data.get('first_name', user.first_name)
            user.last_name = user_data.get('last_name', user.last_name)
            user.save()
        return super().update(instance, validated_data)


class TeacherSerializer(serializers.ModelSerializer):
    """Serializer for teacher profile"""
    user = serializers.HiddenField(default=serializers.CurrentUserDefault())
    status = serializers.CharField(read_only=True)
    rejection_reason = serializers.CharField(read_only=True)
    name = serializers.SerializerMethodField()
    email = serializers.SerializerMethodField()
    avatar = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()

    class Meta:
        model = Teacher
        fields = [
            'id', 'user', 'bio', 'headline', 'categories', 'tags', 'qualifications', 'hourly_rate',
            'experience_level', 'subjects', 'languages', 'is_verified', 'session_duration',
            'status', 'rejection_reason', 'rating', 'reputation_score', 'total_reviews', 'students_count',
            'lessons_completed', 'created_at', 'updated_at',
            'name', 'email', 'avatar', 'location',
            'subject_prices', 'min_price', 'max_price'
        ]
        read_only_fields = [
            'id', 'is_verified', 'status', 'rejection_reason', 'rating', 'reputation_score', 'total_reviews',
            'students_count', 'lessons_completed', 'created_at', 'updated_at',
            'name', 'email', 'avatar', 'location',
            'min_price', 'max_price'
        ]

    def get_name(self, obj):
        return obj.user.get_full_name() or obj.user.username

    def get_email(self, obj):
        return obj.user.email

    def get_avatar(self, obj):
        profile = getattr(obj.user, 'profile', None)
        request = self.context.get('request')
        if profile and profile.profile_picture:
            return request.build_absolute_uri(profile.profile_picture.url) if request else profile.profile_picture.url
        return None

    def get_location(self, obj):
        profile = getattr(obj.user, 'profile', None)
        return profile.location if profile else ""

    def _validate_subject_field(self, value):
        """Shared validation for categories/subjects fields."""
        if not value:
            return value
        items = [s.strip() for s in value.split(',') if s.strip()]
        if len(items) > 7:
            raise serializers.ValidationError('You can add a maximum of 7 subjects/categories.')
        for item in items:
            if len(item) > 128:
                raise serializers.ValidationError(f'Subject "{item[:30]}..." exceeds the 128-character limit.')
        return value

    def validate_categories(self, value):
        return self._validate_subject_field(value)

    def validate_subjects(self, value):
        return self._validate_subject_field(value)

    def validate_subject_prices(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("subject_prices must be a dictionary.")
        for k, v in value.items():
            if v is not None:
                try:
                    price_val = float(v)
                    if price_val < 0:
                        raise serializers.ValidationError(f"Price for '{k}' cannot be negative.")
                except (ValueError, TypeError):
                    raise serializers.ValidationError(f"Invalid price value for '{k}'. Must be a number.")
        return value


class TimezoneUpdateSerializer(serializers.ModelSerializer):
    """Serializer for timezone updates only"""
    class Meta:
        model = UserProfile
        fields = ['timezone']


class AvatarUploadSerializer(serializers.ModelSerializer):
    """Serializer for avatar upload with validation"""
    profile_picture = serializers.ImageField(required=True)
    
    class Meta:
        model = UserProfile
        fields = ['profile_picture']
    
    def validate_profile_picture(self, value):
        """Validate avatar file before saving"""
        if value:
            validate_avatar_file(value)
        return value
    
    def to_representation(self, instance):
        """Return avatar URL after upload"""
        representation = super().to_representation(instance)
        request = self.context.get('request')
        if instance.profile_picture:
            representation['profile_picture_url'] = request.build_absolute_uri(
                instance.profile_picture.url
            ) if request else instance.profile_picture.url
        return representation
