from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator


PAYMENT_STATUS_CHOICES = (
    ('pending', 'Pending'),
    ('completed', 'Completed'),
    ('failed', 'Failed'),
    ('refunded', 'Refunded'),
    ('paid_mock', 'Paid Mock'),
    ('holding_mock', 'Holding Mock'),
    ('failed_mock', 'Failed Mock'),
    ('refunded_mock', 'Refunded Mock'),
    ('released_mock', 'Released Mock'),
)


class Booking(models.Model):
    """Lesson bookings between students and teachers"""
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('confirmed', 'Confirmed'),
        ('rejected', 'Rejected'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
        ('no_show', 'No Show'),
        ('expired', 'Expired'),
    )

    TUTORING_MODE_CHOICES = (
        ('remote', 'Remote'),
        ('in_person', 'In-Person'),
    )

    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookings_as_student')
    teacher = models.ForeignKey('users.Teacher', on_delete=models.CASCADE, related_name='bookings')
    subject = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    scheduled_date = models.DateTimeField()
    duration_minutes = models.IntegerField(default=60, validators=[MinValueValidator(15)])
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    amount = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0)])
    tutoring_mode = models.CharField(max_length=20, choices=TUTORING_MODE_CHOICES, default='remote')
    student_address = models.TextField(blank=True, null=True, help_text="Address of the student for In-Person lessons")
    meeting_link = models.URLField(blank=True, null=True, help_text="Zoom/Google Meet link")
    notes = models.TextField(blank=True, null=True)
    rejection_reason = models.TextField(blank=True, null=True, help_text="Reason why the booking was rejected by the teacher")
    
    # Session start/end confirmations and timing
    session_start_tutor = models.DateTimeField(blank=True, null=True)
    session_start_student = models.DateTimeField(blank=True, null=True)
    session_started_at = models.DateTimeField(blank=True, null=True)
    session_end_tutor = models.DateTimeField(blank=True, null=True)
    session_end_student = models.DateTimeField(blank=True, null=True)
    session_ended_at = models.DateTimeField(blank=True, null=True)
    extra_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    extra_payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    cancellation_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    refund_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)

    reminder_24h_sent = models.BooleanField(default=False)
    reminder_1h_sent = models.BooleanField(default=False)
    payout_status = models.CharField(
        max_length=20,
        choices=(('pending', 'Pending'), ('completed', 'Completed')),
        default='pending',
        help_text="Payout status to teacher"
    )
    is_disputed = models.BooleanField(default=False, help_text="Flags booking as disputed. Blocks automatic payout.")
    no_show_by = models.CharField(
        max_length=10,
        choices=(('student', 'Student'), ('teacher', 'Teacher')),
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(blank=True, null=True)

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        old_status = None
        if not is_new:
            try:
                old_status = Booking.objects.get(pk=self.pk).status
            except Booking.DoesNotExist:
                pass
        
        super().save(*args, **kwargs)
        
        if self.status == 'completed' or (old_status == 'completed' and self.status != 'completed'):
            teacher = self.teacher
            if self.status == 'completed' and old_status != 'completed':
                teacher.reputation_score = min(100, teacher.reputation_score + 10)
            teacher.lessons_completed = Booking.objects.filter(teacher=teacher, status='completed').count()
            teacher.students_count = Booking.objects.filter(teacher=teacher, status='completed').values('student').distinct().count()
            teacher.save()

    def __str__(self):
        return f"{self.student.username} -> {self.teacher.user.username} ({self.subject})"

    class Meta:
        verbose_name = "Booking"
        verbose_name_plural = "Bookings"
        ordering = ['-scheduled_date']


class Dispute(models.Model):
    """Disputes for lesson bookings"""
    STATUS_CHOICES = (
        ('open', 'Open'),
        ('in_review', 'In Review'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    )

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='dispute')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='disputes')
    title = models.CharField(max_length=255)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    resolution = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"Dispute: {self.title} - {self.status}"

    class Meta:
        verbose_name = "Dispute"
        verbose_name_plural = "Disputes"
        ordering = ['-created_at']


class Payment(models.Model):
    """Payment records for bookings"""
    PAYMENT_STATUS_CHOICES = PAYMENT_STATUS_CHOICES

    PAYMENT_METHOD_CHOICES = (
        ('card', 'Credit/Debit Card'),
        ('paypal', 'PayPal'),
        ('bank_transfer', 'Bank Transfer'),
        ('mock', 'Mock Checkout'),
    )

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='payment')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payments')
    teacher = models.ForeignKey('users.Teacher', on_delete=models.CASCADE, related_name='payments_received')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    commission = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Platform commission")
    teacher_earns = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    transaction_id = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"Payment {self.transaction_id} - {self.payment_status}"

    class Meta:
        verbose_name = "Payment"
        verbose_name_plural = "Payments"


class AuditLog(models.Model):
    """Audit trail of important admin actions"""
    admin = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='audit_logs')
    action = models.CharField(max_length=100)
    target = models.CharField(max_length=255)
    timestamp = models.DateTimeField(auto_now_add=True)
    details = models.TextField(blank=True, null=True)

    def __str__(self):
        admin_username = self.admin.username if self.admin else "System"
        return f"{self.timestamp.strftime('%Y-%m-%d %H:%M')} - {admin_username}: {self.action} on {self.target}"

    class Meta:
        verbose_name = "Audit Log"
        verbose_name_plural = "Audit Logs"
        ordering = ['-timestamp']
