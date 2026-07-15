import datetime
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
import zoneinfo
from bookings.models import Booking

class Command(BaseCommand):
    help = 'Send booking reminder emails 24h and 1h before session start'

    def handle(self, *args, **options):
        now = timezone.now()
        
        # Query all bookings in approved/confirmed status that are in the future
        active_bookings = Booking.objects.filter(
            status__in=['approved', 'confirmed'],
            scheduled_date__gt=now
        )

        for booking in active_bookings:
            time_until_start = booking.scheduled_date - now

            # Send 1h reminder when within the last hour before start
            if datetime.timedelta(0) < time_until_start <= datetime.timedelta(hours=1):
                if not booking.reminder_1h_sent:
                    self.send_reminder_email(booking, reminder_type='1h')
                    booking.reminder_1h_sent = True
                    booking.reminder_24h_sent = True  # Avoid sending 24h reminder later
                    booking.save(update_fields=['reminder_1h_sent', 'reminder_24h_sent'])

            # Send 24h reminder only when within the 24h window (23-24h before start)
            elif datetime.timedelta(hours=23) < time_until_start <= datetime.timedelta(hours=24):
                if not booking.reminder_24h_sent:
                    self.send_reminder_email(booking, reminder_type='24h')
                    booking.reminder_24h_sent = True
                    booking.save(update_fields=['reminder_24h_sent'])

    def send_reminder_email(self, booking, reminder_type):
        student = booking.student
        teacher = booking.teacher.user
        
        # Get user timezones, fallback to Asia/Dubai
        student_tz_str = getattr(getattr(student, 'profile', None), 'timezone', 'Asia/Dubai')
        teacher_tz_str = getattr(getattr(teacher, 'profile', None), 'timezone', 'Asia/Dubai')
        
        # Format the time for student
        student_tz = zoneinfo.ZoneInfo(student_tz_str)
        student_time = booking.scheduled_date.astimezone(student_tz)
        student_time_str = student_time.strftime('%Y-%m-%d %I:%M %p') + f" ({student_tz_str})"
        
        # Format the time for teacher
        teacher_tz = zoneinfo.ZoneInfo(teacher_tz_str)
        teacher_time = booking.scheduled_date.astimezone(teacher_tz)
        teacher_time_str = teacher_time.strftime('%Y-%m-%d %I:%M %p') + f" ({teacher_tz_str})"
        
        # Determine the meeting link
        meeting_link_html = ""
        meeting_link_text = ""
        if booking.tutoring_mode == 'remote' and booking.meeting_link:
            meeting_link_html = f'<p><strong>Meeting Link:</strong> <a href="{booking.meeting_link}">{booking.meeting_link}</a></p>'
            meeting_link_text = f"\nMeeting Link: {booking.meeting_link}"
        elif booking.tutoring_mode == 'in_person':
            meeting_link_html = f'<p><strong>Location:</strong> {booking.student_address or "Not Provided"}</p>'
            meeting_link_text = f"\nLocation: {booking.student_address or 'Not Provided'}"
        
        # Send to student
        student_subject = f"Reminder: Your Muallim session with {teacher.get_full_name() or teacher.username} starts in {reminder_type}!"
        student_html = f"""
        <html>
            <body>
                <h2>Session Reminder ({reminder_type} before start)</h2>
                <p>Hello {student.get_full_name() or student.username},</p>
                <p>This is a reminder that your session is starting soon.</p>
                <ul>
                    <li><strong>Subject:</strong> {booking.subject}</li>
                    <li><strong>Teacher:</strong> {teacher.get_full_name() or teacher.username}</li>
                    <li><strong>Scheduled Time:</strong> {student_time_str}</li>
                    <li><strong>Duration:</strong> {booking.duration_minutes} minutes</li>
                </ul>
                {meeting_link_html}
                <p>Best regards,<br/>The Muallim Team</p>
            </body>
        </html>
        """
        student_text = f"Hello,\nThis is a reminder that your Muallim session ({booking.subject}) with {teacher.get_full_name() or teacher.username} is starting in {reminder_type} on {student_time_str}.{meeting_link_text}"
        
        # Send to teacher
        teacher_subject = f"Reminder: Your Muallim session with {student.get_full_name() or student.username} starts in {reminder_type}!"
        teacher_html = f"""
        <html>
            <body>
                <h2>Session Reminder ({reminder_type} before start)</h2>
                <p>Hello {teacher.get_full_name() or teacher.username},</p>
                <p>This is a reminder that your session is starting soon.</p>
                <ul>
                    <li><strong>Subject:</strong> {booking.subject}</li>
                    <li><strong>Student:</strong> {student.get_full_name() or student.username}</li>
                    <li><strong>Scheduled Time:</strong> {teacher_time_str}</li>
                    <li><strong>Duration:</strong> {booking.duration_minutes} minutes</li>
                </ul>
                {meeting_link_html}
                <p>Best regards,<br/>The Muallim Team</p>
            </body>
        </html>
        """
        teacher_text = f"Hello,\nThis is a reminder that your Muallim session ({booking.subject}) with {student.get_full_name() or student.username} is starting in {reminder_type} on {teacher_time_str}.{meeting_link_text}"
        
        # Dispatch emails
        from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@muallim.com')
        if student.email:
            try:
                send_mail(student_subject, student_text, from_email, [student.email], html_message=student_html, fail_silently=True)
            except Exception as e:
                self.stderr.write(f"Failed to send student reminder: {e}")
                
        if teacher.email:
            try:
                send_mail(teacher_subject, teacher_text, from_email, [teacher.email], html_message=teacher_html, fail_silently=True)
            except Exception as e:
                self.stderr.write(f"Failed to send teacher reminder: {e}")
                
        self.stdout.write(f"Sent {reminder_type} reminder for Booking {booking.id} ({booking.subject})")
