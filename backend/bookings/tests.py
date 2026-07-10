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
        self.assertIsNotNone(response.data['meeting_link'])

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

        response = self.client.post(f'/api/bookings/{booking2.id}/reject/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        booking2.refresh_from_db()
        payment2.refresh_from_db()
        self.assertEqual(booking2.status, 'rejected')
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
        available_slots = [slot['time'] for slot in response.data['slots']]
        self.assertNotIn('14:00', available_slots)

        # 3. Reject booking
        self.client.force_authenticate(user=self.teacher_user)
        self.client.post(f'/api/bookings/{booking.id}/reject/')

        # 4. Check slots via API again -> 14:00 should be available now!
        self.client.force_authenticate(user=self.student_user)
        response = self.client.get(f'/api/teacher/{self.teacher.id}/slots/?date={scheduled_date.astimezone(self.tz).date().isoformat()}&duration=60')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        available_slots = [slot['time'] for slot in response.data['slots']]
        self.assertIn('14:00', available_slots)

    def test_session_start_end_workflow(self):
        from decimal import Decimal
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
        # Create a booking
        next_monday = datetime.now(self.tz) + timedelta(days=(0 - datetime.now(self.tz).weekday()) % 7)
        if next_monday.date() == datetime.now(self.tz).date():
            next_monday += timedelta(days=7)
        scheduled_date = datetime.combine(next_monday.date(), time(15, 0), tzinfo=self.tz).astimezone(zoneinfo.ZoneInfo('UTC'))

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

        # 2. Student cancels the booking -> 200 OK, status is cancelled, payment is refunded_mock
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{booking.id}/cancel/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        booking.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(booking.status, 'cancelled')
        self.assertEqual(payment.payment_status, 'refunded_mock')
        self.assertEqual(float(booking.cancellation_fee), 25.00)
        self.assertEqual(float(booking.refund_amount), 75.00)

        # 3. Check slots via API -> 15:00 should be available
        response = self.client.get(f'/api/teacher/{self.teacher.id}/slots/?date={scheduled_date.astimezone(self.tz).date().isoformat()}&duration=60')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        available_slots = [slot['time'] for slot in response.data['slots']]
        self.assertIn('15:00', available_slots)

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

