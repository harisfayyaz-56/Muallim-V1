from django.core.management.base import BaseCommand
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
import datetime


class Command(BaseCommand):
    help = 'Expire pending bookings that the teacher has not accepted at least 12 hours before the session'

    def handle(self, *args, **options):
        from bookings.models import Booking

        now = timezone.now()
        # Cutoff: sessions starting within the next 12 hours (or already past)
        cutoff = now + datetime.timedelta(hours=12)

        # Pending bookings whose session starts within 12 hours from now
        expiring = Booking.objects.filter(
            status='pending',
            scheduled_date__lte=cutoff,
        )

        count = 0
        for booking in expiring:
            booking.status = 'expired'
            booking.save(update_fields=['status', 'updated_at'])
            self.stdout.write(
                f'[expire_pending_bookings] Expired booking #{booking.id} '
                f'({booking.subject}) — session was at {booking.scheduled_date}'
            )
            self._notify(booking, now)
            count += 1

        if count:
            self.stdout.write(self.style.SUCCESS(f'Expired {count} booking(s).'))

    def _notify(self, booking, now):
        """Send email notifications to both parties when a booking expires."""
        student = booking.student
        teacher = booking.teacher.user

        import zoneinfo
        student_tz_str = getattr(getattr(student, 'profile', None), 'timezone', 'Asia/Dubai') or 'Asia/Dubai'
        teacher_tz_str = getattr(getattr(teacher, 'profile', None), 'timezone', 'Asia/Dubai') or 'Asia/Dubai'

        student_tz = zoneinfo.ZoneInfo(student_tz_str)
        teacher_tz = zoneinfo.ZoneInfo(teacher_tz_str)

        student_time_str = booking.scheduled_date.astimezone(student_tz).strftime('%Y-%m-%d %I:%M %p') + f' ({student_tz_str})'
        teacher_time_str = booking.scheduled_date.astimezone(teacher_tz).strftime('%Y-%m-%d %I:%M %p') + f' ({teacher_tz_str})'

        from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@muallim.com')
        teacher_name = teacher.get_full_name() or teacher.username
        student_name = student.get_full_name() or student.username

        # ── Notify student ──────────────────────────────────────────────────
        if student.email:
            html = f"""
            <html><body>
                <h2>Booking Request Expired</h2>
                <p>Hello {student_name},</p>
                <p>Unfortunately, your booking request was not accepted by the teacher at least 12 hours before the session. It has been automatically <strong>expired</strong>.</p>
                <ul>
                    <li><strong>Subject:</strong> {booking.subject}</li>
                    <li><strong>Teacher:</strong> {teacher_name}</li>
                    <li><strong>Scheduled Time:</strong> {student_time_str}</li>
                </ul>
                <p>You may search for another available teacher and book a new session.</p>
                <p>Best regards,<br/>The Muallim Team</p>
            </body></html>
            """
            try:
                send_mail(
                    subject='Your Muallim booking request has expired',
                    message=f'Your booking for {booking.subject} with {teacher_name} at {student_time_str} was not accepted in time and has expired.',
                    from_email=from_email,
                    recipient_list=[student.email],
                    html_message=html,
                    fail_silently=True,
                )
            except Exception as e:
                self.stderr.write(f'Failed to send expiry email to student: {e}')

        # ── Notify teacher ───────────────────────────────────────────────────
        if teacher.email:
            html = f"""
            <html><body>
                <h2>Booking Request Expired</h2>
                <p>Hello {teacher_name},</p>
                <p>A pending booking request from a student was not accepted before the 12-hour deadline and has been automatically <strong>expired</strong>.</p>
                <ul>
                    <li><strong>Subject:</strong> {booking.subject}</li>
                    <li><strong>Student:</strong> {student_name}</li>
                    <li><strong>Scheduled Time:</strong> {teacher_time_str}</li>
                </ul>
                <p>Please make sure to review and accept or reject booking requests promptly to avoid expiry.</p>
                <p>Best regards,<br/>The Muallim Team</p>
            </body></html>
            """
            try:
                send_mail(
                    subject='A Muallim booking request from a student has expired',
                    message=f'A pending booking for {booking.subject} with student {student_name} at {teacher_time_str} expired because it was not accepted in time.',
                    from_email=from_email,
                    recipient_list=[teacher.email],
                    html_message=html,
                    fail_silently=True,
                )
            except Exception as e:
                self.stderr.write(f'Failed to send expiry email to teacher: {e}')
