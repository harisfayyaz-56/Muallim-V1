import random
import uuid
from decimal import Decimal
from django.utils import timezone
from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework import viewsets as rf_viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import Booking, Payment, Dispute
from users.models import Teacher
from .serializers import BookingSerializer
from users.permissions import IsEmailVerified, IsNotSuspended

class BookingViewSet(rf_viewsets.ModelViewSet):
    """ViewSet for bookings. Creation blocked for unverified or suspended users."""
    serializer_class = BookingSerializer
    queryset = Booking.objects.all()
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Booking.objects.select_related('teacher__user', 'student')
        if user.is_staff or user.is_superuser:
            return qs
        
        role = self.request.query_params.get('role')
        if role == 'student':
            return qs.filter(student=user)
        elif role == 'teacher':
            if hasattr(user, 'teacher_profile'):
                return qs.filter(teacher__user=user)
            return qs.none()

        if hasattr(user, 'teacher_profile'):
            from django.db.models import Q
            return qs.filter(Q(teacher__user=user) | Q(student=user))
        return qs.filter(student=user)

    def get_permissions(self):
        perms = super().get_permissions()
        # add extra permissions for create
        if self.action == 'create':
            perms.append(IsEmailVerified())
            perms.append(IsNotSuspended())
        return perms

    def perform_create(self, serializer):
        import random
        import uuid
        from decimal import Decimal
        from django.utils import timezone
        from .models import Payment
        
        # Generate a real Google Meet link via the Google Calendar API (Option A - OAuth 2.0 Free Mode).
        # Authenticates on behalf of the central calendar owner using the OAuth 2.0 Refresh Token.
        meeting_link = None
        tutoring_mode = serializer.validated_data.get('tutoring_mode', 'remote')
        
        if tutoring_mode == 'remote':
            try:
                from django.conf import settings as django_settings
                from google.oauth2.credentials import Credentials
                from googleapiclient.discovery import build

                creds = Credentials(
                    token=None,
                    refresh_token=django_settings.GOOGLE_CALENDAR_REFRESH_TOKEN,
                    token_uri="https://oauth2.googleapis.com/token",
                    client_id=django_settings.GOOGLE_CALENDAR_CLIENT_ID,
                    client_secret=django_settings.GOOGLE_CALENDAR_CLIENT_SECRET,
                    scopes=['https://www.googleapis.com/auth/calendar']
                )
                service = build('calendar', 'v3', credentials=creds)

                # Determine start/end time from serializer validated data
                booking_data = serializer.validated_data
                start_dt = booking_data.get('scheduled_date')
                duration_minutes = booking_data.get('duration_minutes', 60)
                from datetime import timedelta as _timedelta
                end_dt = start_dt + _timedelta(minutes=duration_minutes)

                # Query the Teacher object using teacher_id from booking_data
                from users.models import Teacher
                teacher_id = booking_data.get('teacher_id')
                teacher = Teacher.objects.filter(pk=teacher_id).first()

                student_name = self.request.user.get_full_name() or self.request.user.username
                teacher_name = teacher.user.get_full_name() if (teacher and teacher.user) else 'Teacher'

                # Build attendees list safely
                attendees = []
                if self.request.user.email:
                    attendees.append({'email': self.request.user.email})
                if teacher and teacher.user and teacher.user.email:
                    attendees.append({'email': teacher.user.email})

                event_body = {
                    'summary': f'Muallim Session: {student_name} with {teacher_name}',
                    'start': {
                        'dateTime': start_dt.isoformat(),
                        'timeZone': 'UTC',
                    },
                    'end': {
                        'dateTime': end_dt.isoformat(),
                        'timeZone': 'UTC',
                    },
                    # Inviting teacher & student as attendees so they can join
                    # the Google Meet directly without needing the host to admit them.
                    'attendees': attendees,
                    'conferenceData': {
                        'createRequest': {
                            'requestId': f"muallim-{uuid.uuid4().hex}",
                            'conferenceSolutionKey': {'type': 'hangoutsMeet'},
                        }
                    },
                }


                created_event = service.events().insert(
                    calendarId=django_settings.GOOGLE_CALENDAR_ID,
                    body=event_body,
                    conferenceDataVersion=1,
                ).execute()

                # Extract the real Google Meet link from the API response
                entry_points = created_event.get('conferenceData', {}).get('entryPoints', [])
                for ep in entry_points:
                    if ep.get('entryPointType') == 'video':
                        meeting_link = ep.get('uri')
                        break

            except Exception as e:
                print(f"[Google Meet] Failed to create meeting via Calendar API: {e}")

            # Fallback: if Google API fails for any reason, use Jitsi so booking still works
            if not meeting_link:
                room_id = uuid.uuid4().hex[:16]
                meeting_link = f"https://meet.jit.si/Muallim-{room_id}"

        
        booking = serializer.save(
            student=self.request.user, 
            status='pending', 
            meeting_link=meeting_link
        )
        
        # Create corresponding mock payment record (mock escrow / holding_mock)
        amount = booking.amount
        commission = amount * Decimal('0.12')
        teacher_earns = amount - commission
        
        Payment.objects.create(
            booking=booking,
            student=self.request.user,
            teacher=booking.teacher,
            amount=amount,
            commission=commission,
            teacher_earns=teacher_earns,
            payment_method='mock',
            payment_status='holding_mock',
            transaction_id=f"mock_tx_{uuid.uuid4().hex[:12]}",
            completed_at=timezone.now()
        )

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def approve(self, request, pk=None):
        booking = self.get_object()
        # Verify the current user is the teacher of this booking
        if booking.teacher.user != request.user:
            return Response({'detail': 'Only the assigned teacher can approve this booking.'}, status=status.HTTP_403_FORBIDDEN)
        
        if booking.status != 'pending':
            return Response({'detail': f'Cannot approve booking with status: {booking.status}'}, status=status.HTTP_400_BAD_REQUEST)
        
        booking.status = 'approved'
        booking.save()
        
        if hasattr(booking, 'payment'):
            payment = booking.payment
            payment.payment_status = 'holding_mock'
            payment.save()
            
        return Response(BookingSerializer(booking, context={'request': request}).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def reject(self, request, pk=None):
        booking = self.get_object()
        # Verify the current user is the teacher of this booking
        if booking.teacher.user != request.user:
            return Response({'detail': 'Only the assigned teacher can reject this booking.'}, status=status.HTTP_403_FORBIDDEN)
        
        if booking.status != 'pending':
            return Response({'detail': f'Cannot reject booking with status: {booking.status}'}, status=status.HTTP_400_BAD_REQUEST)
        
        booking.status = 'rejected'
        booking.save()
        
        if hasattr(booking, 'payment'):
            payment = booking.payment
            payment.payment_status = 'refunded_mock'
            payment.save()
            
        return Response(BookingSerializer(booking, context={'request': request}).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def cancel(self, request, pk=None):
        booking = self.get_object()
        user = request.user
        
        # Verify the current user is either the student or the teacher of this booking
        if booking.student != user and booking.teacher.user != user:
            return Response({'detail': 'Only the student or assigned teacher can cancel this booking.'}, status=status.HTTP_403_FORBIDDEN)
        
        # Verify status is one of upcoming/cancellable statuses
        if booking.status not in ['pending', 'approved', 'confirmed']:
            return Response({'detail': f'Cannot cancel booking with status: {booking.status}'}, status=status.HTTP_400_BAD_REQUEST)
        
        from decimal import Decimal
        if user == booking.student:
            booking.cancellation_fee = booking.amount * Decimal('0.25')
            booking.refund_amount = booking.amount - booking.cancellation_fee
        else:
            booking.cancellation_fee = Decimal('0.00')
            booking.refund_amount = booking.amount
            
        booking.status = 'cancelled'
        booking.save()
        
        if hasattr(booking, 'payment'):
            payment = booking.payment
            payment.payment_status = 'refunded_mock'
            payment.save()
            
        return Response(BookingSerializer(booking, context={'request': request}).data)


    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def start_session(self, request, pk=None):
        booking = self.get_object()
        user = request.user
        
        # Verify user is either the teacher or student of this booking
        if booking.teacher.user != user and booking.student != user:
            return Response({'detail': 'Only the student or assigned teacher can start this session.'}, status=status.HTTP_403_FORBIDDEN)
            
        if booking.status not in ['approved', 'confirmed']:
            return Response({'detail': 'This session cannot be started.'}, status=status.HTTP_400_BAD_REQUEST)
            
        if user == booking.teacher.user:
            booking.session_start_tutor = timezone.now()
        elif user == booking.student:
            booking.session_start_student = timezone.now()
            
        if booking.session_start_tutor and booking.session_start_student:
            booking.session_started_at = timezone.now()
            booking.status = 'confirmed'
            
        booking.save()
        return Response(BookingSerializer(booking, context={'request': request}).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def end_session(self, request, pk=None):
        booking = self.get_object()
        user = request.user
        
        # Verify user is either the teacher or student of this booking
        if booking.teacher.user != user and booking.student != user:
            return Response({'detail': 'Only the student or assigned teacher can end this session.'}, status=status.HTTP_403_FORBIDDEN)
            
        if not booking.session_started_at:
            return Response({'detail': 'Session has not started yet.'}, status=status.HTTP_400_BAD_REQUEST)
            
        if user == booking.teacher.user:
            booking.session_end_tutor = timezone.now()
        elif user == booking.student:
            booking.session_end_student = timezone.now()
            
        if booking.session_end_tutor and booking.session_end_student:
            booking.session_ended_at = timezone.now()
            booking.status = 'completed'
            booking.completed_at = timezone.now()
            
            # Calculate duration and overtime
            duration_sec = (booking.session_ended_at - booking.session_started_at).total_seconds()
            duration_mins = duration_sec / 60.0
            
            if duration_mins > booking.duration_minutes:
                overtime_mins = Decimal(str(duration_mins)) - Decimal(str(booking.duration_minutes))
                rate_per_min = Decimal(str(booking.amount)) / Decimal(str(booking.duration_minutes))
                extra = rate_per_min * overtime_mins
                booking.extra_amount = Decimal(round(extra, 2))
                booking.extra_payment_status = 'pending'
            else:
                booking.extra_amount = Decimal('0.00')
                booking.extra_payment_status = 'completed' # no payment needed

            # Release the main booking escrow payment
            if hasattr(booking, 'payment'):
                payment = booking.payment
                payment.payment_status = 'released_mock'
                payment.save()
                
        booking.save()
        return Response(BookingSerializer(booking, context={'request': request}).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def pay_extra(self, request, pk=None):
        booking = self.get_object()
        user = request.user
        
        # Verify current user is the student of this booking
        if booking.student != user:
            return Response({'detail': 'Only the student can pay for overtime charges.'}, status=status.HTTP_403_FORBIDDEN)
            
        if booking.extra_amount <= 0:
            return Response({'detail': 'No overtime charge recorded for this session.'}, status=status.HTTP_400_BAD_REQUEST)
            
        if booking.extra_payment_status == 'completed':
            return Response({'detail': 'Overtime charge is already paid.'}, status=status.HTTP_400_BAD_REQUEST)
            
        booking.extra_payment_status = 'completed'
        booking.save()
        return Response(BookingSerializer(booking, context={'request': request}).data)
