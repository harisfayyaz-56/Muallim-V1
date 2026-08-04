from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch
from rest_framework import status
from rest_framework.test import APIClient
from users.models import UserProfile, Teacher

@override_settings(DEBUG=True)
class EmailVerificationOTPTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    @patch.dict('os.environ', {'EMAIL_HOST_USER': ''})
    def test_registration_generates_otp(self):
        # Register a new user
        response = self.client.post('/api/auth/register/', {
            'email': 'newuser@example.com',
            'password': 'password123',
            'password2': 'password123',
            'first_name': 'Omar',
            'last_name': 'Hassan'
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertFalse(response.data['email_verified'])
        self.assertIn('otp', response.data)

        # Check that user profile has OTP saved
        user = User.objects.get(email='newuser@example.com')
        self.assertEqual(user.profile.email_verified, False)
        self.assertIsNotNone(user.profile.email_otp)
        self.assertEqual(len(user.profile.email_otp), 6)
        self.assertIsNotNone(user.profile.otp_created_at)

    @patch('users.auth_views.send_mail')
    def test_registration_does_not_return_debug_fallback_when_email_sent(self, mock_send_mail):
        mock_send_mail.return_value = 1

        response = self.client.post('/api/auth/register/', {
            'email': 'smtpworking@example.com',
            'password': 'password123',
            'password2': 'password123',
            'first_name': 'Smtp',
            'last_name': 'User'
        })

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['email_sent'])
        self.assertNotIn('verify_url', response.data)
        self.assertNotIn('otp', response.data)

    def test_verify_email_with_otp_success(self):
        # Register a user
        self.client.post('/api/auth/register/', {
            'email': 'verifyotp@example.com',
            'password': 'password123',
            'password2': 'password123',
        })
        user = User.objects.get(email='verifyotp@example.com')
        otp = user.profile.email_otp

        # Verify using OTP
        response = self.client.post('/api/auth/verify-email/', {
            'email': 'verifyotp@example.com',
            'otp': otp
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['email_verified'])
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

        # Check DB state
        user.profile.refresh_from_db()
        self.assertTrue(user.profile.email_verified)
        self.assertIsNone(user.profile.email_otp)

    def test_verify_email_with_otp_invalid(self):
        self.client.post('/api/auth/register/', {
            'email': 'invalidotp@example.com',
            'password': 'password123',
            'password2': 'password123',
        })

        # Verify with incorrect OTP
        response = self.client.post('/api/auth/verify-email/', {
            'email': 'invalidotp@example.com',
            'otp': '999999' # Incorrect
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['detail'], 'Invalid verification code')

    def test_verify_email_with_otp_expired(self):
        self.client.post('/api/auth/register/', {
            'email': 'expiredotp@example.com',
            'password': 'password123',
            'password2': 'password123',
        })
        user = User.objects.get(email='expiredotp@example.com')
        otp = user.profile.email_otp

        # Manually expire the OTP by setting created_at to 25 hours ago
        user.profile.otp_created_at = timezone.now() - timedelta(hours=25)
        user.profile.save()

        # Verify with expired OTP
        response = self.client.post('/api/auth/verify-email/', {
            'email': 'expiredotp@example.com',
            'otp': otp
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['detail'], 'Verification code has expired')

    def test_resend_verification_updates_otp(self):
        self.client.post('/api/auth/register/', {
            'email': 'resendotp@example.com',
            'password': 'password123',
            'password2': 'password123',
        })
        user = User.objects.get(email='resendotp@example.com')
        old_otp = user.profile.email_otp

        # Resend verification
        response = self.client.post('/api/auth/resend-verification/', {
            'email': 'resendotp@example.com'
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Retrieve new OTP
        user.profile.refresh_from_db()
        new_otp = user.profile.email_otp
        self.assertNotEqual(old_otp, new_otp)
        self.assertEqual(len(new_otp), 6)


class TeacherRelevanceSortingTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_relevance_sorting_formula(self):
        # Create 3 teachers with different ratings and completed lessons
        # Teacher A: rating=5.0, lessons_completed=0 -> score = 0.7*5.0 + 0.3*0 = 3.5
        # Teacher B: rating=4.8, lessons_completed=50 -> score = 0.7*4.8 + 0.3*50 = 18.36
        # Teacher C: rating=4.9, lessons_completed=10 -> score = 0.7*4.9 + 0.3*10 = 6.43
        from users.models import Teacher, UserProfile
        from django.contrib.auth.models import User

        # Teacher A
        u_a = User.objects.create_user(username='teacher_a', email='a@example.com')
        UserProfile.objects.create(user=u_a, user_type='teacher', email_verified=True)
        t_a = Teacher.objects.create(
            user=u_a, hourly_rate=100.0, status='approved',
            experience_level='expert', subjects='Math', languages='English',
            rating=5.0, lessons_completed=0
        )

        # Teacher B
        u_b = User.objects.create_user(username='teacher_b', email='b@example.com')
        UserProfile.objects.create(user=u_b, user_type='teacher', email_verified=True)
        t_b = Teacher.objects.create(
            user=u_b, hourly_rate=100.0, status='approved',
            experience_level='expert', subjects='Math', languages='English',
            rating=4.8, lessons_completed=50
        )

        # Teacher C
        u_c = User.objects.create_user(username='teacher_c', email='c@example.com')
        UserProfile.objects.create(user=u_c, user_type='teacher', email_verified=True)
        t_c = Teacher.objects.create(
            user=u_c, hourly_rate=100.0, status='approved',
            experience_level='expert', subjects='Math', languages='English',
            rating=4.9, lessons_completed=10
        )

        # Query ordering by relevance
        # Note: the endpoint is `/api/teacher/`
        response = self.client.get('/api/teacher/', {'ordering': 'relevance'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Results should be in order: B (18.36), C (6.43), A (3.5)
        results = response.data['results']
        self.assertEqual(len(results), 3)
        self.assertEqual(results[0]['id'], t_b.id)
        self.assertEqual(results[1]['id'], t_c.id)
        self.assertEqual(results[2]['id'], t_a.id)

        # Query default ordering (should default to relevance)
        response_default = self.client.get('/api/teacher/')
        self.assertEqual(response_default.status_code, status.HTTP_200_OK)
        results_default = response_default.data['results']
        self.assertEqual(results_default[0]['id'], t_b.id)
        self.assertEqual(results_default[1]['id'], t_c.id)
        self.assertEqual(results_default[2]['id'], t_a.id)


class TeacherSubjectPricingTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user_t = User.objects.create_user(username='teacher_p', email='t_p@test.com', password='pass')
        self.profile_t = UserProfile.objects.create(user=self.user_t, user_type='teacher', phone='123')

    def test_pricing_calculation_and_fallback(self):
        teacher = Teacher.objects.create(
            user=self.user_t,
            bio='Bio',
            headline='Headline',
            hourly_rate=100.00,
            subjects='Math, Science',
            experience_level='expert',
            languages='English',
            status='approved'
        )
        # 1. No subject_prices: min and max should equal hourly_rate
        self.assertEqual(float(teacher.min_price), 100.00)
        self.assertEqual(float(teacher.max_price), 100.00)

        # 2. Custom subject_prices: override Math, leave Science empty
        teacher.subject_prices = {'Math': 150.00}
        teacher.save()
        # Science falls back to hourly_rate (100.00), Math is 150.00
        self.assertEqual(float(teacher.min_price), 100.00)
        self.assertEqual(float(teacher.max_price), 150.00)

        # 3. Override both
        teacher.subject_prices = {'Math': 150.00, 'Science': 80.00}
        teacher.save()
        self.assertEqual(float(teacher.min_price), 80.00)
        self.assertEqual(float(teacher.max_price), 150.00)

    def test_filter_by_price_range_overlap(self):
        # Teacher A: range 80 - 150
        t_a = Teacher.objects.create(
            user=self.user_t,
            bio='Bio',
            headline='Headline',
            hourly_rate=100.00,
            subjects='Math, Science',
            experience_level='expert',
            languages='English',
            status='approved',
            subject_prices={'Math': 150.00, 'Science': 80.00}
        )
        
        # Teacher B: range 200 - 200 (flat)
        user_t2 = User.objects.create_user(username='teacher_p2', email='t_p2@test.com', password='pass')
        UserProfile.objects.create(user=user_t2, user_type='teacher', phone='456')
        t_b = Teacher.objects.create(
            user=user_t2,
            bio='Bio',
            headline='Headline',
            hourly_rate=200.00,
            subjects='Math',
            experience_level='expert',
            languages='English',
            status='approved'
        )

        url = '/api/teacher/'
        
        # Filter for range 50 - 90: should return none (t_a is 80-150, t_b is 200-200)
        response = self.client.get(url, {'min_rate': 50, 'max_rate': 90})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = [teacher['id'] for teacher in response.data['results']]
        self.assertEqual(len(results), 0)

        # Filter for range 120 - 220: should return only t_b (range 200-200) since t_a (80-150) fails min_price >= 120
        response2 = self.client.get(url, {'min_rate': 120, 'max_rate': 220})
        results2 = [teacher['id'] for teacher in response2.data['results']]
        self.assertNotIn(t_a.id, results2)
        self.assertIn(t_b.id, results2)

        # Filter for range 80 - 150: should return t_a (80-150) but not t_b (200-200)
        response_exact = self.client.get(url, {'min_rate': 80, 'max_rate': 150})
        results_exact = [teacher['id'] for teacher in response_exact.data['results']]
        self.assertIn(t_a.id, results_exact)
        self.assertNotIn(t_b.id, results_exact)

        # Filter for range 250 - 300: should return none
        response3 = self.client.get(url, {'min_rate': 250, 'max_rate': 300})
        results3 = [teacher['id'] for teacher in response3.data['results']]
        self.assertEqual(len(results3), 0)


