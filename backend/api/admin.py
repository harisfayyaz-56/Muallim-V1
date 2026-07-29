from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html
from django.shortcuts import render
from django.core.mail import send_mail
import os
from users.models import UserProfile, Teacher, Student, TeacherAvailability, SubjectCategory
from reviews.models import Review
from bookings.models import Booking, Payment, Dispute, AuditLog
from chat.models import Thread, Message


# =====================
# Subject Category Admin
# =====================

@admin.register(SubjectCategory)
class SubjectCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'group', 'icon', 'is_active', 'created_at')
    list_filter = ('group', 'is_active', 'created_at')
    search_fields = ('name',)
    list_editable = ('group', 'icon', 'is_active')
    readonly_fields = ('created_at',)
    fieldsets = (
        (None, {'fields': ('name', 'group', 'icon', 'is_active')}),
        ('Timestamps', {'fields': ('created_at',), 'classes': ('collapse',)}),
    )


# =====================
# User Profile Admin
# =====================

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'user_type', 'phone', 'location', 'timezone', 'currency', 'email_verified', 'is_suspended', 'created_at')
    list_filter = ('user_type', 'timezone', 'email_verified', 'is_suspended', 'created_at')
    search_fields = ('user__username', 'user__email', 'phone')
    readonly_fields = ('created_at', 'updated_at', 'currency')
    fieldsets = (
        ('User', {'fields': ('user',)}),
        ('Profile Info', {'fields': ('user_type', 'bio', 'phone', 'location', 'profile_picture', 'email_verified', 'is_suspended')}),
        ('Preferences', {'fields': ('timezone', 'currency')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )

    def save_model(self, request, obj, form, change):
        # Sync UserProfile.is_suspended with User.is_active
        user = obj.user
        user.is_active = not obj.is_suspended
        user.save()
        super().save_model(request, obj, form, change)


# =====================
# Teacher Admin
# =====================

@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ('get_name', 'hourly_rate', 'experience_level', 'rating_display', 'status', 'is_verified', 'lessons_completed')
    list_filter = ('status', 'experience_level', 'is_verified', 'created_at')
    search_fields = ('user__username', 'user__email', 'subjects')
    readonly_fields = ('created_at', 'updated_at', 'rating', 'total_reviews', 'students_count', 'lessons_completed')
    actions = ['approve_teachers', 'reject_teachers']
    fieldsets = (
        ('User', {'fields': ('user',)}),
        ('Basic Info', {'fields': ('bio', 'qualifications', 'subjects', 'languages')}),
        ('Pricing', {'fields': ('hourly_rate',)}),
        ('Experience', {'fields': ('experience_level',)}),
        ('Verification & Status', {'fields': ('status', 'rejection_reason', 'is_verified', 'verification_date')}),
        ('Statistics', {'fields': ('rating', 'total_reviews', 'students_count', 'lessons_completed'), 'classes': ('collapse',)}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )

    def get_name(self, obj):
        return obj.user.get_full_name() or obj.user.username
    get_name.short_description = 'Teacher Name'

    def rating_display(self, obj):
        color = 'green' if obj.rating >= 4 else 'orange' if obj.rating >= 3 else 'red'
        return format_html(
            '<span style="color: {}; font-weight: bold;">★ {}/{}</span>',
            color, obj.rating, 5
        )
    rating_display.short_description = 'Rating'

    def save_model(self, request, obj, form, change):
        if change:
            # We are editing an existing teacher
            old_obj = Teacher.objects.get(pk=obj.pk)
            # If status changed
            if old_obj.status != obj.status:
                frontend_domain = os.environ.get('FRONTEND_DOMAIN', 'http://localhost:3000')
                
                if obj.status == 'approved':
                    obj.verification_date = timezone.now()
                    obj.is_verified = True
                    try:
                        teacher_name = obj.user.get_full_name() or obj.user.username
                        html_message = f"""
                        <html>
                            <body>
                                <h2>Congratulations! Your Teacher Profile is Approved</h2>
                                <p>Dear {teacher_name},</p>
                                <p>We're excited to let you know that your teacher profile has been approved and verified by our admin team.</p>
                                <p>You can now:</p>
                                <ul>
                                    <li>Appear in the teacher directory</li>
                                    <li>Accept student booking requests</li>
                                    <li>Start teaching on our platform</li>
                                </ul>
                                <p><a href="{frontend_domain}" style="padding: 10px 20px; background-color: #C8962A; color: white; text-decoration: none; border-radius: 5px;">Go to Dashboard</a></p>
                                <p>Best regards,<br>Muallim Team</p>
                            </body>
                        </html>
                        """
                        send_mail(
                            subject='Your Teacher Profile Has Been Approved',
                            message=f'Your teacher profile has been approved. Log in to your dashboard to get started.',
                            from_email=None,
                            recipient_list=[obj.user.email],
                            html_message=html_message,
                            fail_silently=True,
                        )
                    except Exception as e:
                        print(f"Error sending approval email: {str(e)}")
                elif obj.status == 'rejected':
                    obj.is_verified = False
                    reason = obj.rejection_reason or ""
                    try:
                        teacher_name = obj.user.get_full_name() or obj.user.username
                        html_message = f"""
                        <html>
                            <body>
                                <h2>Teacher Profile Review</h2>
                                <p>Dear {teacher_name},</p>
                                <p>Thank you for submitting your teacher profile for verification. After review by our admin team, we are unable to approve your profile at this time.</p>
                                <p><strong>Reason:</strong> {reason}</p>
                                <p>You can update your profile and resubmit for review. Please feel free to contact support if you have any questions.</p>
                                <p><a href="{frontend_domain}/teacher-settings" style="padding: 10px 20px; background-color: #C8962A; color: white; text-decoration: none; border-radius: 5px;">Update Profile</a></p>
                                <p>Best regards,<br>Muallim Team</p>
                            </body>
                        </html>
                        """
                        send_mail(
                            subject='Your Teacher Profile Review Status',
                            message=f'Your teacher profile review status. Reason: {reason}',
                            from_email=None,
                            recipient_list=[obj.user.email],
                            html_message=html_message,
                            fail_silently=True,
                        )
                    except Exception as e:
                        print(f"Error sending rejection email: {str(e)}")
                        
        super().save_model(request, obj, form, change)

    def approve_teachers(self, request, queryset):
        frontend_domain = os.environ.get('FRONTEND_DOMAIN', 'http://localhost:3000')
        count = 0
        for teacher in queryset:
            teacher.status = 'approved'
            teacher.verification_date = timezone.now()
            teacher.save()
            
            # Log action
            from bookings.models import AuditLog
            AuditLog.objects.create(
                admin=request.user,
                action='approve_teacher',
                target=f"Teacher Profile #{teacher.id} ({teacher.user.username})",
                details="Approved teacher's verification request via Admin Action."
            )
            
            # Send email
            try:
                teacher_name = teacher.user.get_full_name() or teacher.user.username
                html_message = f"""
                <html>
                    <body>
                        <h2>Congratulations! Your Teacher Profile is Approved</h2>
                        <p>Dear {teacher_name},</p>
                        <p>We're excited to let you know that your teacher profile has been approved and verified by our admin team.</p>
                        <p>You can now:</p>
                        <ul>
                            <li>Appear in the teacher directory</li>
                            <li>Accept student booking requests</li>
                            <li>Start teaching on our platform</li>
                        </ul>
                        <p><a href="{frontend_domain}" style="padding: 10px 20px; background-color: #C8962A; color: white; text-decoration: none; border-radius: 5px;">Go to Dashboard</a></p>
                        <p>Best regards,<br>Muallim Team</p>
                    </body>
                </html>
                """
                send_mail(
                    subject='Your Teacher Profile Has Been Approved',
                    message=f'Your teacher profile has been approved. Log in to your dashboard to get started.',
                    from_email=None,
                    recipient_list=[teacher.user.email],
                    html_message=html_message,
                    fail_silently=True,
                )
            except Exception as e:
                print(f"Error sending approval email: {str(e)}")
            count += 1
            
        self.message_user(request, f"Successfully approved {count} teacher(s) and sent confirmation emails.")
    approve_teachers.short_description = "Approve selected teachers (with email notification)"

    def reject_teachers(self, request, queryset):
        # Check if the user confirmed the rejection
        if 'post' in request.POST:
            reason = request.POST.get('rejection_reason', '')
            if not reason:
                self.message_user(request, "Rejection reason is required.", level='ERROR')
                return None
            
            frontend_domain = os.environ.get('FRONTEND_DOMAIN', 'http://localhost:3000')
            count = 0
            for teacher in queryset:
                teacher.status = 'rejected'
                teacher.rejection_reason = reason
                teacher.save()
                
                # Log action
                from bookings.models import AuditLog
                AuditLog.objects.create(
                    admin=request.user,
                    action='reject_teacher',
                    target=f"Teacher Profile #{teacher.id} ({teacher.user.username})",
                    details=f"Rejected teacher's verification request via Admin Action. Reason: {reason}"
                )
                
                # Send email
                try:
                    teacher_name = teacher.user.get_full_name() or teacher.user.username
                    html_message = f"""
                    <html>
                        <body>
                            <h2>Teacher Profile Review</h2>
                            <p>Dear {teacher_name},</p>
                            <p>Thank you for submitting your teacher profile for verification. After review by our admin team, we are unable to approve your profile at this time.</p>
                            <p><strong>Reason:</strong> {reason}</p>
                            <p>You can update your profile and resubmit for review. Please feel free to contact support if you have any questions.</p>
                            <p><a href="{frontend_domain}/teacher-settings" style="padding: 10px 20px; background-color: #C8962A; color: white; text-decoration: none; border-radius: 5px;">Update Profile</a></p>
                            <p>Best regards,<br>Muallim Team</p>
                        </body>
                    </html>
                    """
                    send_mail(
                        subject='Your Teacher Profile Review Status',
                        message=f'Your teacher profile review status. Reason: {reason}',
                        from_email=None,
                        recipient_list=[teacher.user.email],
                        html_message=html_message,
                        fail_silently=True,
                    )
                except Exception as e:
                    print(f"Error sending rejection email: {str(e)}")
                count += 1
                
            self.message_user(request, f"Successfully rejected {count} teacher(s) and sent notification emails.")
            return None
            
        # If not POST, render the intermediate page
        return render(request, 'admin/reject_reason.html', context={
            'queryset': queryset,
            'opts': self.model._meta,
            'action_checkbox_name': admin.helpers.ACTION_CHECKBOX_NAME,
        })
    reject_teachers.short_description = "Reject selected teachers (with email notification)"


# =====================
# Student Admin
# =====================

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('get_name', 'grade_level', 'created_at')
    list_filter = ('grade_level', 'created_at')
    search_fields = ('user__username', 'user__email', 'preferred_subjects')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ('User', {'fields': ('user',)}),
        ('Learning Info', {'fields': ('grade_level', 'learning_goals', 'preferred_subjects', 'languages')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )

    def get_name(self, obj):
        return obj.user.get_full_name() or obj.user.username
    get_name.short_description = 'Student Name'


# =====================
# Teacher Availability Admin
# =====================

@admin.register(TeacherAvailability)
class TeacherAvailabilityAdmin(admin.ModelAdmin):
    list_display = ('teacher', 'day_of_week', 'start_time', 'end_time', 'is_available')
    list_filter = ('day_of_week', 'is_available', 'teacher')
    search_fields = ('teacher__user__username',)
    fieldsets = (
        ('Teacher', {'fields': ('teacher',)}),
        ('Availability', {'fields': ('day_of_week', 'start_time', 'end_time', 'is_available')}),
    )


# =====================
# Booking Admin
# =====================

class BookingCategoryFilter(admin.SimpleListFilter):
    title = 'Booking Type'
    parameter_name = 'booking_category'

    def lookups(self, request, model_admin):
        return (
            ('upcoming', 'Upcoming Slots'),
            ('past', 'Past Slots'),
            ('rejected', 'Rejected Slots'),
            ('cancelled', 'Cancelled Slots'),
        )

    def queryset(self, request, queryset):
        now = timezone.now()
        if self.value() == 'upcoming':
            return queryset.filter(scheduled_date__gte=now).exclude(status__in=['cancelled', 'rejected'])
        if self.value() == 'past':
            return queryset.filter(scheduled_date__lt=now)
        if self.value() == 'rejected':
            return queryset.filter(status='rejected')
        if self.value() == 'cancelled':
            return queryset.filter(status='cancelled')
        return queryset


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('id', 'get_student', 'get_teacher', 'subject', 'status_badge', 'meeting_link_status', 'get_payment_status', 'scheduled_date', 'amount', 'force_cancel_button')
    list_filter = (BookingCategoryFilter, 'status', 'payment__payment_status', 'scheduled_date', 'created_at')
    search_fields = (
        'student__username', 'student__email', 'student__profile__phone',
        'teacher__user__username', 'teacher__user__email', 'teacher__user__profile__phone',
        'subject'
    )
    readonly_fields = ('created_at', 'updated_at', 'completed_at', 'student_contact', 'teacher_contact', 'meeting_link_status', 'chat_history_viewer')
    fieldsets = (
        ('Participants', {'fields': ('student', 'teacher')}),
        ('Contact Info', {'fields': ('student_contact', 'teacher_contact')}),
        ('Lesson Details', {'fields': ('subject', 'description', 'scheduled_date', 'duration_minutes')}),
        ('Meeting', {'fields': ('meeting_link', 'meeting_link_status')}),
        ('Booking Info', {'fields': ('status', 'amount', 'notes')}),
        ('Reminders', {'fields': ('reminder_24h_sent', 'reminder_1h_sent')}),
        ('Dispute Support', {'fields': ('chat_history_viewer',)}),
        ('Timestamps', {'fields': ('created_at', 'updated_at', 'completed_at'), 'classes': ('collapse',)}),
    )
    actions = ['retry_meeting_link_generation']

    def changelist_view(self, request, extra_context=None):
        from django.db.models import Sum
        from decimal import Decimal
        
        # Get filtered queryset based on admin search and filters
        cl = self.get_changelist_instance(request)
        queryset = cl.get_queryset(request)
        
        sessions_booked = queryset.count()
        sessions_completed = queryset.filter(status='completed').count()
        sessions_cancelled = queryset.filter(status='cancelled').count()
        
        cancellation_rate = 0.0
        if sessions_booked > 0:
            cancellation_rate = round((sessions_cancelled / sessions_booked) * 100.0, 2)
            
        # Get related payments for the filtered bookings
        booking_ids = queryset.values_list('id', flat=True)
        payments = Payment.objects.filter(booking_id__in=booking_ids)
        
        gross_volume = payments.exclude(payment_status__in=['failed', 'failed_mock']).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
        platform_revenue = payments.exclude(payment_status__in=['failed', 'failed_mock']).aggregate(total=Sum('commission'))['total'] or Decimal('0.00')
        paid_payouts = payments.filter(payment_status='released_mock').aggregate(total=Sum('teacher_earns'))['total'] or Decimal('0.00')
        pending_payouts = payments.filter(payment_status='holding_mock').aggregate(total=Sum('teacher_earns'))['total'] or Decimal('0.00')
        
        metrics_html = format_html(
            """
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 25px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
                <div style="background: #fff; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.05); border-left: 4px solid #C8962A;">
                    <div style="font-size: 11px; text-transform: uppercase; color: #888; font-weight: bold; margin-bottom: 5px;">Booked vs Completed</div>
                    <div style="font-size: 20px; font-weight: bold; color: #333;">{} <span style="font-size: 14px; font-weight: normal; color: #666;">booked</span> / {} <span style="font-size: 14px; font-weight: normal; color: #666;">completed</span></div>
                </div>
                <div style="background: #fff; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.05); border-left: 4px solid #f44336;">
                    <div style="font-size: 11px; text-transform: uppercase; color: #888; font-weight: bold; margin-bottom: 5px;">Cancellation Rate</div>
                    <div style="font-size: 20px; font-weight: bold; color: #333;">{}% <span style="font-size: 14px; font-weight: normal; color: #666;">({} cancelled)</span></div>
                </div>
                <div style="background: #fff; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.05); border-left: 4px solid #4CAF50;">
                    <div style="font-size: 11px; text-transform: uppercase; color: #888; font-weight: bold; margin-bottom: 5px;">Gross Volume</div>
                    <div style="font-size: 20px; font-weight: bold; color: #4CAF50;">{} AED</div>
                </div>
                <div style="background: #fff; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.05); border-left: 4px solid #2196F3;">
                    <div style="font-size: 11px; text-transform: uppercase; color: #888; font-weight: bold; margin-bottom: 5px;">Platform Revenue</div>
                    <div style="font-size: 20px; font-weight: bold; color: #2196F3;">{} AED</div>
                </div>
                <div style="background: #fff; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.05); border-left: 4px solid #9C27B0;">
                    <div style="font-size: 11px; text-transform: uppercase; color: #888; font-weight: bold; margin-bottom: 5px;">Payouts (Paid vs Pending)</div>
                    <div style="font-size: 20px; font-weight: bold; color: #333;">{} AED <span style="font-size: 12px; color: green; font-weight: normal;">paid</span> / {} AED <span style="font-size: 12px; color: orange; font-weight: normal;">pending</span></div>
                </div>
            </div>
            """,
            sessions_booked,
            sessions_completed,
            cancellation_rate,
            sessions_cancelled,
            float(round(gross_volume, 2)),
            float(round(platform_revenue, 2)),
            float(round(paid_payouts, 2)),
            float(round(pending_payouts, 2))
        )
        
        extra_context = extra_context or {}
        extra_context['metrics_html'] = metrics_html
        return super().changelist_view(request, extra_context=extra_context)

    def meeting_link_status(self, obj):
        if obj.tutoring_mode == 'in_person':
            return format_html('<span style="color: #666;">⚪ In-Person</span>')
        if obj.meeting_link:
            if "jit.si" in obj.meeting_link:
                return format_html('<span style="color: red; font-weight: bold;">🔴 Jitsi Fallback / Needs Retry</span>')
            return format_html('<span style="color: green; font-weight: bold;">🟢 Active (Google Meet)</span>')
        if obj.status == 'approved':
            return format_html('<span style="color: red; font-weight: bold;">🔴 Failed / Needs Retry</span>')
        return format_html('<span style="color: orange;">🟡 Pending Approval</span>')
    meeting_link_status.short_description = 'Meeting Link Status'

    def retry_meeting_link_generation(self, request, queryset):
        from bookings.utils import generate_meeting_link_for_booking
        from django.core.mail import send_mail
        from django.conf import settings
        from django.db.models import Q
        
        targets = queryset.filter(tutoring_mode='remote', status='approved').filter(
            Q(meeting_link__isnull=True) | Q(meeting_link='') | Q(meeting_link__icontains='jit.si')
        )
        
        success_count = 0
        fail_count = 0
        
        for booking in targets:
            meeting_link, success = generate_meeting_link_for_booking(booking)
            if success:
                booking.meeting_link = meeting_link
                booking.save()
                success_count += 1
                
                # Send success email to student and teacher
                student_email = booking.student.email
                teacher_email = booking.teacher.user.email
                student_name = booking.student.get_full_name() or booking.student.username
                teacher_name = booking.teacher.user.get_full_name() or booking.teacher.user.username
                date_str = booking.scheduled_date.strftime('%Y-%m-%d %H:%M UTC')
                
                subject = f"Muallim Booking Confirmed: {booking.subject}"
                html_message = f"""
                <html>
                    <body>
                        <h2>Your Muallim Session Meeting Link has been Generated!</h2>
                        <p>Hello,</p>
                        <p>The online meeting link for your upcoming tutoring session has been successfully generated.</p>
                        <h3>Session Details:</h3>
                        <ul>
                            <li><strong>Subject:</strong> {booking.subject}</li>
                            <li><strong>Teacher:</strong> {teacher_name}</li>
                            <li><strong>Student:</strong> {student_name}</li>
                            <li><strong>Scheduled Date & Time:</strong> {date_str}</li>
                            <li><strong>Duration:</strong> {booking.duration_minutes} minutes</li>
                            <li><strong>Meeting Link (Google Meet):</strong> <a href="{booking.meeting_link}">{booking.meeting_link}</a></li>
                        </ul>
                        <p>Click the link above at the scheduled time to join your session.</p>
                        <p>Best regards,<br/>The Muallim Team</p>
                    </body>
                </html>
                """
                text_message = f"Your Muallim session ({booking.subject}) on {date_str} has been confirmed. Join your Google Meet session here: {booking.meeting_link}"
                
                recipients = []
                if student_email:
                    recipients.append(student_email)
                if teacher_email:
                    recipients.append(teacher_email)
                    
                if recipients:
                    try:
                        send_mail(
                            subject=subject,
                            message=text_message,
                            from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@muallim.com'),
                            recipient_list=recipients,
                            html_message=html_message,
                            fail_silently=True
                        )
                    except Exception as mail_err:
                        print(f"[Retry Email] Failed to send email for booking {booking.id}: {mail_err}")
            else:
                fail_count += 1
                
        if success_count > 0:
            self.message_user(request, f"Successfully generated meeting links for {success_count} booking(s).", level='SUCCESS')
        if fail_count > 0:
            self.message_user(request, f"Failed to generate meeting links for {fail_count} booking(s). Check credentials/API limits.", level='ERROR')
        if success_count == 0 and fail_count == 0:
            self.message_user(request, "No approved remote bookings missing meeting links were selected.", level='WARNING')
            
    retry_meeting_link_generation.short_description = "Retry generating Google Meet link for selected bookings"

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'student',
            'student__profile',
            'teacher__user',
            'teacher__user__profile',
            'payment'
        )

    def get_student(self, obj):
        return obj.student.get_full_name() or obj.student.username
    get_student.short_description = 'Student'

    def get_teacher(self, obj):
        return obj.teacher.user.get_full_name() or obj.teacher.user.username
    get_teacher.short_description = 'Teacher'

    def status_badge(self, obj):
        colors = {
            'pending': 'orange',
            'confirmed': 'blue',
            'completed': 'green',
            'cancelled': 'red',
            'no_show': 'red',
        }
        return format_html(
            '<span style="padding: 3px 10px; background-color: {}; color: white; border-radius: 3px;">{}</span>',
            colors.get(obj.status, 'gray'), obj.get_status_display()
        )
    status_badge.short_description = 'Status'

    def get_payment_status(self, obj):
        payment = getattr(obj, 'payment', None)
        if not payment:
            return format_html('<span style="color: gray;">No Payment</span>')
        colors = {
            'pending': 'orange',
            'completed': 'green',
            'failed': 'red',
            'refunded': 'blue',
        }
        status = payment.payment_status
        return format_html(
            '<span style="padding: 3px 10px; background-color: {}; color: white; border-radius: 3px;">{}</span>',
            colors.get(status, 'gray'), payment.get_payment_status_display()
        )
    get_payment_status.short_description = 'Payment Status'

    def student_contact(self, obj):
        student_user = obj.student
        profile = getattr(student_user, 'profile', None)
        phone = profile.phone if profile else 'N/A'
        return format_html(
            '<strong>Email:</strong> {}<br/><strong>Phone:</strong> {}',
            student_user.email or 'N/A', phone or 'N/A'
        )
    student_contact.short_description = 'Student Contact Info'

    def teacher_contact(self, obj):
        teacher_user = obj.teacher.user
        profile = getattr(teacher_user, 'profile', None)
        phone = profile.phone if profile else 'N/A'
        return format_html(
            '<strong>Email:</strong> {}<br/><strong>Phone:</strong> {}',
            teacher_user.email or 'N/A', phone or 'N/A'
        )

    def chat_history_viewer(self, obj):
        from chat.models import Thread
        from django.utils.safestring import mark_safe
        
        is_disputed = obj.is_disputed or hasattr(obj, 'dispute')
        if not is_disputed:
            return "Chat history is restricted to disputed bookings only."
            
        thread = Thread.objects.filter(student=obj.student, teacher=obj.teacher.user).first()
        if not thread:
            return "No chat history found for this booking."
            
        messages = thread.messages.order_by('created_at')
        
        html = '<div style="max-height: 400px; overflow-y: auto; border: 1px solid #ccc; padding: 15px; background: #fafafa; border-radius: 8px; font-family: Arial, sans-serif;">'
        for msg in messages:
            is_student = msg.sender == obj.student
            align = "left" if is_student else "right"
            bg = "#e3f2fd" if is_student else "#f1f8e9"
            margin = "margin-right: auto;" if is_student else "margin-left: auto;"
            sender_name = msg.sender.get_full_name() or msg.sender.username
            
            html += f'<div style="text-align: {align}; margin-bottom: 10px;">'
            html += f'<div style="display: inline-block; padding: 8px 12px; background-color: {bg}; border-radius: 8px; border: 1px solid #ddd; text-align: left; max-width: 70%; {margin}">'
            html += f'<strong style="font-size: 11px; color: #555;">{sender_name}</strong>'
            html += f'<span style="font-size: 9px; color: #888; margin-left: 8px;">{msg.created_at.strftime("%Y-%m-%d %H:%M")}</span>'
            html += f'<p style="margin: 4px 0 0 0; font-size: 13px; color: #333; line-height: 1.4; white-space: pre-wrap;">{msg.content}</p>'
            html += '</div></div>'
        html += '</div>'
        return mark_safe(html)
    chat_history_viewer.short_description = "Chat History"

    def force_cancel_button(self, obj):
        from django.urls import reverse
        if obj.status == 'cancelled':
            return format_html('<span style="color: gray;">Cancelled</span>')
        if obj.status == 'completed':
            return format_html('<span style="color: #666; font-weight: bold;">Completed</span>')
        return format_html(
            '<a class="button" href="{}" style="background-color: #f44336; color: white; padding: 4px 8px; border-radius: 4px; text-decoration: none; font-weight: bold;">Force Cancel</a>',
            reverse('admin:booking-force-cancel', args=[obj.pk])
        )
    force_cancel_button.short_description = 'Force Cancel'

    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('<path:booking_id>/force-cancel/', self.admin_site.admin_view(self.force_cancel_view), name='booking-force-cancel'),
        ]
        return custom_urls + urls

    def force_cancel_view(self, request, booking_id):
        from django.shortcuts import get_object_or_404, redirect
        from django.contrib import messages
        from decimal import Decimal
        
        booking = get_object_or_404(Booking, pk=booking_id)
        
        if booking.status == 'completed':
            messages.error(request, f"Booking #{booking.id} is already completed and cannot be cancelled.")
            return redirect('admin:bookings_booking_changelist')
            
        if request.method == 'POST':
            reason = request.POST.get('reason', '')
            if not reason or not reason.strip():
                messages.error(request, "A reason for force-cancellation is required.")
                return render(request, 'admin/bookings/booking/force_cancel.html', {'booking': booking})
                
            booking.status = 'cancelled'
            booking.rejection_reason = f"Force-cancelled by Admin: {reason}"
            booking.meeting_link = ''
            booking.cancellation_fee = Decimal('0.00')
            booking.refund_amount = booking.amount
            booking.save()
            
            # Log action
            from bookings.models import AuditLog
            AuditLog.objects.create(
                admin=request.user,
                action='force_cancel_booking',
                target=f"Booking #{booking.id}",
                details=f"Force-cancelled booking via Admin Portal. Reason: {reason}"
            )
            
            if hasattr(booking, 'payment'):
                payment = booking.payment
                payment.payment_status = 'refunded_mock'
                payment.save()
                
            messages.success(request, f"Booking #{booking.id} has been force-cancelled successfully.")
            return redirect('admin:bookings_booking_changelist')
            
        return render(request, 'admin/bookings/booking/force_cancel.html', {'booking': booking})

    teacher_contact.short_description = 'Teacher Contact Info'


# =====================
# Review Admin
# =====================

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'get_student', 'get_teacher', 'rating_stars', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('student__username', 'teacher__user__username', 'title')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ('Booking', {'fields': ('booking',)}),
        ('Reviewer', {'fields': ('student',)}),
        ('Teacher', {'fields': ('teacher',)}),
        ('Review Content', {'fields': ('title', 'comment')}),
        ('Ratings', {'fields': ('rating', 'teaching_quality', 'communication', 'punctuality')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )

    def get_student(self, obj):
        return obj.student.get_full_name() or obj.student.username
    get_student.short_description = 'Reviewer'

    def get_teacher(self, obj):
        return obj.teacher.user.get_full_name() or obj.teacher.user.username
    get_teacher.short_description = 'Teacher Reviewed'

    def rating_stars(self, obj):
        return format_html('★ ' * obj.rating + '☆ ' * (5 - obj.rating))
    rating_stars.short_description = 'Rating'


# =====================
# Thread Admin
# =====================

@admin.register(Thread)
class ThreadAdmin(admin.ModelAdmin):
    list_display = ('id', 'student', 'teacher', 'created_at', 'updated_at')
    list_filter = ('created_at', 'updated_at')
    search_fields = ('student__username', 'teacher__username')

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        from django.db.models import Q
        from bookings.models import Booking, Dispute
        disputed_booking_ids = set(Booking.objects.filter(is_disputed=True).values_list('id', flat=True)) | set(Dispute.objects.values_list('booking_id', flat=True))
        pairs = Booking.objects.filter(id__in=disputed_booking_ids).values_list('student_id', 'teacher__user_id')
        if not pairs:
            return qs.none()
        q_filter = Q()
        for student_id, teacher_user_id in pairs:
            q_filter |= Q(student_id=student_id, teacher_id=teacher_user_id)
        return qs.filter(q_filter)


# =====================
# Message Admin
# =====================

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'get_sender', 'get_recipient', 'preview', 'is_read', 'created_at')
    list_filter = ('is_read', 'created_at')
    search_fields = ('sender__username', 'recipient__username', 'content')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ('Participants', {'fields': ('sender', 'recipient')}),
        ('Message', {'fields': ('content', 'is_read')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        from django.db.models import Q
        from bookings.models import Booking, Dispute
        disputed_booking_ids = set(Booking.objects.filter(is_disputed=True).values_list('id', flat=True)) | set(Dispute.objects.values_list('booking_id', flat=True))
        pairs = Booking.objects.filter(id__in=disputed_booking_ids).values_list('student_id', 'teacher__user_id')
        if not pairs:
            return qs.none()
        q_filter = Q()
        for student_id, teacher_user_id in pairs:
            q_filter |= Q(thread__student_id=student_id, thread__teacher_id=teacher_user_id)
        return qs.filter(q_filter)

    def get_sender(self, obj):
        return obj.sender.get_full_name() or obj.sender.username
    get_sender.short_description = 'From'

    def get_recipient(self, obj):
        return obj.recipient.get_full_name() or obj.recipient.username
    get_recipient.short_description = 'To'

    def preview(self, obj):
        return obj.content[:50] + '...' if len(obj.content) > 50 else obj.content
    preview.short_description = 'Message'


# =====================
# Payment Admin
# =====================

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'get_student', 'get_teacher', 'amount', 'payment_status_badge', 'created_at')
    list_filter = ('payment_status', 'payment_method', 'created_at')
    search_fields = ('transaction_id', 'student__username', 'teacher__user__username')
    readonly_fields = ('created_at', 'completed_at', 'transaction_id')
    fieldsets = (
        ('Booking', {'fields': ('booking',)}),
        ('Participants', {'fields': ('student', 'teacher')}),
        ('Payment Details', {'fields': ('amount', 'commission', 'teacher_earns', 'payment_method')}),
        ('Status', {'fields': ('payment_status', 'transaction_id')}),
        ('Timestamps', {'fields': ('created_at', 'completed_at'), 'classes': ('collapse',)}),
    )

    def get_student(self, obj):
        return obj.student.get_full_name() or obj.student.username
    get_student.short_description = 'Student'

    def get_teacher(self, obj):
        return obj.teacher.user.get_full_name() or obj.teacher.user.username
    get_teacher.short_description = 'Teacher'

    def payment_status_badge(self, obj):
        colors = {
            'pending': 'orange',
            'completed': 'green',
            'failed': 'red',
            'refunded': 'blue',
        }
        return format_html(
            '<span style="padding: 3px 10px; background-color: {}; color: white; border-radius: 3px;">{}</span>',
            colors.get(obj.payment_status, 'gray'), obj.get_payment_status_display()
        )
    payment_status_badge.short_description = 'Status'



# =====================
# Dispute Admin
# =====================

@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'get_student', 'status_badge', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('title', 'student__username', 'description')
    readonly_fields = ('created_at', 'resolved_at', 'chat_history_viewer')
    fieldsets = (
        ('Booking', {'fields': ('booking',)}),
        ('Dispute Info', {'fields': ('student', 'title', 'description')}),
        ('Resolution', {'fields': ('status', 'resolution')}),
        ('Dispute Support', {'fields': ('chat_history_viewer',)}),
        ('Timestamps', {'fields': ('created_at', 'resolved_at'), 'classes': ('collapse',)}),
    )

    def get_student(self, obj):
        return obj.student.get_full_name() or obj.student.username
    get_student.short_description = 'Student'

    def status_badge(self, obj):
        colors = {
            'open': 'orange',
            'in_review': 'blue',
            'resolved': 'green',
            'closed': 'gray',
        }
        return format_html(
            '<span style="padding: 3px 10px; background-color: {}; color: white; border-radius: 3px;">{}</span>',
            colors.get(obj.status, 'gray'), obj.get_status_display()
        )
    status_badge.short_description = 'Status'

    def chat_history_viewer(self, obj):
        from chat.models import Thread
        from django.utils.safestring import mark_safe
        
        # Dispute has OneToOne to Booking. Student is obj.booking.student, Teacher is obj.booking.teacher (Teacher profile)
        # So teacher user is obj.booking.teacher.user
        thread = Thread.objects.filter(student=obj.booking.student, teacher=obj.booking.teacher.user).first()
        if not thread:
            return "No chat history found for this dispute."
            
        messages = thread.messages.order_by('created_at')
        
        html = '<div style="max-height: 400px; overflow-y: auto; border: 1px solid #ccc; padding: 15px; background: #fafafa; border-radius: 8px; font-family: Arial, sans-serif;">'
        for msg in messages:
            is_student = msg.sender == obj.booking.student
            align = "left" if is_student else "right"
            bg = "#e3f2fd" if is_student else "#f1f8e9"
            margin = "margin-right: auto;" if is_student else "margin-left: auto;"
            sender_name = msg.sender.get_full_name() or msg.sender.username
            
            html += f'<div style="text-align: {align}; margin-bottom: 10px;">'
            html += f'<div style="display: inline-block; padding: 8px 12px; background-color: {bg}; border-radius: 8px; border: 1px solid #ddd; text-align: left; max-width: 70%; {margin}">'
            html += f'<strong style="font-size: 11px; color: #555;">{sender_name}</strong>'
            html += f'<span style="font-size: 9px; color: #888; margin-left: 8px;">{msg.created_at.strftime("%Y-%m-%d %H:%M")}</span>'
            html += f'<p style="margin: 4px 0 0 0; font-size: 13px; color: #333; line-height: 1.4; white-space: pre-wrap;">{msg.content}</p>'
            html += '</div></div>'
        html += '</div>'
        return mark_safe(html)
    chat_history_viewer.short_description = "Chat History"


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'admin', 'action', 'target', 'details')
    list_filter = ('action', 'timestamp')
    search_fields = ('admin__username', 'action', 'target', 'details')
    readonly_fields = ('timestamp', 'admin', 'action', 'target', 'details')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False



