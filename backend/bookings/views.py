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
from rest_framework.pagination import PageNumberPagination
from .models import Booking, Payment, Dispute
from users.models import Teacher
from .serializers import BookingSerializer
from users.permissions import IsEmailVerified, IsNotSuspended

class BookingPagination(PageNumberPagination):
    page_size = 5
    page_size_query_param = 'page_size'
    max_page_size = 100

class BookingViewSet(rf_viewsets.ModelViewSet):
    """ViewSet for bookings. Creation blocked for unverified or suspended users."""
    serializer_class = BookingSerializer
    queryset = Booking.objects.all()
    permission_classes = [IsAuthenticated]
    pagination_class = BookingPagination

    def get_queryset(self):
        user = self.request.user
        qs = Booking.objects.select_related('teacher__user', 'student')
        if user.is_staff or user.is_superuser:
            pass
        else:
            role = self.request.query_params.get('role')
            if role == 'student':
                qs = qs.filter(student=user)
            elif role == 'teacher':
                if hasattr(user, 'teacher_profile'):
                    qs = qs.filter(teacher__user=user)
                else:
                    qs = qs.none()
            else:
                if hasattr(user, 'teacher_profile'):
                    from django.db.models import Q
                    qs = qs.filter(Q(teacher__user=user) | Q(student=user))
                else:
                    qs = qs.filter(student=user)

        # Apply status filtering (Admin)
        status_param = self.request.query_params.get('status')
        if status_param and status_param != 'all':
            if status_param == 'upcoming':
                qs = qs.filter(status__in=['pending', 'approved', 'confirmed'])
            else:
                qs = qs.filter(status=status_param)

        # Apply tab filtering (Student/Teacher Dashboards)
        tab = self.request.query_params.get('tab')
        if tab:
            now = timezone.now()
            from datetime import timedelta
            
            # Evaluate current queryset in memory to filter by timedelta
            all_bookings = list(qs)
            filtered_ids = []
            
            for b in all_bookings:
                session_end = b.scheduled_date + timedelta(minutes=b.duration_minutes)
                has_passed = session_end < now
                
                is_confirmed_or_pending = b.status in ['confirmed', 'pending', 'approved']
                is_active = is_confirmed_or_pending and not has_passed
                
                if tab == 'upcoming' and is_active:
                    filtered_ids.append(b.id)
                elif tab == 'completed' and b.status == 'completed':
                    filtered_ids.append(b.id)
                elif tab == 'rejected' and b.status == 'rejected':
                    filtered_ids.append(b.id)
                elif tab == 'expired' and b.status == 'expired':
                    filtered_ids.append(b.id)
                elif tab == 'past':
                    if b.status == 'cancelled' or (is_confirmed_or_pending and has_passed):
                        filtered_ids.append(b.id)
            
            qs = qs.filter(id__in=filtered_ids)
            if tab == 'upcoming':
                qs = qs.order_by('scheduled_date')
            else:
                qs = qs.order_by('-scheduled_date')
        else:
            # Default ordering
            qs = qs.order_by('-scheduled_date')

        return qs

    def get_permissions(self):
        perms = super().get_permissions()
        # add extra permissions for create
        if self.action == 'create':
            perms.append(IsEmailVerified())
            perms.append(IsNotSuspended())
        return perms

    def perform_create(self, serializer):
        import uuid
        from decimal import Decimal
        from django.utils import timezone
        from .models import Payment
        
        booking = serializer.save(
            student=self.request.user, 
            status='pending', 
            meeting_link=None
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
        
        # Send push notification to teacher
        try:
            from notifications.fcm import send_push_notification
            send_push_notification(
                user=booking.teacher.user,
                title="New Booking Request",
                body=f"You have a new booking request for {booking.subject} from {booking.student.get_full_name() or booking.student.username}.",
                data={"booking_id": booking.id}
            )
        except Exception as push_err:
            print(f"[FCM Notification] Failed to send: {push_err}")

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def approve(self, request, pk=None):
        booking = self.get_object()
        # Verify the current user is the teacher of this booking
        if booking.teacher.user != request.user:
            return Response({'detail': 'Only the assigned teacher can approve this booking.'}, status=status.HTTP_403_FORBIDDEN)
        
        if booking.status != 'pending':
            return Response({'detail': f'Cannot approve booking with status: {booking.status}'}, status=status.HTTP_400_BAD_REQUEST)
        
        booking.status = 'approved'
        
        meeting_success = True
        # Try to generate meeting link if remote
        if booking.tutoring_mode == 'remote':
            from .utils import generate_meeting_link_for_booking
            meeting_link, success = generate_meeting_link_for_booking(booking)
            booking.meeting_link = meeting_link
            if not success:
                meeting_success = False
        
        booking.save()
        
        if hasattr(booking, 'payment'):
            payment = booking.payment
            payment.payment_status = 'holding_mock'
            payment.save()

        # Send push notification to student
        try:
            from notifications.fcm import send_push_notification
            send_push_notification(
                user=booking.student,
                title="Booking Approved 🎉",
                body=f"Your booking for {booking.subject} with {booking.teacher.user.get_full_name() or booking.teacher.user.username} has been approved.",
                data={"booking_id": booking.id}
            )
        except Exception as push_err:
            print(f"[FCM Notification] Failed to send: {push_err}")

        # Send confirmation email notifications
        from django.core.mail import send_mail
        from django.conf import settings
        
        student_email = booking.student.email
        teacher_email = booking.teacher.user.email
        student_name = booking.student.get_full_name() or booking.student.username
        teacher_name = booking.teacher.user.get_full_name() or booking.teacher.user.username
        date_str = booking.scheduled_date.strftime('%Y-%m-%d %H:%M UTC')
        
        subject = f"Muallim Booking Confirmed: {booking.subject}"
        
        if booking.tutoring_mode == 'remote':
            if meeting_success:
                html_message = f"""
                <html>
                    <body>
                        <h2>Your Muallim Session has been Confirmed!</h2>
                        <p>Hello,</p>
                        <p>Your online tutoring session has been approved and confirmed.</p>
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
            else:
                html_message = f"""
                <html>
                    <body>
                        <h2>Your Muallim Session has been Confirmed!</h2>
                        <p>Hello,</p>
                        <p>Your online tutoring session has been approved and confirmed.</p>
                        <h3>Session Details:</h3>
                        <ul>
                            <li><strong>Subject:</strong> {booking.subject}</li>
                            <li><strong>Teacher:</strong> {teacher_name}</li>
                            <li><strong>Student:</strong> {student_name}</li>
                            <li><strong>Scheduled Date & Time:</strong> {date_str}</li>
                            <li><strong>Duration:</strong> {booking.duration_minutes} minutes</li>
                            <li><strong>Meeting Link (Jitsi Fallback):</strong> <a href="{booking.meeting_link}">{booking.meeting_link}</a></li>
                        </ul>
                        <p><strong>Note:</strong> We encountered a temporary technical glitch generating your Google Meet link. A fallback Jitsi link has been provided above so you can still join the session. Our administrators have been notified and will update it if necessary.</p>
                        <p>Best regards,<br/>The Muallim Team</p>
                    </body>
                </html>
                """
                text_message = f"Your Muallim session ({booking.subject}) on {date_str} has been confirmed. Note: There was a technical glitch generating your Google Meet link, so a fallback Jitsi link was created: {booking.meeting_link}"
        else:
            # In-Person booking
            html_message = f"""
            <html>
                <body>
                    <h2>Your Muallim Session has been Confirmed!</h2>
                    <p>Hello,</p>
                    <p>Your In-Person tutoring session has been approved and confirmed.</p>
                    <h3>Session Details:</h3>
                    <ul>
                        <li><strong>Subject:</strong> {booking.subject}</li>
                        <li><strong>Teacher:</strong> {teacher_name}</li>
                        <li><strong>Student:</strong> {student_name}</li>
                        <li><strong>Scheduled Date & Time:</strong> {date_str}</li>
                        <li><strong>Duration:</strong> {booking.duration_minutes} minutes</li>
                        <li><strong>Location/Address:</strong> {booking.student_address or 'Not Provided'}</li>
                    </ul>
                    <p>Best regards,<br/>The Muallim Team</p>
                </body>
            </html>
            """
            text_message = f"Your Muallim session ({booking.subject}) on {date_str} has been confirmed. Location: {booking.student_address or 'Not Provided'}"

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
                print(f"[Email Notification] Failed to send confirmation email: {mail_err}")
            
        return Response(BookingSerializer(booking, context={'request': request}).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def reject(self, request, pk=None):
        booking = self.get_object()
        # Verify the current user is the teacher of this booking
        if booking.teacher.user != request.user:
            return Response({'detail': 'Only the assigned teacher can reject this booking.'}, status=status.HTTP_403_FORBIDDEN)
        
        if booking.status != 'pending':
            return Response({'detail': f'Cannot reject booking with status: {booking.status}'}, status=status.HTTP_400_BAD_REQUEST)
        
        reason = request.data.get('reason', '')
        booking.status = 'rejected'
        booking.rejection_reason = reason
        booking.meeting_link = ''
        booking.save()
        
        if hasattr(booking, 'payment'):
            payment = booking.payment
            payment.payment_status = 'refunded_mock'
            payment.save()
            
        # Send push notification to student
        try:
            from notifications.fcm import send_push_notification
            send_push_notification(
                user=booking.student,
                title="Booking Rejected",
                body=f"Your booking request for {booking.subject} was declined by the teacher.",
                data={"booking_id": booking.id}
            )
        except Exception as push_err:
            print(f"[FCM Notification] Failed to send: {push_err}")
            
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
        from django.conf import settings
        
        # Calculate lead time before scheduled session
        time_diff = booking.scheduled_date - timezone.now()
        is_before_24h = time_diff.total_seconds() > 24 * 3600
        
        if user == booking.student:
            if is_before_24h:
                # Full refund
                booking.cancellation_fee = Decimal('0.00')
                booking.refund_amount = booking.amount
            else:
                # Cancellation fee applies
                fee_percent = getattr(settings, 'STUDENT_CANCEL_FEE_PERCENT', 25)
                booking.cancellation_fee = booking.amount * Decimal(str(fee_percent)) / Decimal('100.00')
                booking.refund_amount = booking.amount - booking.cancellation_fee
        else:
            # Teacher cancels: always full refund to student
            booking.cancellation_fee = Decimal('0.00')
            booking.refund_amount = booking.amount
            
        booking.status = 'cancelled'
        booking.meeting_link = ''
        booking.save()
        
        if hasattr(booking, 'payment'):
            payment = booking.payment
            if user == booking.student and not is_before_24h:
                # Payment is released to teacher (cancellation fee portion)
                payment.payment_status = 'released_mock'
                payment.amount = booking.cancellation_fee
                payment.commission = booking.cancellation_fee * Decimal('0.12')
                payment.teacher_earns = booking.cancellation_fee - payment.commission
            else:
                # Full refund to student
                payment.payment_status = 'refunded_mock'
            payment.save()
            
        # Send push notification to the other party
        try:
            from notifications.fcm import send_push_notification
            other_party = booking.teacher.user if user == booking.student else booking.student
            send_push_notification(
                user=other_party,
                title="Booking Cancelled",
                body=f"The booking for {booking.subject} scheduled for {booking.scheduled_date.strftime('%Y-%m-%d %H:%M')} has been cancelled.",
                data={"booking_id": booking.id}
            )
        except Exception as push_err:
            print(f"[FCM Notification] Failed to send: {push_err}")
            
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

        # Enforce timing checks: allow starting 5 minutes before scheduled date up until the relaxation limit
        from django.conf import settings
        from django.utils import timezone
        now = timezone.now()
        relaxation_hours = getattr(settings, 'SESSION_RELAXATION_HOURS', 6)
        relaxation_seconds = relaxation_hours * 3600

        if booking.scheduled_date:
            time_diff = (now - booking.scheduled_date).total_seconds()
            if time_diff < -300:
                return Response({'detail': 'You cannot start this session yet.'}, status=status.HTTP_400_BAD_REQUEST)
            if time_diff > relaxation_seconds:
                return Response({'detail': 'This session has expired and can no longer be started.'}, status=status.HTTP_400_BAD_REQUEST)
            
        if user == booking.teacher.user:
            booking.session_start_tutor = timezone.now()
            # Notify student
            try:
                from notifications.fcm import send_push_notification
                send_push_notification(
                    user=booking.student,
                    title="Session Has Started! 🎥",
                    body=f"Your tutor {user.get_full_name() or user.username} has started the session. Join now!",
                    data={"booking_id": booking.id}
                )
            except Exception as push_err:
                print(f"[FCM Notification] Failed to send to student: {push_err}")
        elif user == booking.student:
            booking.session_start_student = timezone.now()
            # Notify tutor
            try:
                from notifications.fcm import send_push_notification
                send_push_notification(
                    user=booking.teacher.user,
                    title="Student Joined Session 👤",
                    body=f"Your student {user.get_full_name() or user.username} has joined the session.",
                    data={"booking_id": booking.id}
                )
            except Exception as push_err:
                print(f"[FCM Notification] Failed to send to tutor: {push_err}")
            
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
    def complete(self, request, pk=None):
        booking = self.get_object()
        user = request.user
        
        # Verify the current user is the teacher of this booking
        if booking.teacher.user != user:
            return Response({'detail': 'Only the assigned teacher can mark this session as completed.'}, status=status.HTTP_403_FORBIDDEN)
            
        if booking.is_disputed:
            return Response({'detail': 'Cannot complete booking or release payout: This booking is currently disputed.'}, status=status.HTTP_400_BAD_REQUEST)
            
        if booking.status not in ['approved', 'confirmed']:
            if booking.status == 'completed':
                return Response({'detail': 'This session is already marked as completed.'}, status=status.HTTP_400_BAD_REQUEST)
            return Response({'detail': f'Cannot mark booking with status {booking.status} as completed.'}, status=status.HTTP_400_BAD_REQUEST)

        if booking.scheduled_date > timezone.now():
            return Response({'detail': 'Cannot complete a booking before its scheduled start time.'}, status=status.HTTP_400_BAD_REQUEST)

        booking.status = 'completed'
        booking.completed_at = timezone.now()

        if not booking.session_started_at:
            booking.session_started_at = booking.scheduled_date
        if not booking.session_ended_at:
            from datetime import timedelta
            booking.session_ended_at = booking.session_started_at + timedelta(minutes=booking.duration_minutes)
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

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def force_cancel(self, request, pk=None):
        booking = self.get_object()
        user = request.user
        if not (user.is_staff or user.is_superuser):
            return Response({'detail': 'Only administrators can force-cancel bookings.'}, status=status.HTTP_403_FORBIDDEN)
            
        if booking.status == 'completed':
            return Response({'detail': 'Completed bookings cannot be cancelled.'}, status=status.HTTP_400_BAD_REQUEST)
            
        reason = request.data.get('reason', '')
        if not reason or not reason.strip():
            return Response({'detail': 'A reason for force-cancellation is required.'}, status=status.HTTP_400_BAD_REQUEST)
            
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
            details=f"Force-cancelled booking. Reason: {reason}"
        )
        
        if hasattr(booking, 'payment'):
            payment = booking.payment
            payment.payment_status = 'refunded_mock'
            payment.save()
            
        return Response(BookingSerializer(booking, context={'request': request}).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def report_teacher_no_show(self, request, pk=None):
        booking = self.get_object()
        user = request.user
        
        # Only the student can report teacher no-show
        if booking.student != user:
            return Response({'detail': 'Only the student can report a teacher no-show.'}, status=status.HTTP_403_FORBIDDEN)
            
        if booking.status not in ['approved', 'confirmed']:
            return Response({'detail': f'Cannot report no-show for booking with status: {booking.status}'}, status=status.HTTP_400_BAD_REQUEST)

        if booking.scheduled_date > timezone.now():
            return Response({'detail': 'Cannot report a no-show before the scheduled start time.'}, status=status.HTTP_400_BAD_REQUEST)

        from decimal import Decimal
        booking.status = 'no_show'
        booking.no_show_by = 'teacher'
        booking.is_disputed = True
        booking.refund_amount = booking.amount
        booking.cancellation_fee = Decimal('0.00')
        booking.save()
        
        # Auto-create Dispute record
        from bookings.models import Dispute
        Dispute.objects.get_or_create(
            booking=booking,
            defaults={
                'student': booking.student,
                'title': f"Teacher No Show - Booking #{booking.id}",
                'description': "Student reported that the teacher did not show up for the scheduled session.",
                'status': 'open'
            }
        )
        
        # Reputation penalty for teacher: deduct 15 points
        teacher = booking.teacher
        teacher.reputation_score = max(0, teacher.reputation_score - 15)
        teacher.save()
        
        if hasattr(booking, 'payment'):
            payment = booking.payment
            payment.payment_status = 'refunded_mock'
            payment.save()
            
        return Response(BookingSerializer(booking, context={'request': request}).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def report_student_no_show(self, request, pk=None):
        booking = self.get_object()
        user = request.user
        
        # Only the assigned teacher can report student no-show
        if booking.teacher.user != user:
            return Response({'detail': 'Only the teacher can report a student no-show.'}, status=status.HTTP_403_FORBIDDEN)
            
        if booking.status not in ['approved', 'confirmed']:
            return Response({'detail': f'Cannot report no-show for booking with status: {booking.status}'}, status=status.HTTP_400_BAD_REQUEST)

        if booking.scheduled_date > timezone.now():
            return Response({'detail': 'Cannot report a no-show before the scheduled start time.'}, status=status.HTTP_400_BAD_REQUEST)

        from decimal import Decimal
        booking.status = 'no_show'
        booking.no_show_by = 'student'
        booking.cancellation_fee = booking.amount
        booking.refund_amount = Decimal('0.00')
        booking.save()
        
        # Release payment to teacher
        if hasattr(booking, 'payment'):
            payment = booking.payment
            payment.payment_status = 'released_mock'
            payment.save()
            
        return Response(BookingSerializer(booking, context={'request': request}).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def admin_override_no_show(self, request, pk=None):
        booking = self.get_object()
        user = request.user
        
        # Only admin/staff can override
        if not (user.is_staff or user.is_superuser):
            return Response({'detail': 'Only administrators can override a student no-show outcome.'}, status=status.HTTP_403_FORBIDDEN)
            
        if booking.status != 'no_show' or booking.no_show_by != 'student':
            return Response({'detail': 'Can only override booking status when it is a student no-show.'}, status=status.HTTP_400_BAD_REQUEST)
            
        from decimal import Decimal
        booking.refund_amount = booking.amount
        booking.cancellation_fee = Decimal('0.00')
        booking.save()
        
        # Refund student instead
        if hasattr(booking, 'payment'):
            payment = booking.payment
            payment.payment_status = 'refunded_mock'
            # Reset values to original for reference
            payment.amount = booking.amount
            payment.commission = Decimal('0.00')
            payment.teacher_earns = Decimal('0.00')
            payment.save()
            
        return Response(BookingSerializer(booking, context={'request': request}).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def admin_toggle_dispute(self, request, pk=None):
        booking = self.get_object()
        user = request.user
        
        # Only admin/staff can toggle dispute
        if not (user.is_staff or user.is_superuser):
            return Response({'detail': 'Only administrators can flag or resolve disputes.'}, status=status.HTTP_403_FORBIDDEN)
            
        booking.is_disputed = not booking.is_disputed
        booking.save()
        
        from bookings.models import Dispute, AuditLog
        if booking.is_disputed:
            Dispute.objects.get_or_create(
                booking=booking,
                defaults={
                    'student': booking.student,
                    'title': f"Dispute Toggled by Admin - Booking #{booking.id}",
                    'description': "Admin flagged this booking as disputed.",
                    'status': 'open'
                }
            )
            AuditLog.objects.create(
                admin=request.user,
                action='flag_dispute',
                target=f"Booking #{booking.id}",
                details="Admin flagged booking as disputed."
            )
        else:
            # If dispute resolved/untoggled, mark any open dispute as resolved
            Dispute.objects.filter(booking=booking, status__in=['open', 'in_review']).update(status='resolved')
            AuditLog.objects.create(
                admin=request.user,
                action='resolve_dispute',
                target=f"Booking #{booking.id}",
                details="Admin resolved/untoggled dispute status on booking."
            )
            
        return Response(BookingSerializer(booking, context={'request': request}).data)

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def student_metrics(self, request):
        user = request.user
        student_bookings = Booking.objects.filter(student=user)
        completed_bookings = student_bookings.filter(status='completed')
        
        # Completed sessions count
        completed_count = completed_bookings.count()
        
        # Hours learned (sum of duration_minutes / 60)
        from django.db.models import Sum
        total_duration = completed_bookings.aggregate(total=Sum('duration_minutes'))['total'] or 0
        hours_learned = round(float(total_duration) / 60.0, 2)
        
        # Subjects studied count
        subjects_studied = student_bookings.values_list('subject', flat=True).distinct().count()
        
        # Average rating given (average rating of reviews this student has written)
        from reviews.models import Review
        student_reviews = Review.objects.filter(student=user)
        avg_rating = student_reviews.aggregate(avg=Sum('rating'))['avg'] or 0.0
        if student_reviews.count() > 0:
            avg_rating = round(float(avg_rating) / student_reviews.count(), 2)
        else:
            avg_rating = 0.0
            
        return Response({
            'completed_sessions': completed_count,
            'hours_learned': hours_learned,
            'subjects_studied': subjects_studied,
            'avg_rating_given': avg_rating
        })

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def teacher_metrics(self, request):
        user = request.user
        if not hasattr(user, 'teacher_profile'):
            return Response({'detail': 'Only teachers can access teacher metrics.'}, status=status.HTTP_400_BAD_REQUEST)
            
        teacher = user.teacher_profile
        teacher_bookings = Booking.objects.filter(teacher=teacher)
        completed_bookings = teacher_bookings.filter(status='completed')
        
        # Lessons completed
        completed_count = completed_bookings.count()
        
        # Reputation score
        reputation_score = teacher.reputation_score
        
        # Average rating
        rating = teacher.rating
        
        # Total earnings (sum of payment.teacher_earns from completed bookings)
        from django.db.models import Sum
        total_earnings = Decimal('0.00')
        for booking in completed_bookings:
            if hasattr(booking, 'payment') and booking.payment.payment_status == 'released_mock':
                total_earnings += booking.payment.teacher_earns
            else:
                total_earnings += booking.amount * Decimal('0.88')
                
        # Unique students count (count of distinct students who have completed bookings with this teacher)
        unique_students_count = completed_bookings.values('student').distinct().count()

        # Upcoming sessions (count of bookings where status in ['approved', 'confirmed', 'pending'])
        upcoming_count = teacher_bookings.filter(status__in=['approved', 'confirmed', 'pending']).count()
        
        # Monthly earnings (earnings from completed bookings in the current calendar month)
        now = timezone.now()
        current_month_bookings = completed_bookings.filter(completed_at__year=now.year, completed_at__month=now.month)
        monthly_earnings = Decimal('0.00')
        for booking in current_month_bookings:
            if hasattr(booking, 'payment') and booking.payment.payment_status == 'released_mock':
                monthly_earnings += booking.payment.teacher_earns
            else:
                monthly_earnings += booking.amount * Decimal('0.88')
                
        return Response({
            'lessons_completed': completed_count,
            'reputation_score': reputation_score,
            'rating': rating,
            'total_earnings': float(round(total_earnings, 2)),
            'upcoming_sessions': upcoming_count,
            'monthly_earnings': float(round(monthly_earnings, 2)),
            'unique_students': unique_students_count
        })

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def admin_metrics(self, request):
        user = request.user
        if not (user.is_staff or user.is_superuser):
            return Response({'detail': 'Only administrators can access admin metrics.'}, status=status.HTTP_403_FORBIDDEN)
            
        start_date_str = request.query_params.get('start_date')
        end_date_str = request.query_params.get('end_date')
        
        bookings_qs = Booking.objects.all()
        payments_qs = Payment.objects.all()
        
        from django.utils.dateparse import parse_date, parse_datetime
        from datetime import datetime, time
        
        if start_date_str:
            start_dt = parse_datetime(start_date_str)
            if not start_dt:
                start_d = parse_date(start_date_str)
                if start_d:
                    start_dt = timezone.make_aware(datetime.combine(start_d, time.min))
            if start_dt:
                bookings_qs = bookings_qs.filter(scheduled_date__gte=start_dt)
                payments_qs = payments_qs.filter(created_at__gte=start_dt)
                
        if end_date_str:
            end_dt = parse_datetime(end_date_str)
            if not end_dt:
                end_d = parse_date(end_date_str)
                if end_d:
                    end_dt = timezone.make_aware(datetime.combine(end_d, time.max))
            if end_dt:
                bookings_qs = bookings_qs.filter(scheduled_date__lte=end_dt)
                payments_qs = payments_qs.filter(created_at__lte=end_dt)
                
        # 1. Sessions booked vs completed
        sessions_booked = bookings_qs.count()
        sessions_completed = bookings_qs.filter(status='completed').count()
        
        # 2. Cancellation rate
        sessions_cancelled = bookings_qs.filter(status='cancelled').count()
        cancellation_rate = 0.0
        if sessions_booked > 0:
            cancellation_rate = round((sessions_cancelled / sessions_booked) * 100.0, 2)
            
        # 3. Gross volume (AED)
        from django.db.models import Sum
        gross_volume_payments = payments_qs.exclude(payment_status__in=['failed', 'failed_mock']).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
        gross_volume_bookings = bookings_qs.exclude(status__in=['rejected']).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
        gross_extra_bookings = bookings_qs.filter(extra_payment_status='completed').aggregate(total=Sum('extra_amount'))['total'] or Decimal('0.00')
        
        gross_volume = float(round(gross_volume_payments, 2))
        
        # 4. Platform revenue (fees collected)
        platform_revenue = payments_qs.exclude(payment_status__in=['failed', 'failed_mock']).aggregate(total=Sum('commission'))['total'] or Decimal('0.00')
        
        # 5. Pending teacher payouts vs paid payouts
        paid_payouts = payments_qs.filter(payment_status='released_mock').aggregate(total=Sum('teacher_earns'))['total'] or Decimal('0.00')
        pending_payouts = payments_qs.filter(payment_status='holding_mock').aggregate(total=Sum('teacher_earns'))['total'] or Decimal('0.00')
        
        return Response({
            'sessions_booked': sessions_booked,
            'sessions_completed': sessions_completed,
            'sessions_cancelled': sessions_cancelled,
            'cancellation_rate': cancellation_rate,
            'gross_volume': gross_volume,
            'gross_volume_bookings': float(round(gross_volume_bookings + gross_extra_bookings, 2)),
            'platform_revenue': float(round(platform_revenue, 2)),
            'paid_payouts': float(round(paid_payouts, 2)),
            'pending_payouts': float(round(pending_payouts, 2)),
        })
