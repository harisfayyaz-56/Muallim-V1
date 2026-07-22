from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class UserProfile(models.Model):
    """Extended user profile for all users"""
    USER_TYPE_CHOICES = (
        ('student', 'Student'),
        ('teacher', 'Teacher'),
        ('both', 'Both Student and Teacher'),
    )
    
    TIMEZONE_CHOICES = (
        ('Asia/Dubai', 'Dubai (GST, UTC+4)'),
        ('Asia/Abu_Dhabi', 'Abu Dhabi (GST, UTC+4)'),
        ('Asia/Sharjah', 'Sharjah (GST, UTC+4)'),
        ('Asia/Kolkata', 'India (IST, UTC+5:30)'),
        ('Asia/Karachi', 'Karachi (PKT, UTC+5)'),
        ('Europe/London', 'London (GMT, UTC+0)'),
        ('US/Eastern', 'Eastern (EST/EDT, UTC-5/-4)'),
        ('US/Central', 'Central (CST/CDT, UTC-6/-5)'),
        ('US/Mountain', 'Mountain (MST/MDT, UTC-7/-6)'),
        ('US/Pacific', 'Pacific (PST/PDT, UTC-8/-7)'),
        ('Europe/Paris', 'Central Europe (CET, UTC+1)'),
    )

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    user_type = models.CharField(max_length=10, choices=USER_TYPE_CHOICES, default='student')
    phone = models.CharField(max_length=20, blank=True, null=True)
    bio = models.TextField(blank=True, null=True)
    profile_picture = models.ImageField(upload_to='profile_pictures/', blank=True, null=True)
    location = models.CharField(max_length=255, blank=True, null=True)
    timezone = models.CharField(max_length=50, choices=TIMEZONE_CHOICES, default='Asia/Dubai')
    currency = models.CharField(max_length=3, default='AED', editable=False)
    email_verified = models.BooleanField(default=False)
    email_otp = models.CharField(max_length=6, blank=True, null=True)
    otp_created_at = models.DateTimeField(blank=True, null=True)
    is_suspended = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.user_type})"

    class Meta:
        verbose_name = "User Profile"
        verbose_name_plural = "User Profiles"


