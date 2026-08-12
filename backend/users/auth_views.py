from django.contrib.auth.models import User
from django.contrib.sites.shortcuts import get_current_site
from django.core.mail import send_mail
from django.urls import reverse
from django.conf import settings
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.contrib.auth.tokens import default_token_generator
from django.shortcuts import get_object_or_404

from rest_framework import status, serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken

from users.models import UserProfile
from users.serializers import UserProfileSerializer

import google.auth.transport.requests
import google.oauth2.id_token
from rest_framework_simplejwt.tokens import RefreshToken
import os


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    username_field = 'email'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields.pop('username', None)
        self.fields['email'] = serializers.CharField(required=True)

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.username
        return token

    def validate(self, attrs):
        login_value = attrs.get('email')
        password = attrs.get('password')

        if not login_value or not password:
            raise serializers.ValidationError('Email or username and password are required')

        login_value = login_value.strip()
        user = None
        if '@' in login_value:
            login_value = login_value.lower()
            user = User.objects.filter(email__iexact=login_value).first()
        else:
            user = User.objects.filter(username__iexact=login_value).first()

        if not user:
            raise serializers.ValidationError('No active account found with the given credentials')

        if not user.check_password(password):
            raise serializers.ValidationError('No active account found with the given credentials')

        if not user.is_active:
            raise serializers.ValidationError('Account is disabled')

        try:
            profile = user.profile
        except Exception:
            profile = None

        if profile and not profile.email_verified and not (user.is_staff or user.is_superuser):
            raise serializers.ValidationError('Email not verified. Please check your email for verification link.')

        if profile and profile.is_suspended:
            raise serializers.ValidationError('Account suspended')

        refresh = self.get_token(user)
        data = {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }
        self.user = user
        return data


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data
        email = data.get('email')
        password = data.get('password')
        first_name = data.get('first_name', '')
        last_name = data.get('last_name', '')

        if not email or not password:
            return Response({'detail': 'Email and password required'}, status=status.HTTP_400_BAD_REQUEST)

        email = email.strip().lower()

        if len(password) < 8:
            return Response({'detail': 'Password must be at least 8 characters long'}, status=status.HTTP_400_BAD_REQUEST)

        if User.objects.filter(email__iexact=email).exists():
            return Response({'detail': 'User with this email already exists'}, status=status.HTTP_400_BAD_REQUEST)

        base_username = email.split('@')[0]
        username = base_username
        counter = 1
        while User.objects.filter(username__iexact=username).exists():
            username = f"{base_username}{counter}"
            counter += 1

        user = User.objects.create_user(username=username, email=email, password=password, first_name=first_name, last_name=last_name)
        timezone = data.get('timezone', 'Asia/Dubai')
        from zoneinfo import ZoneInfo
        try:
            ZoneInfo(timezone)
        except Exception:
            timezone = 'Asia/Dubai'
        profile = UserProfile.objects.create(user=user, timezone=timezone)

        # Generate OTP code
        from django.utils.crypto import get_random_string
        from django.utils import timezone as django_timezone
        otp = get_random_string(length=6, allowed_chars='0123456789')
        profile.email_otp = otp
        profile.otp_created_at = django_timezone.now()
        profile.save()

        email_info = self._send_verification_email(user, otp, request)

        resp_data = {
            'detail': 'User created. Verification email sent.',
            'email': email,
            'email_verified': False,
            'email_sent': email_info['sent']
        }

        if settings.DEBUG and not email_info['sent']:
            resp_data['verify_url'] = email_info['verify_url']
            resp_data['otp'] = email_info['otp']

        return Response(resp_data, status=status.HTTP_201_CREATED)

    def _send_verification_email(self, user, otp, request):
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        frontend_domain = os.environ.get('FRONTEND_DOMAIN', 'http://localhost:3000')
        verify_url = f"{frontend_domain}/verify-email?uid={uid}&token={token}"
        
        print(f"\n[EMAIL VERIFICATION] Verification link generated:\n{verify_url}")
        print(f"[EMAIL VERIFICATION] Verification OTP code generated:\n{otp}\n")
        
        email_host_user = os.environ.get('EMAIL_HOST_USER', '')
        smtp_configured = email_host_user and email_host_user != 'your-gmail@gmail.com'
        
        if not smtp_configured:
            print("[EMAIL VERIFICATION] SMTP credentials not configured. Skipping send_mail and using console fallback.")
            return {'sent': False, 'verify_url': verify_url, 'otp': otp}
            
        try:
            html_message = f"""
            <html>
                <body>
                    <h2>Welcome to Muallim!</h2>
                    <p>Please verify your email by entering the code below on the verification screen:</p>
                    <div style="font-size: 24px; font-weight: bold; letter-spacing: 4px; padding: 10px 15px; background-color: #f1f1f1; display: inline-block; border-radius: 5px; color: #0D1B2A; margin: 10px 0;">
                        {otp}
                    </div>
                    <p>This code will expire in 24 hours.</p>
                </body>
            </html>
            """
            
            send_mail(
                subject='Verify your Muallim Account',
                message=f'Your Muallim verification code is: {otp}',
                from_email=None,
                recipient_list=[user.email],
                html_message=html_message,
                fail_silently=False,
            )
            return {'sent': True, 'verify_url': verify_url, 'otp': otp}
        except Exception as e:
            print(f"Error sending verification email: {str(e)}")
            return {'sent': False, 'verify_url': verify_url, 'otp': otp}


