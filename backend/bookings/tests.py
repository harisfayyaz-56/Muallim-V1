import zoneinfo
from datetime import datetime, time, date, timedelta
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from users.models import Teacher, UserProfile
from bookings.models import Booking, Payment
from users.models import TeacherAvailability

User = get_user_model()

class BookingWorkflowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.tz = zoneinfo.ZoneInfo('Asia/Dubai')

        # Create student user
        self.student_user = User.objects.create_user(
            username='student_test',
            email='student_test@example.com',
            password='password123',
            first_name='John',
            last_name='Doe'
        )
        self.student_profile = UserProfile.objects.create(
            user=self.student_user,
            user_type='student',
            email_verified=True,
            is_suspended=False,
            timezone='Asia/Dubai'
        )

        # Create teacher user
        self.teacher_user = User.objects.create_user(
            username='teacher_test',
            email='teacher_test@example.com',
            password='password123',
            first_name='Jane',
            last_name='Smith'
        )
        self.teacher_profile = UserProfile.objects.create(
            user=self.teacher_user,
            user_type='teacher',
            email_verified=True,
            is_suspended=False,
            timezone='Asia/Dubai'
        )
        self.teacher = Teacher.objects.create(
            user=self.teacher_user,
            hourly_rate=100.0,
            status='approved',
            session_duration='60',
            qualifications='Degree',
            experience_level='expert',
            subjects='Math',
            languages='English'
        )

        # Set up availability for Monday 09:00 - 17:00
        TeacherAvailability.objects.create(
            teacher=self.teacher,
            day_of_week='monday',
            start_time=time(9, 0),
            end_time=time(17, 0),
            is_available=True
        )

    def test_booking_creation_defaults_to_pending(self):
        self.client.force_authenticate(user=self.student_user)
        next_monday = datetime.now(self.tz) + timedelta(days=(0 - datetime.now(self.tz).weekday()) % 7)
        if next_monday.date() == datetime.now(self.tz).date():
            next_monday += timedelta(days=7)
        scheduled_date = datetime.combine(next_monday.date(), time(10, 0), tzinfo=self.tz).astimezone(zoneinfo.ZoneInfo('UTC'))

        data = {
            'teacher_id': self.teacher.id,
            'subject': 'Math Lesson',
            'scheduled_date': scheduled_date.isoformat(),
            'duration_minutes': 60,
            'amount': '100.00',
            'notes': 'Looking forward to it',
            'tutoring_mode': 'remote',
        }

        response = self.client.post('/api/bookings/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'pending')
        self.assertEqual(response.data['tutoring_mode'], 'remote')
        self.assertIsNone(response.data['meeting_link'])

    def test_booking_in_person_requires_address(self):
        self.client.force_authenticate(user=self.student_user)
        next_monday = datetime.now(self.tz) + timedelta(days=(0 - datetime.now(self.tz).weekday()) % 7)
        if next_monday.date() == datetime.now(self.tz).date():
            next_monday += timedelta(days=7)
        scheduled_date = datetime.combine(next_monday.date(), time(11, 0), tzinfo=self.tz).astimezone(zoneinfo.ZoneInfo('UTC'))

        data = {
            'teacher_id': self.teacher.id,
            'subject': 'Math Lesson',
            'scheduled_date': scheduled_date.isoformat(),
            'duration_minutes': 60,
            'amount': '100.00',
            'notes': 'Looking forward to it',
            'tutoring_mode': 'in_person',
        }

        # Attempt without student_address -> should fail
        response = self.client.post('/api/bookings/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('student_address', response.data)

        # Supply student_address -> should succeed
        data['student_address'] = '123 Test Street'
        response = self.client.post('/api/bookings/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['tutoring_mode'], 'in_person')
        self.assertEqual(response.data['student_address'], '123 Test Street')
        self.assertIsNone(response.data['meeting_link'])

    def test_approve_reject_endpoints(self):
        # Create a booking
        next_monday = datetime.now(self.tz) + timedelta(days=(0 - datetime.now(self.tz).weekday()) % 7)
        if next_monday.date() == datetime.now(self.tz).date():
            next_monday += timedelta(days=7)
        scheduled_date = datetime.combine(next_monday.date(), time(12, 0), tzinfo=self.tz).astimezone(zoneinfo.ZoneInfo('UTC'))

        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=scheduled_date,
            duration_minutes=60,
            amount=100.00,
            status='pending',
            tutoring_mode='remote',
            notes='Test note'
        )
        payment = Payment.objects.create(
            booking=booking,
            student=self.student_user,
            teacher=self.teacher,
            amount=100.00,
            commission=12.00,
            teacher_earns=88.00,
            payment_method='mock',
            payment_status='holding_mock',
            transaction_id='tx_123'
        )

        # Authenticate as a different user -> should fail
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/approve/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Authenticate as teacher -> approve should succeed
        self.client.force_authenticate(user=self.teacher_user)
        response = self.client.post(f'/api/bookings/{booking.id}/approve/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        booking.refresh_from_db()
        self.assertEqual(booking.status, 'approved')

        # Approve again -> should fail
        response = self.client.post(f'/api/bookings/{booking.id}/approve/')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Test Reject workflow
        booking2 = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson 2',
            scheduled_date=scheduled_date + timedelta(hours=2),
            duration_minutes=60,
            amount=100.00,
            status='pending',
            tutoring_mode='remote',
            notes='Test note'
        )
        payment2 = Payment.objects.create(
            booking=booking2,
            student=self.student_user,
            teacher=self.teacher,
            amount=100.00,
            commission=12.00,
            teacher_earns=88.00,
            payment_method='mock',
            payment_status='holding_mock',
            transaction_id='tx_124'
        )

        response = self.client.post(f'/api/bookings/{booking2.id}/reject/', {'reason': 'Schedule conflict'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        booking2.refresh_from_db()
        payment2.refresh_from_db()
        self.assertEqual(booking2.status, 'rejected')
        self.assertEqual(booking2.rejection_reason, 'Schedule conflict')
        self.assertEqual(response.data['rejection_reason'], 'Schedule conflict')
        self.assertEqual(payment2.payment_status, 'refunded_mock')

    def test_availability_released_on_rejection(self):
        next_monday = datetime.now(self.tz) + timedelta(days=(0 - datetime.now(self.tz).weekday()) % 7)
        if next_monday.date() == datetime.now(self.tz).date():
            next_monday += timedelta(days=7)
        scheduled_date = datetime.combine(next_monday.date(), time(14, 0), tzinfo=self.tz).astimezone(zoneinfo.ZoneInfo('UTC'))

        # 1. Create a booking at 14:00 (10:00 UTC)
        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=scheduled_date,
            duration_minutes=60,
            amount=100.00,
            status='pending',
            tutoring_mode='remote',
            notes='Test note'
        )

        # 2. Check slots via API for that day -> 14:00 should not be available
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get(f'/api/teacher/{self.teacher.id}/slots/?date={scheduled_date.astimezone(self.tz).date().isoformat()}&duration=60')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        available_slots = [slot['time'] for slot in response.data['slots'] if slot['available']]
        self.assertNotIn('14:00', available_slots)

        # 3. Reject booking
        self.client.force_authenticate(user=self.teacher_user)
        self.client.post(f'/api/bookings/{booking.id}/reject/')

        # 4. Check slots via API again -> 14:00 should be available now!
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get(f'/api/teacher/{self.teacher.id}/slots/?date={scheduled_date.astimezone(self.tz).date().isoformat()}&duration=60')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        available_slots = [slot['time'] for slot in response.data['slots'] if slot['available']]
        self.assertIn('14:00', available_slots)

    def test_session_start_end_workflow(self):
        from decimal import Decimal
        # Create a booking (set scheduled_date to now so it passes the timing check)
        from django.utils import timezone
        scheduled_date = timezone.now()

        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=scheduled_date,
            duration_minutes=60,
            amount=100.00,
            status='approved',
            tutoring_mode='remote',
        )
        payment = Payment.objects.create(
            booking=booking,
            student=self.student_user,
            teacher=self.teacher,
            amount=100.00,
            commission=12.00,
            teacher_earns=88.00,
            payment_method='mock',
            payment_status='holding_mock',
            transaction_id='tx_session'
        )

        # 1. Student clicks start session
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/start_session/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        booking.refresh_from_db()
        self.assertIsNotNone(booking.session_start_student)
        self.assertIsNone(booking.session_start_tutor)
        self.assertIsNone(booking.session_started_at)

        # 2. Teacher clicks start session -> should set session_started_at
        self.client.force_authenticate(user=self.teacher_user)
        response = self.client.post(f'/api/bookings/{booking.id}/start_session/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        booking.refresh_from_db()
        self.assertIsNotNone(booking.session_start_tutor)
        self.assertIsNotNone(booking.session_started_at)
        self.assertEqual(booking.status, 'confirmed')

        # 3. Student clicks end session
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/end_session/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        booking.refresh_from_db()
        self.assertIsNotNone(booking.session_end_student)
        self.assertIsNone(booking.session_end_tutor)
        self.assertIsNone(booking.session_ended_at)

        # Force started_at to be exactly 70 minutes ago to test overtime calculation
        from django.utils import timezone
        booking.session_started_at = timezone.now() - timedelta(minutes=70)
        booking.save()

        # 4. Teacher clicks end session -> should set session_ended_at, complete booking, compute extra
        self.client.force_authenticate(user=self.teacher_user)
        response = self.client.post(f'/api/bookings/{booking.id}/end_session/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        booking.refresh_from_db()
        payment.refresh_from_db()
        
        self.assertIsNotNone(booking.session_ended_at)
        self.assertEqual(booking.status, 'completed')
        self.assertEqual(payment.payment_status, 'released_mock')
        
        # Calculated extra amount:
        # rate_per_min = 100.00 / 60 = 1.6666...
        # overtime = 10 mins
        # extra = 16.67 AED
        self.assertEqual(booking.extra_amount, Decimal('16.67'))
        self.assertEqual(booking.extra_payment_status, 'pending')

        # 5. Pay extra fee
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/pay_extra/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        booking.refresh_from_db()
        self.assertEqual(booking.extra_payment_status, 'completed')

    def test_cancel_booking_workflow(self):
        # Determine a future time
        future_time = datetime.now(self.tz) + timedelta(hours=3)
        future_hour = future_time.hour
        if future_hour >= 22 or future_hour < 2:
            # Shift to next day mid-day to keep simple
            future_time = future_time + timedelta(days=1)
            future_time = future_time.replace(hour=12, minute=0, second=0, microsecond=0)
            future_hour = 12

        start_hour = future_hour - 1
        end_hour = future_hour + 2
        today_weekday = future_time.strftime('%A').lower()

        TeacherAvailability.objects.filter(teacher=self.teacher, day_of_week=today_weekday).delete()
        TeacherAvailability.objects.create(
            teacher=self.teacher,
            day_of_week=today_weekday,
            start_time=time(start_hour, 0),
            end_time=time(end_hour, 0),
            is_available=True
        )

        time_str = f"{future_hour:02d}:00"
        scheduled_date = datetime.combine(future_time.date(), time(future_hour, 0), tzinfo=self.tz).astimezone(zoneinfo.ZoneInfo('UTC'))

        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=scheduled_date,
            duration_minutes=60,
            amount=100.00,
            status='pending',
            tutoring_mode='remote',
            notes='Test note'
        )
        payment = Payment.objects.create(
            booking=booking,
            student=self.student_user,
            teacher=self.teacher,
            amount=100.00,
            commission=12.00,
            teacher_earns=88.00,
            payment_method='mock',
            payment_status='holding_mock',
            transaction_id='tx_cancel_1'
        )

        # 1. Non-related user tries to cancel -> 403 Forbidden
        other_user = User.objects.create_user(username='other_student', email='other@example.com', password='password123')
        self.client.force_authenticate(user=other_user)
        response = self.client.post(f'/api/bookings/{booking.id}/cancel/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        # 2. Student cancels the booking -> 200 OK, status is cancelled, payment is released_mock (partial fee to teacher)
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/cancel/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        booking.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(booking.status, 'cancelled')
        self.assertEqual(payment.payment_status, 'released_mock')
        self.assertEqual(float(booking.cancellation_fee), 25.00)
        self.assertEqual(float(booking.refund_amount), 75.00)

        # 3. Check slots via API -> time_str should be available
        response = self.client.get(f'/api/teacher/{self.teacher.id}/slots/?date={scheduled_date.astimezone(self.tz).date().isoformat()}&duration=60')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        available_slots = [slot['time'] for slot in response.data['slots'] if slot['available']]
        self.assertIn(time_str, available_slots)

        # 4. Teacher cancels a booking -> 200 OK, 0 penalty, full refund
        booking_t = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=scheduled_date,
            duration_minutes=60,
            amount=100.00,
            status='pending',
            tutoring_mode='remote',
            notes='Test note'
        )
        self.client.force_authenticate(user=self.teacher.user)
        response = self.client.post(f'/api/bookings/{booking_t.id}/cancel/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        booking_t.refresh_from_db()
        self.assertEqual(booking_t.status, 'cancelled')
        self.assertEqual(float(booking_t.cancellation_fee), 0.00)
        self.assertEqual(float(booking_t.refund_amount), 100.00)

        # 5. Try to cancel a completed booking -> 400 Bad Request
        booking.status = 'completed'
        booking.save()
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/cancel/')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


from django.core.management import call_command
from django.core import mail
from django.utils import timezone

class BookingReminderTests(TestCase):
    def setUp(self):
        self.tz = zoneinfo.ZoneInfo('Asia/Dubai')
        
        # Create student and teacher users
        self.student_user = User.objects.create_user(
            username='rem_student', email='student@test.com', password='password123'
        )
        self.teacher_user = User.objects.create_user(
            username='rem_teacher', email='teacher@test.com', password='password123'
        )
        
        # Setup timezones on profiles
        self.student_profile = UserProfile.objects.create(
            user=self.student_user, user_type='student', timezone='US/Eastern'
        )
        self.teacher_profile = UserProfile.objects.create(
            user=self.teacher_user, user_type='teacher', timezone='Asia/Karachi'
        )
        
        # Create Teacher
        self.teacher = Teacher.objects.create(
            user=self.teacher_user,
            hourly_rate=50.00,
            experience_level='expert',
            subjects='Math',
            languages='English',
            status='approved'
        )

    def test_reminder_trigger_24h(self):
        # 1. Create a booking scheduled 5 hours in the future
        # (should receive 1h reminder on next test, but 24h is skipped/marked done here)
        now = timezone.now()
        booking_5h = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Session 5h',
            scheduled_date=now + timedelta(hours=5),
            amount=50.00,
            status='approved',
            tutoring_mode='remote',
            meeting_link='https://meet.google.com/abc-defg-hij',
            reminder_24h_sent=True
        )
        
        # 2. Create a booking scheduled 23 hours in the future
        # (should receive 24h reminder)
        booking_23h = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Session 23h',
            scheduled_date=now + timedelta(hours=23, minutes=30),
            amount=50.00,
            status='approved',
            tutoring_mode='remote',
            meeting_link='https://meet.google.com/abc-defg-hij'
        )
        
        # 3. Create a booking scheduled 36 hours in the future
        # (should not receive any reminders yet)
        booking_36h = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Session 36h',
            scheduled_date=now + timedelta(hours=36),
            amount=50.00,
            status='approved',
            tutoring_mode='remote',
            meeting_link='https://meet.google.com/abc-defg-hij'
        )
        
        # 4. Create a cancelled booking scheduled 22 hours in the future
        # (should NOT receive any reminders)
        booking_cancel = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Session Cancelled',
            scheduled_date=now + timedelta(hours=22),
            amount=50.00,
            status='cancelled',
            tutoring_mode='remote',
            meeting_link='https://meet.google.com/abc-defg-hij'
        )
        
        # Clear outbox
        mail.outbox = []
        
        # Run command
        call_command('send_booking_reminders')
        
        # Check reminder status
        booking_5h.refresh_from_db()
        booking_23h.refresh_from_db()
        booking_36h.refresh_from_db()
        booking_cancel.refresh_from_db()
        
        # booking_5h (5 hours from now) should have reminder_24h_sent=True (skipped) and reminder_1h_sent=False
        self.assertTrue(booking_5h.reminder_24h_sent)
        self.assertFalse(booking_5h.reminder_1h_sent)
        
        # booking_23h (23 hours from now) should have reminder_24h_sent=True and reminder_1h_sent=False
        self.assertTrue(booking_23h.reminder_24h_sent)
        self.assertFalse(booking_23h.reminder_1h_sent)
        
        # booking_36h should have both False
        self.assertFalse(booking_36h.reminder_24h_sent)
        self.assertFalse(booking_36h.reminder_1h_sent)
        
        # booking_cancel should have both False
        self.assertFalse(booking_cancel.reminder_24h_sent)
        self.assertFalse(booking_cancel.reminder_1h_sent)
        
        # Verify 2 emails sent for booking_23h (1 to student, 1 to teacher)
        self.assertEqual(len(mail.outbox), 2)
        
        # Verify timezone conversion in email content
        # Student email in US/Eastern
        student_email = [m for m in mail.outbox if m.to == ['student@test.com']][0]
        # Teacher email in Asia/Karachi
        teacher_email = [m for m in mail.outbox if m.to == ['teacher@test.com']][0]
        
        self.assertIn('US/Eastern', student_email.body)
        self.assertIn('Asia/Karachi', teacher_email.body)
        self.assertIn('https://meet.google.com/abc-defg-hij', student_email.body)
        
        # 5. Run command again (idempotency check)
        mail.outbox = []
        call_command('send_booking_reminders')
        self.assertEqual(len(mail.outbox), 0)

    def test_reminder_trigger_1h(self):
        now = timezone.now()
        # Create a booking scheduled 30 minutes in the future (should receive 1h reminder)
        booking_30m = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Session 30m',
            scheduled_date=now + timedelta(minutes=30),
            amount=50.00,
            status='approved',
            tutoring_mode='remote',
            meeting_link='https://meet.google.com/abc-defg-hij'
        )
        
        mail.outbox = []
        call_command('send_booking_reminders')
        
        booking_30m.refresh_from_db()
        self.assertTrue(booking_30m.reminder_1h_sent)
        self.assertTrue(booking_30m.reminder_24h_sent)
        
        # 2 emails sent (1 to student, 1 to teacher)
        self.assertEqual(len(mail.outbox), 2)


class CancellationAndNoShowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.tz = zoneinfo.ZoneInfo('Asia/Dubai')

        # Create student user
        self.student_user = User.objects.create_user(
            username='student_cancel',
            email='student_cancel@example.com',
            password='password123'
        )
        self.student_profile = UserProfile.objects.create(
            user=self.student_user,
            user_type='student',
            email_verified=True,
            timezone='Asia/Dubai'
        )

        # Create teacher user
        self.teacher_user = User.objects.create_user(
            username='teacher_cancel',
            email='teacher_cancel@example.com',
            password='password123'
        )
        self.teacher_profile = UserProfile.objects.create(
            user=self.teacher_user,
            user_type='teacher',
            email_verified=True,
            timezone='Asia/Dubai'
        )
        self.teacher = Teacher.objects.create(
            user=self.teacher_user,
            hourly_rate=100.0,
            status='approved',
            session_duration='60',
            qualifications='Degree',
            experience_level='expert',
            subjects='Math',
            languages='English',
            reputation_score=100
        )

    def test_cancel_before_24h_full_refund(self):
        # Scheduled date is 30 hours in the future
        scheduled_date = timezone.now() + timedelta(hours=30)
        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=scheduled_date,
            duration_minutes=60,
            amount=100.00,
            status='approved',
            tutoring_mode='remote'
        )
        payment = Payment.objects.create(
            booking=booking,
            student=self.student_user,
            teacher=self.teacher,
            amount=100.00,
            commission=12.00,
            teacher_earns=88.00,
            payment_method='mock',
            payment_status='holding_mock',
            transaction_id='tx_cancel_30h'
        )

        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/cancel/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        booking.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(booking.status, 'cancelled')
        self.assertEqual(float(booking.cancellation_fee), 0.00)
        self.assertEqual(float(booking.refund_amount), 100.00)
        self.assertEqual(payment.payment_status, 'refunded_mock')

    def test_cancel_within_24h_partial_refund(self):
        # Scheduled date is 5 hours in the future
        scheduled_date = timezone.now() + timedelta(hours=5)
        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=scheduled_date,
            duration_minutes=60,
            amount=100.00,
            status='approved',
            tutoring_mode='remote'
        )
        payment = Payment.objects.create(
            booking=booking,
            student=self.student_user,
            teacher=self.teacher,
            amount=100.00,
            commission=12.00,
            teacher_earns=88.00,
            payment_method='mock',
            payment_status='holding_mock',
            transaction_id='tx_cancel_5h'
        )

        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/cancel/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        booking.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(booking.status, 'cancelled')
        self.assertEqual(float(booking.cancellation_fee), 25.00)
        self.assertEqual(float(booking.refund_amount), 75.00)
        self.assertEqual(payment.payment_status, 'released_mock')
        self.assertEqual(float(payment.amount), 25.00)

    def test_report_teacher_no_show_refunds_and_penalizes(self):
        scheduled_date = timezone.now() - timedelta(hours=1)
        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=scheduled_date,
            duration_minutes=60,
            amount=100.00,
            status='approved',
            tutoring_mode='remote'
        )
        payment = Payment.objects.create(
            booking=booking,
            student=self.student_user,
            teacher=self.teacher,
            amount=100.00,
            commission=12.00,
            teacher_earns=88.00,
            payment_method='mock',
            payment_status='holding_mock',
            transaction_id='tx_noshow_teacher'
        )

        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/report_teacher_no_show/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        booking.refresh_from_db()
        payment.refresh_from_db()
        self.teacher.refresh_from_db()
        
        self.assertEqual(booking.status, 'no_show')
        self.assertEqual(booking.no_show_by, 'teacher')
        self.assertEqual(float(booking.refund_amount), 100.00)
        self.assertEqual(float(booking.cancellation_fee), 0.00)
        self.assertEqual(payment.payment_status, 'refunded_mock')
        self.assertEqual(self.teacher.reputation_score, 85) # 100 - 15 = 85

    def test_report_student_no_show_releases_payout(self):
        scheduled_date = timezone.now() - timedelta(hours=1)
        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=scheduled_date,
            duration_minutes=60,
            amount=100.00,
            status='approved',
            tutoring_mode='remote'
        )
        payment = Payment.objects.create(
            booking=booking,
            student=self.student_user,
            teacher=self.teacher,
            amount=100.00,
            commission=12.00,
            teacher_earns=88.00,
            payment_method='mock',
            payment_status='holding_mock',
            transaction_id='tx_noshow_student'
        )

        self.client.force_authenticate(user=self.teacher_user)
        response = self.client.post(f'/api/bookings/{booking.id}/report_student_no_show/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        booking.refresh_from_db()
        payment.refresh_from_db()
        
        self.assertEqual(booking.status, 'no_show')
        self.assertEqual(booking.no_show_by, 'student')
        self.assertEqual(float(booking.cancellation_fee), 100.00)
        self.assertEqual(float(booking.refund_amount), 0.00)
        self.assertEqual(payment.payment_status, 'released_mock')

    def test_admin_can_override_student_no_show(self):
        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=timezone.now(),
            duration_minutes=60,
            amount=100.00,
            status='no_show',
            no_show_by='student',
            cancellation_fee=100.00,
            refund_amount=0.00
        )
        payment = Payment.objects.create(
            booking=booking,
            student=self.student_user,
            teacher=self.teacher,
            amount=100.00,
            commission=12.00,
            teacher_earns=88.00,
            payment_method='mock',
            payment_status='released_mock',
            transaction_id='tx_noshow_override'
        )

        # Create admin user
        admin_user = User.objects.create_superuser(
            username='admin_test',
            email='admin@example.com',
            password='password123'
        )
        self.client.force_authenticate(user=admin_user)
        response = self.client.post(f'/api/bookings/{booking.id}/admin_override_no_show/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        booking.refresh_from_db()
        payment.refresh_from_db()
        
        self.assertEqual(float(booking.refund_amount), 100.00)
        self.assertEqual(float(booking.cancellation_fee), 0.00)
        self.assertEqual(payment.payment_status, 'refunded_mock')

    def test_disputed_booking_blocks_completion(self):
        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=timezone.now(),
            duration_minutes=60,
            amount=100.00,
            status='approved',
            tutoring_mode='remote',
            is_disputed=True
        )

        self.client.force_authenticate(user=self.teacher_user)
        response = self.client.post(f'/api/bookings/{booking.id}/complete/')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('disputed', response.data['detail'])

    def test_dashboard_metrics(self):
        # Create completed booking
        booking_c = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=timezone.now() - timedelta(hours=2),
            duration_minutes=60,
            amount=100.00,
            status='completed',
            completed_at=timezone.now(),
            tutoring_mode='remote'
        )
        # Create pending booking
        booking_p = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Science Lesson',
            scheduled_date=timezone.now() + timedelta(hours=2),
            duration_minutes=90,
            amount=150.00,
            status='pending',
            tutoring_mode='remote'
        )

        # Check student metrics
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get('/api/bookings/student_metrics/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['completed_sessions'], 1)
        self.assertEqual(response.data['hours_learned'], 1.0)
        self.assertEqual(response.data['subjects_studied'], 2)  # Math and Science

        # Check teacher metrics
        self.client.force_authenticate(user=self.teacher_user)
        response = self.client.get('/api/bookings/teacher_metrics/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['lessons_completed'], 1)
        self.assertEqual(response.data['upcoming_sessions'], 1)
        self.assertEqual(float(response.data['total_earnings']), 88.0)  # 100 * 0.88
        self.assertEqual(float(response.data['monthly_earnings']), 88.0)

    def test_reputation_score_on_complete_and_no_show(self):
        # Initial score is 100
        self.assertEqual(self.teacher.reputation_score, 100)

        # 1. Deduct 15 for teacher no-show
        from django.utils import timezone
        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=timezone.now() - timedelta(hours=1),
            duration_minutes=60,
            amount=100.00,
            status='approved',
            tutoring_mode='remote'
        )
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/report_teacher_no_show/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.teacher.refresh_from_db()
        self.assertEqual(self.teacher.reputation_score, 85)

        # 2. Complete a session to add 10 (85 + 10 = 95)
        booking2 = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=timezone.now() - timedelta(hours=1),
            duration_minutes=60,
            amount=100.00,
            status='approved',
            tutoring_mode='remote'
        )
        booking2.status = 'completed'
        booking2.save()
        self.teacher.refresh_from_db()
        self.assertEqual(self.teacher.reputation_score, 95)

        # 3. Complete another session to add 10 (95 + 10 = 105 -> capped at 100)
        booking3 = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=timezone.now() - timedelta(hours=1),
            duration_minutes=60,
            amount=100.00,
            status='approved',
            tutoring_mode='remote'
        )
        booking3.status = 'completed'
        booking3.save()
        self.teacher.refresh_from_db()
        self.assertEqual(self.teacher.reputation_score, 100)

    def test_admin_metrics(self):
        # Create an admin user
        admin_user = User.objects.create_superuser(
            username='admin_test',
            email='admin_test@example.com',
            password='password123'
        )
        
        from django.utils import timezone
        
        # 1. Create a completed booking and associated payment
        booking_c = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Lesson',
            scheduled_date=timezone.now() - timedelta(days=1),
            duration_minutes=60,
            amount=100.00,
            status='completed',
            completed_at=timezone.now() - timedelta(days=1),
            tutoring_mode='remote'
        )
        Payment.objects.create(
            booking=booking_c,
            student=self.student_user,
            teacher=self.teacher,
            amount=100.00,
            commission=12.00,
            teacher_earns=88.00,
            payment_method='mock',
            payment_status='released_mock',
            transaction_id='tx_c1'
        )
        
        # 2. Create a cancelled booking with fee
        booking_can = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Science Lesson',
            scheduled_date=timezone.now() - timedelta(days=2),
            duration_minutes=60,
            amount=100.00,
            status='cancelled',
            cancellation_fee=25.00,
            refund_amount=75.00,
            tutoring_mode='remote'
        )
        Payment.objects.create(
            booking=booking_can,
            student=self.student_user,
            teacher=self.teacher,
            amount=25.00,
            commission=3.00,
            teacher_earns=22.00,
            payment_method='mock',
            payment_status='released_mock',
            transaction_id='tx_can1'
        )

        # 3. Create a pending booking in escrow
        booking_p = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='English Lesson',
            scheduled_date=timezone.now() + timedelta(days=1),
            duration_minutes=60,
            amount=120.00,
            status='pending',
            tutoring_mode='remote'
        )
        Payment.objects.create(
            booking=booking_p,
            student=self.student_user,
            teacher=self.teacher,
            amount=120.00,
            commission=14.40,
            teacher_earns=105.60,
            payment_method='mock',
            payment_status='holding_mock',
            transaction_id='tx_p1'
        )

        # Non-admin request should fail
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get('/api/bookings/admin_metrics/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Admin request should succeed
        self.client.force_authenticate(user=admin_user)
        response = self.client.get('/api/bookings/admin_metrics/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        self.assertEqual(response.data['sessions_booked'], 3)
        self.assertEqual(response.data['sessions_completed'], 1)
        self.assertEqual(response.data['sessions_cancelled'], 1)
        self.assertEqual(response.data['cancellation_rate'], 33.33)
        # Gross volume = sum of payment amounts (100.00 + 25.00 + 120.00 = 245.00)
        self.assertEqual(response.data['gross_volume'], 245.00)
        # Platform revenue = commissions (12.00 + 3.00 + 14.40 = 29.40)
        self.assertEqual(response.data['platform_revenue'], 29.40)
        # Paid payouts = released_mock (88.00 + 22.00 = 110.00)
        self.assertEqual(response.data['paid_payouts'], 110.00)
        # Pending payouts = holding_mock (105.60)
        self.assertEqual(response.data['pending_payouts'], 105.60)

        # Check date range filtering
        start_date = (timezone.now() - timedelta(days=1, hours=12)).isoformat()
        end_date = (timezone.now() + timedelta(days=2)).isoformat()
        response_range = self.client.get('/api/bookings/admin_metrics/', {
            'start_date': start_date,
            'end_date': end_date
        })
        # Should exclude booking_can (which was 2 days ago)
        self.assertEqual(response_range.data['sessions_booked'], 2)

    def test_admin_force_cancel(self):
        admin_user = User.objects.create_superuser(
            username='admin_cancel_test',
            email='admin_cancel_test@example.com',
            password='password123'
        )
        
        booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Science Lesson',
            scheduled_date=timezone.now() + timedelta(days=2),
            duration_minutes=60,
            amount=100.00,
            status='approved',
            tutoring_mode='remote'
        )
        Payment.objects.create(
            booking=booking,
            student=self.student_user,
            teacher=self.teacher,
            amount=100.00,
            commission=12.00,
            teacher_earns=88.00,
            payment_method='mock',
            payment_status='holding_mock',
            transaction_id='tx_force_c1'
        )

        # 1. Non-admin should fail to force-cancel
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/force_cancel/', {'reason': 'exceptional issue'})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # 2. Admin should fail if reason is missing
        self.client.force_authenticate(user=admin_user)
        response = self.client.post(f'/api/bookings/{booking.id}/force_cancel/', {'reason': ''})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # 3. Admin should succeed with a valid reason
        response = self.client.post(f'/api/bookings/{booking.id}/force_cancel/', {'reason': 'Tutor is sick and student requested refund'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        booking.refresh_from_db()
        self.assertEqual(booking.status, 'cancelled')
        self.assertEqual(booking.rejection_reason, 'Force-cancelled by Admin: Tutor is sick and student requested refund')
        self.assertEqual(float(booking.refund_amount), 100.00)
        self.assertEqual(float(booking.cancellation_fee), 0.00)
        self.assertEqual(booking.payment.payment_status, 'refunded_mock')

        # 4. Completed bookings cannot be cancelled
        booking_completed = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Art Lesson',
            scheduled_date=timezone.now() - timedelta(days=5),
            duration_minutes=60,
            amount=100.00,
            status='completed',
            completed_at=timezone.now() - timedelta(days=5),
            tutoring_mode='remote'
        )
        response = self.client.post(f'/api/bookings/{booking_completed.id}/force_cancel/', {'reason': 'Cannot cancel this'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['detail'], 'Completed bookings cannot be cancelled.')


class AdminAuditLogTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from users.models import Teacher, UserProfile
        from bookings.models import Booking
        from rest_framework.test import APIClient
        
        self.client = APIClient()
        # Create admin user
        self.admin_user = User.objects.create_superuser(
            username='admin_test',
            email='admin@test.com',
            password='password123'
        )
        self.client.force_authenticate(user=self.admin_user)
        
        # Create users
        self.student_user = User.objects.create_user(
            username='student_test',
            email='student@test.com',
            password='password123'
        )
        UserProfile.objects.create(user=self.student_user, user_type='student')
        
        self.teacher_user = User.objects.create_user(
            username='teacher_test',
            email='teacher@test.com',
            password='password123'
        )
        UserProfile.objects.create(user=self.teacher_user, user_type='teacher')
        self.teacher = Teacher.objects.create(user=self.teacher_user, hourly_rate=30.00, bio='Bio')
        
        # Create booking
        self.booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math Session',
            scheduled_date=timezone.now() + timedelta(days=2),
            amount=60.00,
            status='approved',
            tutoring_mode='remote'
        )

    def test_audit_log_created_on_force_cancel(self):
        from bookings.models import AuditLog
        url = f'/api/bookings/{self.booking.id}/force_cancel/'
        response = self.client.post(url, {'reason': 'Emergency cancellation'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify AuditLog created
        log = AuditLog.objects.filter(action='force_cancel_booking').first()
        self.assertIsNotNone(log)
        self.assertEqual(log.admin, self.admin_user)
        self.assertIn(str(self.booking.id), log.target)
        self.assertIn('Emergency cancellation', log.details)

    def test_audit_log_created_on_dispute_toggle(self):
        from bookings.models import AuditLog
        url = f'/api/bookings/{self.booking.id}/admin_toggle_dispute/'
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        log = AuditLog.objects.filter(action='flag_dispute').first()
        self.assertIsNotNone(log)
        self.assertEqual(log.admin, self.admin_user)
        self.assertIn(str(self.booking.id), log.target)

    def test_audit_log_created_on_user_suspend_unsuspend(self):
        from bookings.models import AuditLog
        
        # Suspend
        url_suspend = '/api/profile/admin/suspend/'
        response = self.client.post(url_suspend, {'user_id': self.student_user.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        log_suspend = AuditLog.objects.filter(action='suspend_user').first()
        self.assertIsNotNone(log_suspend)
        self.assertEqual(log_suspend.admin, self.admin_user)
        self.assertIn(self.student_user.username, log_suspend.target)
        
        # Unsuspend
        url_unsuspend = '/api/profile/admin/unsuspend/'
        response = self.client.post(url_unsuspend, {'user_id': self.student_user.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        log_unsuspend = AuditLog.objects.filter(action='unsuspend_user').first()
        self.assertIsNotNone(log_unsuspend)
        self.assertEqual(log_unsuspend.admin, self.admin_user)
        self.assertIn(self.student_user.username, log_unsuspend.target)

    def test_audit_log_created_on_teacher_approve_reject(self):
        from bookings.models import AuditLog
        
        # Teacher approve
        url_approve = f'/api/teacher/{self.teacher.id}/approve/'
        response = self.client.post(url_approve)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        log_approve = AuditLog.objects.filter(action='approve_teacher').first()
        self.assertIsNotNone(log_approve)
        self.assertEqual(log_approve.admin, self.admin_user)
        
        # Reset and reject
        url_reject = f'/api/teacher/{self.teacher.id}/reject/'
        response = self.client.post(url_reject, {'reason': 'Insufficient qualifications'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        log_reject = AuditLog.objects.filter(action='reject_teacher').first()
        self.assertIsNotNone(log_reject)
        self.assertEqual(log_reject.admin, self.admin_user)
        self.assertIn('Insufficient qualifications', log_reject.details)


class BookingPaginationTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from users.models import Teacher, UserProfile
        from bookings.models import Booking
        from rest_framework.test import APIClient
        
        self.client = APIClient()
        self.student_user = User.objects.create_user(username='student_pag', email='student@pag.com', password='password123')
        UserProfile.objects.create(user=self.student_user, user_type='student')
        
        self.teacher_user = User.objects.create_user(username='teacher_pag', email='teacher@pag.com', password='password123')
        UserProfile.objects.create(user=self.teacher_user, user_type='teacher')
        self.teacher = Teacher.objects.create(user=self.teacher_user, hourly_rate=30.00, bio='Bio')
        
        # Create 7 completed bookings
        self.tz = timezone.get_current_timezone()
        for i in range(7):
            Booking.objects.create(
                student=self.student_user,
                teacher=self.teacher,
                subject=f'Math Session {i}',
                scheduled_date=timezone.now() - timedelta(days=i+1),
                duration_minutes=60,
                amount=60.00,
                status='completed'
            )
        
        # Create 2 upcoming bookings
        for i in range(2):
            Booking.objects.create(
                student=self.student_user,
                teacher=self.teacher,
                subject=f'Upcoming Session {i}',
                scheduled_date=timezone.now() + timedelta(days=i+1),
                duration_minutes=60,
                amount=60.00,
                status='approved'
            )

    def test_bookings_pagination_limit(self):
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get('/api/bookings/?role=student')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should return paginated response
        self.assertIn('count', response.data)
        self.assertIn('results', response.data)
        self.assertEqual(response.data['count'], 9) # 7 completed + 2 upcoming
        self.assertEqual(len(response.data['results']), 5) # 5 per page

    def test_bookings_tab_upcoming_filter(self):
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get('/api/bookings/?role=student&tab=upcoming')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2) # only 2 upcoming sessions
        self.assertEqual(len(response.data['results']), 2)

    def test_bookings_tab_completed_filter(self):
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get('/api/bookings/?role=student&tab=completed')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 7)
        self.assertEqual(len(response.data['results']), 5) # page 1 has 5 completed
        
        # Page 2
        response_page2 = self.client.get('/api/bookings/?role=student&tab=completed&page=2')
        self.assertEqual(response_page2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response_page2.data['results']), 2) # remaining 2 completed

    def test_bookings_status_upcoming_admin_filter(self):
        # Admin can search/filter all bookings by status
        admin_user = User.objects.create_superuser(username='admin_pag', email='admin@pag.com', password='password123')
        self.client.force_authenticate(user=admin_user)
        
        response = self.client.get('/api/bookings/?status=upcoming')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

        response_completed = self.client.get('/api/bookings/?status=completed')
        self.assertEqual(response_completed.status_code, status.HTTP_200_OK)
        self.assertEqual(response_completed.data['count'], 7)