class Teacher(models.Model):
    """Teacher profile with qualifications and specialties"""
    EXPERIENCE_LEVEL_CHOICES = (
        ('beginner', 'Beginner (0-1 year)'),
        ('intermediate', 'Intermediate (1-3 years)'),
        ('advanced', 'Advanced (3-5 years)'),
        ('expert', 'Expert (5+ years)'),
    )

    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )

    SESSION_DURATION_CHOICES = (
        ('30', '30 minutes'),
        ('60', '60 minutes'),
    )

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='teacher_profile')
    bio = models.TextField(blank=True, null=True)
    qualifications = models.TextField(help_text="List of qualifications and certifications")
    headline = models.CharField(max_length=255, blank=True, default="")
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0)])
    experience_level = models.CharField(max_length=20, choices=EXPERIENCE_LEVEL_CHOICES)
    subjects = models.CharField(max_length=500, help_text="Subjects taught, comma-separated")
    categories = models.CharField(max_length=500, blank=True, default="", help_text="Skill categories, comma-separated")
    subject_prices = models.JSONField(default=dict, blank=True)
    min_price = models.DecimalField(max_digits=8, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    max_price = models.DecimalField(max_digits=8, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    languages = models.CharField(max_length=255, help_text="Languages spoken, comma-separated")
    tags = models.CharField(max_length=500, blank=True, default="", help_text="Custom skill tags, comma-separated")
    is_verified = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    rejection_reason = models.TextField(blank=True, null=True)
    verification_date = models.DateTimeField(blank=True, null=True)
    rating = models.FloatField(default=0, validators=[MinValueValidator(0), MaxValueValidator(5)])
    reputation_score = models.IntegerField(
        default=100,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Teacher reputation score out of 100"
    )
    total_reviews = models.IntegerField(default=0)
    students_count = models.IntegerField(default=0)
    lessons_completed = models.IntegerField(default=0)
    session_duration = models.CharField(
        max_length=10, choices=SESSION_DURATION_CHOICES, default='60',
        help_text="Allowed session durations for booking"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        # Bi-directional sync for backwards compatibility
        if not self.headline and self.qualifications:
            self.headline = self.qualifications
        elif self.headline and not self.qualifications:
            self.qualifications = self.headline

        if not self.categories and self.subjects:
            self.categories = self.subjects
        elif self.categories and not self.subjects:
            self.subjects = self.categories

        if not self.tags and self.languages:
            self.tags = self.languages
        elif self.tags and not self.languages:
            self.languages = self.tags

        # Sync is_verified with status
        if self.status == 'approved':
            self.is_verified = True
        else:
            self.is_verified = False

        # Recalculate min_price and max_price based on subject_prices and active subjects/categories
        active_items = set()
        if self.categories:
            active_items.update([c.strip() for c in self.categories.split(',') if c.strip()])
        if self.subjects:
            active_items.update([s.strip() for s in self.subjects.split(',') if s.strip()])
        
        prices = []
        if isinstance(self.subject_prices, dict):
            # Clean keys
            cleaned_prices = {k.strip(): v for k, v in self.subject_prices.items() if v is not None}
            self.subject_prices = cleaned_prices
            
            for item in active_items:
                price_val = cleaned_prices.get(item)
                if price_val is not None:
                    try:
                        prices.append(float(price_val))
                    except (ValueError, TypeError):
                        pass
        
        for item in active_items:
            if not isinstance(self.subject_prices, dict) or item not in self.subject_prices:
                prices.append(float(self.hourly_rate))
                
        valid_prices = [p for p in prices if p > 0]
        if not valid_prices:
            valid_prices = prices if prices else [float(self.hourly_rate)]
            
        from decimal import Decimal
        self.min_price = Decimal(str(round(min(valid_prices), 2)))
        self.max_price = Decimal(str(round(max(valid_prices), 2)))

        super().save(*args, **kwargs)

    def __str__(self):
        return f"Teacher: {self.user.get_full_name() or self.user.username}"

    class Meta:
        verbose_name = "Teacher"
        verbose_name_plural = "Teachers"


class Student(models.Model):
    """Student profile with learning goals"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    grade_level = models.CharField(max_length=50, blank=True, null=True, help_text="e.g., High School, College, Self-Learning")
    learning_goals = models.TextField(blank=True, null=True)
    preferred_subjects = models.CharField(max_length=500, blank=True, null=True, help_text="Preferred subjects, comma-separated")
    languages = models.CharField(max_length=255, blank=True, null=True, help_text="Languages, comma-separated")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Student: {self.user.get_full_name() or self.user.username}"

    class Meta:
        verbose_name = "Student"
        verbose_name_plural = "Students"


class TeacherAvailability(models.Model):
    """Teacher's available time slots"""
    DAY_CHOICES = (
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
        ('saturday', 'Saturday'),
        ('sunday', 'Sunday'),
    )

    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='availabilities')
    day_of_week = models.CharField(max_length=10, choices=DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_available = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.teacher.user.username} - {self.day_of_week} {self.start_time}-{self.end_time}"

    class Meta:
        verbose_name = "Teacher Availability"
        verbose_name_plural = "Teacher Availabilities"
        unique_together = ('teacher', 'day_of_week', 'start_time', 'end_time')


class SubjectCategory(models.Model):
    GROUP_CHOICES = (
        ('academia', 'Academia'),
        ('other', 'Other Activities'),
    )
    name = models.CharField(max_length=128, unique=True)
    group = models.CharField(max_length=20, choices=GROUP_CHOICES, default='academia')
    icon = models.CharField(max_length=10, default='•', help_text="Emoji or icon character")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.get_group_display()})"

    class Meta:
        verbose_name = "Subject Category"
        verbose_name_plural = "Subject Categories"
        ordering = ['name']
