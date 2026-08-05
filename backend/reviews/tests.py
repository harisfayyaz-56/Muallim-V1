import zoneinfo
from datetime import datetime, time, timedelta
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from users.models import Teacher, UserProfile
from bookings.models import Booking

User = get_user_model()

class ReviewFlowTests(TestCase):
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

        # Create a booking
        self.booking = Booking.objects.create(
            student=self.student_user,
            teacher=self.teacher,
            subject='Math',
            scheduled_date=datetime.now(self.tz),
            duration_minutes=60,
            amount='100.00',
            status='approved'
        )

    def test_complete_booking_by_teacher(self):
        # Authenticate as teacher
        self.client.force_authenticate(user=self.teacher_user)
        
        # Complete the booking
        response = self.client.post(f'/api/bookings/{self.booking.id}/complete/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'completed')
        
        # Check that teacher profile metrics updated
        self.teacher.refresh_from_db()
        self.assertEqual(self.teacher.lessons_completed, 1)
        self.assertEqual(self.teacher.students_count, 1)

    def test_complete_booking_permission_denied(self):
        # Authenticate as student
        self.client.force_authenticate(user=self.student_user)
        response = self.client.post(f'/api/bookings/{self.booking.id}/complete/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_submit_review_before_completion(self):
        # Authenticate as student
        self.client.force_authenticate(user=self.student_user)
        
        data = {
            'booking': self.booking.id,
            'rating': 5,
            'title': 'Great session!',
            'comment': 'Really learned a lot today.',
        }
        
        # Try to review a non-completed session
        response = self.client.post('/api/reviews/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('You can only review completed sessions', str(response.data))

    def test_submit_review_success_and_recalc_rating(self):
        # Mark completed first
        self.booking.status = 'completed'
        self.booking.save()

        # Authenticate as student
        self.client.force_authenticate(user=self.student_user)
        
        data = {
            'booking': self.booking.id,
            'rating': 4,
            'title': 'Excellent teaching style',
            'comment': 'Explains concepts clearly with real-life examples.',
            'teaching_quality': 5,
            'communication': 4,
            'punctuality': 5
        }
        
        response = self.client.post('/api/reviews/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Verify teacher stats recalculated
        self.teacher.refresh_from_db()
        self.assertEqual(self.teacher.total_reviews, 1)
        self.assertEqual(self.teacher.rating, 4.0)

        # Attempt duplicate review on the same booking
        response_dup = self.client.post('/api/reviews/', data, format='json')
        self.assertEqual(response_dup.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(
            'already reviewed this session' in str(response_dup.data) or
            'already exists' in str(response_dup.data)
        )

    def test_submit_review_wrong_student(self):
        # Mark completed
        self.booking.status = 'completed'
        self.booking.save()

        # Create another user
        other_user = User.objects.create_user(
            username='other_student',
            email='other@example.com',
            password='password123'
        )
        self.client.force_authenticate(user=other_user)

        data = {
            'booking': self.booking.id,
            'rating': 5,
            'title': 'Nice!',
            'comment': 'Good job!',
        }

        response = self.client.post('/api/reviews/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Only the student who booked this session can write a review', str(response.data))

    def test_edit_review_48h_limit(self):
        # Create review
        self.booking.status = 'completed'
        self.booking.save()
        
        from reviews.models import Review
        review = Review.objects.create(
            booking=self.booking,
            student=self.student_user,
            teacher=self.teacher,
            rating=5,
            title='Great',
            comment='Awesome'
        )
        
        self.client.force_authenticate(user=self.student_user)
        
        # Test editing within 48 hours
        data = {'comment': 'Updated within 48h'}
        response = self.client.patch(f'/api/reviews/{review.id}/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Fast forward time to older than 48 hours
        review.created_at = datetime.now(self.tz) - timedelta(hours=49)
        review.save()
        
        # Test editing after 48 hours
        data = {'comment': 'Updated after 48h'}
        response = self.client.patch(f'/api/reviews/{review.id}/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('edited after 48 hours', str(response.data))