class ResendVerificationEmailView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        if not email:
            return Response({'detail': 'Email required'}, status=status.HTTP_400_BAD_REQUEST)
        
        email = email.strip().lower()
        try:
            user = User.objects.get(email__iexact=email)
            profile = user.profile
            
            if profile.email_verified:
                return Response({'detail': 'Email already verified'}, status=status.HTTP_200_OK)
            
            # Generate new OTP
            from django.utils.crypto import get_random_string
            from django.utils import timezone as django_timezone
            otp = get_random_string(length=6, allowed_chars='0123456789')
            profile.email_otp = otp
            profile.otp_created_at = django_timezone.now()
            profile.save()

            token = default_token_generator.make_token(user)
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            frontend_domain = os.environ.get('FRONTEND_DOMAIN', 'http://localhost:3000')
            verify_url = f"{frontend_domain}/verify-email?uid={uid}&token={token}"
            
            print(f"\n[EMAIL VERIFICATION RESEND] Verification link generated:\n{verify_url}")
            print(f"[EMAIL VERIFICATION RESEND] Verification OTP code generated:\n{otp}\n")
            
            html_message = f"""
            <html>
                <body>
                    <h2>Verify your Muallim Account</h2>
                    <p>Please verify your email by entering the code below on the verification screen:</p>
                    <div style="font-size: 24px; font-weight: bold; letter-spacing: 4px; padding: 10px 15px; background-color: #f1f1f1; display: inline-block; border-radius: 5px; color: #0D1B2A; margin: 10px 0;">
                        {otp}
                    </div>
                    <p>Or verify directly using this link: <a href="{verify_url}">{verify_url}</a></p>
                    <p>This code will expire in 24 hours.</p>
                </body>
            </html>
            """
            
            email_host_user = os.environ.get('EMAIL_HOST_USER', '')
            smtp_configured = email_host_user and email_host_user != 'your-gmail@gmail.com'
            
            email_sent = False
            
            if smtp_configured:
                try:
                    send_mail(
                        subject='Verify your Muallim Account',
                        message=f'Your Muallim verification code is: {otp}. Or verify using this link: {verify_url}',
                        from_email=None,
                        recipient_list=[user.email],
                        html_message=html_message,
                        fail_silently=False,
                    )
                    email_sent = True
                except Exception as mail_err:
                    print(f"Error sending verification email: {str(mail_err)}")
            else:
                print("[EMAIL VERIFICATION RESEND] SMTP credentials not configured. Skipping send_mail and using console fallback.")
            
            resp_data = {
                'detail': 'Verification email sent' if email_sent else 'Verification link generated in backend console.',
                'email_sent': email_sent
            }
            
            if not email_sent and settings.DEBUG:
                resp_data['verify_url'] = verify_url
                resp_data['otp'] = otp

            return Response(resp_data, status=status.HTTP_200_OK)
        except User.DoesNotExist:
            return Response({'detail': 'User not found'}, status=status.HTTP_404_NOT_FOUND)


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        uidb64 = request.query_params.get('uid')
        token = request.query_params.get('token')
        return self._verify(uidb64, token)

    def post(self, request):
        email = request.data.get('email')
        otp = request.data.get('otp')

        if email and otp:
            return self._verify_otp(email, otp)

        uidb64 = request.data.get('uid')
        token = request.data.get('token')
        return self._verify(uidb64, token)

    def _verify_otp(self, email, otp):
        email = email.strip().lower()
        otp = otp.strip()
        try:
            user = User.objects.get(email__iexact=email)
            profile = user.profile
        except Exception:
            return Response({'detail': 'Invalid email or verification code'}, status=status.HTTP_400_BAD_REQUEST)

        if profile.email_verified:
            refresh = RefreshToken.for_user(user)
            return Response({
                'detail': 'Email verified successfully',
                'email_verified': True,
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': {
                    'id': user.id,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'username': user.username
                }
            }, status=status.HTTP_200_OK)

        if not profile.email_otp or profile.email_otp != otp:
            return Response({'detail': 'Invalid verification code'}, status=status.HTTP_400_BAD_REQUEST)

        from django.utils import timezone as django_timezone
        from datetime import timedelta
        if profile.otp_created_at and django_timezone.now() > profile.otp_created_at + timedelta(hours=24):
            return Response({'detail': 'Verification code has expired'}, status=status.HTTP_400_BAD_REQUEST)

        profile.email_verified = True
        profile.email_otp = None
        profile.save(update_fields=['email_verified', 'email_otp'])

        refresh = RefreshToken.for_user(user)
        return Response({
            'detail': 'Email verified successfully',
            'email_verified': True,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': {
                'id': user.id,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'username': user.username
            }
        }, status=status.HTTP_200_OK)

    def _verify(self, uidb64, token):
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=uid)
        except Exception:
            return Response({'detail': 'Invalid verification link'}, status=status.HTTP_400_BAD_REQUEST)

        if default_token_generator.check_token(user, token):
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.email_verified = True
            profile.save()
            
            refresh = RefreshToken.for_user(user)
            return Response({
                'detail': 'Email verified successfully',
                'email_verified': True,
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': {
                    'id': user.id,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'username': user.username
                }
            }, status=status.HTTP_200_OK)
        return Response({'detail': 'Invalid or expired token'}, status=status.HTTP_400_BAD_REQUEST)


class SetPasswordByEmailView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')
        if not email or not password:
            return Response({'detail': 'Email and password are required'}, status=status.HTTP_400_BAD_REQUEST)
        
        email = email.strip().lower()
        if len(password) < 8:
            return Response({'detail': 'Password must be at least 8 characters long'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(email__iexact=email)
            user.set_password(password)
            user.save()
            return Response({'detail': 'Password set successfully'}, status=status.HTTP_200_OK)
        except User.DoesNotExist:
            return Response({'detail': 'User not found'}, status=status.HTTP_404_NOT_FOUND)


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        if not email:
            return Response({'detail': 'Email required'}, status=status.HTTP_400_BAD_REQUEST)
        
        email = email.strip().lower()
        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            # Consistent with standard behavior: don't reveal if user exists
            return Response({'detail': 'If the email exists, a password reset code will be sent.'}, status=status.HTTP_200_OK)

        # Generate OTP
        from django.utils.crypto import get_random_string
        from django.utils import timezone as django_timezone
        otp = get_random_string(length=6, allowed_chars='0123456789')
        
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.email_otp = otp
        profile.otp_created_at = django_timezone.now()
        profile.save()

        html_message = f"""
        <html>
            <body>
                <h2>Reset your Muallim Password</h2>
                <p>You requested a password reset. Please enter the verification code below on the password reset screen:</p>
                <div style="font-size: 24px; font-weight: bold; letter-spacing: 4px; padding: 10px 15px; background-color: #f1f1f1; display: inline-block; border-radius: 5px; color: #0D1B2A; margin: 10px 0;">
                    {otp}
                </div>
                <p>This code will expire in 24 hours.</p>
                <p>If you did not request this, you can safely ignore this email.</p>
                <p>Best regards,<br>Muallim Team</p>
            </body>
        </html>
        """

        try:
            send_mail(
                subject='Reset your Muallim Password',
                message=f'Your Muallim password reset code is: {otp}',
                from_email=None,
                recipient_list=[email],
                html_message=html_message,
                fail_silently=False,
            )
        except Exception as mail_err:
            print(f"Error sending password reset email: {str(mail_err)}")

        resp_data = {'detail': 'If the email exists, a password reset code will be sent.'}
        if settings.DEBUG:
            resp_data['otp'] = otp
        return Response(resp_data, status=status.HTTP_200_OK)


class PasswordResetVerifyView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        otp = request.data.get('otp')
        if not email or not otp:
            return Response({'detail': 'Email and code are required'}, status=status.HTTP_400_BAD_REQUEST)

        email = email.strip().lower()
        otp = otp.strip()

        try:
            user = User.objects.get(email__iexact=email)
            profile = user.profile
        except Exception:
            return Response({'detail': 'Invalid email or code'}, status=status.HTTP_400_BAD_REQUEST)

        if not profile.email_otp or profile.email_otp != otp:
            return Response({'detail': 'Invalid verification code'}, status=status.HTTP_400_BAD_REQUEST)

        from django.utils import timezone as django_timezone
        from datetime import timedelta
        if profile.otp_created_at and django_timezone.now() > profile.otp_created_at + timedelta(hours=24):
            return Response({'detail': 'Verification code has expired'}, status=status.HTTP_400_BAD_REQUEST)

        return Response({'detail': 'Code verified successfully'}, status=status.HTTP_200_OK)


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        otp = request.data.get('otp')
        new_password = request.data.get('new_password')
        if not email or not otp or not new_password:
            return Response({'detail': 'email, otp and new_password are required'}, status=status.HTTP_400_BAD_REQUEST)
        if len(new_password) < 8:
            return Response({'detail': 'Password must be at least 8 characters long'}, status=status.HTTP_400_BAD_REQUEST)

        email = email.strip().lower()
        otp = otp.strip()

        try:
            user = User.objects.get(email__iexact=email)
            profile = user.profile
        except Exception:
            return Response({'detail': 'Invalid email or code'}, status=status.HTTP_400_BAD_REQUEST)

        if not profile.email_otp or profile.email_otp != otp:
            return Response({'detail': 'Invalid verification code'}, status=status.HTTP_400_BAD_REQUEST)

        from django.utils import timezone as django_timezone
        from datetime import timedelta
        if profile.otp_created_at and django_timezone.now() > profile.otp_created_at + timedelta(hours=24):
            return Response({'detail': 'Verification code has expired'}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.save()

        profile.email_otp = None
        profile.save(update_fields=['email_otp'])

        return Response({'detail': 'Password has been reset'}, status=status.HTTP_200_OK)


class GoogleAuthView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        id_token = request.data.get('id_token')
        if not id_token:
            return Response({'detail': 'id_token required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            request_obj = google.auth.transport.requests.Request()
            google_client_id = os.environ.get('GOOGLE_CLIENT_ID')
            if google_client_id:
                id_info = google.oauth2.id_token.verify_oauth2_token(id_token, request_obj, google_client_id, clock_skew_in_seconds=60)
            else:
                id_info = google.oauth2.id_token.verify_oauth2_token(id_token, request_obj, clock_skew_in_seconds=60)
        except Exception:
            import traceback
            traceback.print_exc()
            return Response({'detail': 'Invalid id_token'}, status=status.HTTP_400_BAD_REQUEST)

        email = id_info.get('email')
        if not email:
            return Response({'detail': 'Google account has no email'}, status=status.HTTP_400_BAD_REQUEST)

        email = email.strip().lower()

        base_username = email.split('@')[0]
        username = base_username
        counter = 1
        while User.objects.filter(username__iexact=username).exists():
            username = f"{base_username}{counter}"
            counter += 1

        try:
            user = User.objects.get(email__iexact=email)
            created = False
        except User.DoesNotExist:
            user = User.objects.create(
                email=email,
                username=username,
                first_name=id_info.get('given_name', ''),
                last_name=id_info.get('family_name', ''),
                is_active=True
            )
            created = True
        
        profile, _ = UserProfile.objects.get_or_create(user=user)
        if profile.is_suspended or not user.is_active:
            return Response({'detail': 'Account suspended'}, status=status.HTTP_403_FORBIDDEN)

        timezone = request.data.get('timezone', 'Asia/Dubai')
        valid_timezones = [choice[0] for choice in UserProfile.TIMEZONE_CHOICES]
        if timezone not in valid_timezones:
            timezone = 'Asia/Dubai'

        if created:
            profile.email_verified = True
            profile.timezone = timezone
            profile.save()
        else:
            profile.email_verified = True
            if profile.timezone == 'Asia/Dubai' and timezone != 'Asia/Dubai':
                profile.timezone = timezone
            profile.save()
        
        refresh = RefreshToken.for_user(user)
        access_token = str(refresh.access_token)
        refresh_token = str(refresh)

        return Response({
            'detail': 'Google authentication accepted',
            'email': email,
            'access': access_token,
            'refresh': refresh_token,
        }, status=status.HTTP_200_OK)


class LogoutView(APIView):
    """Logout by blacklisting the provided refresh token"""
    permission_classes = [AllowAny]

    def post(self, request):
        refresh = request.data.get('refresh')
        if not refresh:
            return Response({'detail': 'Refresh token required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            token = OutstandingToken.objects.get(token=refresh)
            BlacklistedToken.objects.get_or_create(token=token)
        except OutstandingToken.DoesNotExist:
            pass
        return Response({'detail': 'Logged out'}, status=status.HTTP_200_OK)
