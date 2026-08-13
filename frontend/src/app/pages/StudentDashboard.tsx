import { useState, useEffect } from 'react';
import { Link } from 'react-router';
import { Calendar, MessageSquare, BookOpen, Clock, Star, ExternalLink, ArrowRight, TrendingUp, CreditCard, Shield, X, XCircle } from 'lucide-react';
import { Navbar } from '../components/Navbar';
import { Footer } from '../components/Footer';
import { getProfile } from '../../api/profile';
import { getMyBookings, startSession, endSession, payExtraFee, cancelBooking, reportTeacherNoShow, getStudentMetrics } from '../../api/availability';
import { getThreads } from '../../api/chat';
import { submitReview, updateReview } from '../../api/reviews';
import defaultAvatar from '@/assets/def_avatar.avif';
import { formatSlotTime, DEFAULT_TIMEZONE } from '../../utils/preferences';

function getGreeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return 'Good morning';
  if (hour < 17) return 'Good afternoon';
  return 'Good evening';
}

const formatMessageTime = (ts: string) => {
  if (!ts) return '';
  const d = new Date(ts);
  const now = new Date();
  const diffMs = now.getTime() - d.getTime();
  const diffMins = Math.floor(diffMs / (60 * 1000));
  const diffHours = Math.floor(diffMs / (60 * 60 * 1000));
  
  if (diffMins < 1) return 'Just now';
  if (diffMins < 60) return `${diffMins}m ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  return d.toLocaleDateString('en-AE', { day: 'numeric', month: 'short' });
};

export function StudentDashboard() {
  const [activeTab, setActiveTab] = useState<'upcoming' | 'completed' | 'past' | 'rejected' | 'expired'>('upcoming');
  const [userName, setUserName] = useState('');
  const [userAvatar, setUserAvatar] = useState(defaultAvatar);
  const [userTimezone, setUserTimezone] = useState(DEFAULT_TIMEZONE);
  const [currentBookings, setCurrentBookings] = useState<any[]>([]);
  const [bookingsPage, setBookingsPage] = useState(1);
  const [totalBookingsCount, setTotalBookingsCount] = useState(0);
  const [completedSessionsCount, setCompletedSessionsCount] = useState(0);
  const [selectedSession, setSelectedSession] = useState<any | null>(null);
  const [messagingUserLoading, setMessagingUserLoading] = useState(false);
  const [hoursLearned, setHoursLearned] = useState<string | number>(0);
  const [subjectsCount, setSubjectsCount] = useState(0);
  const [avgRating, setAvgRating] = useState<number>(0);
  const [conversations, setConversations] = useState<any[]>([]);
  const [triggerReload, setTriggerReload] = useState(0);

  const [customDialog, setCustomDialog] = useState<{
    isOpen: boolean;
    type: 'confirm' | 'prompt' | 'alert';
    title: string;
    message: string;
    placeholder?: string;
    inputValue?: string;
    onConfirm: (val?: string) => void;
    onCancel?: () => void;
  } | null>(null);

  const showAlert = (title: string, message: string) => {
    setCustomDialog({
      isOpen: true,
      type: 'alert',
      title,
      message,
      onConfirm: () => setCustomDialog(null),
    });
  };

  const showConfirm = (title: string, message: string, onConfirm: () => void) => {
    setCustomDialog({
      isOpen: true,
      type: 'confirm',
      title,
      message,
      onConfirm: () => {
        onConfirm();
        setCustomDialog(null);
      },
      onCancel: () => setCustomDialog(null),
    });
  };

  const showPrompt = (title: string, message: string, placeholder: string, onConfirm: (val: string) => void) => {
    setCustomDialog({
      isOpen: true,
      type: 'prompt',
      title,
      message,
      placeholder,
      inputValue: '',
      onConfirm: (val) => {
        if (val) onConfirm(val);
        setCustomDialog(null);
      },
      onCancel: () => setCustomDialog(null),
    });
  };

  // States for overtime payment modal
  const [payingExtraBooking, setPayingExtraBooking] = useState<any | null>(null);
  const [extraCardNumber, setExtraCardNumber] = useState('');
  const [extraExpiry, setExtraExpiry] = useState('');
  const [extraCvv, setExtraCvv] = useState('');
  const [isProcessingExtra, setIsProcessingExtra] = useState(false);
  const [extraError, setExtraError] = useState('');

  // States for Review Modal
  const [reviewingSession, setReviewingSession] = useState<any | null>(null);
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewTitle, setReviewTitle] = useState('');
  const [reviewComment, setReviewComment] = useState('');
  const [reviewQuality, setReviewQuality] = useState(5);
  const [reviewCommunication, setReviewCommunication] = useState(5);
  const [reviewPunctuality, setReviewPunctuality] = useState(5);
  const [isSubmittingReview, setIsSubmittingReview] = useState(false);
  const [reviewError, setReviewError] = useState('');

  // Load profile, metrics and chat threads
  useEffect(() => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    (async () => {
      try {
        const profile = await getProfile(token);
        const name = `${profile.first_name || ''} ${profile.last_name || ''}`.trim() || profile.username;
        setUserName(name);
        const pic = (profile as any).profile_picture || (profile as any).profile_picture_url || null;
        if (pic) setUserAvatar(pic);
        const tz = profile.timezone || DEFAULT_TIMEZONE;
        setUserTimezone(tz);

        // Fetch real student metrics from backend
        try {
          const metrics = await getStudentMetrics(token);
          setCompletedSessionsCount(metrics.completed_sessions);
          const hrs = metrics.hours_learned;
          setHoursLearned(hrs % 1 === 0 ? String(Math.round(hrs)) : hrs.toFixed(1));
          setSubjectsCount(metrics.subjects_studied);
          setAvgRating(metrics.avg_rating_given);
        } catch (metricsErr) {
          console.error('Failed to fetch student metrics:', metricsErr);
        }

        // Fetch real conversations
        try {
          const threads = await getThreads(token);
          setConversations(threads);
        } catch (chatErr) {
          console.error('StudentDashboard failed to load conversations:', chatErr);
        }
      } catch (err) {
        console.error('StudentDashboard: failed to load profile data', err);
      }
    })();
  }, [triggerReload]);

  // Load paginated bookings
  useEffect(() => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    (async () => {
      try {
        const res = await getMyBookings(token, 'student', bookingsPage, activeTab);
        setTotalBookingsCount(res.count);
        
        const now = new Date();
        const mapped = res.results.map((b: any) => {
          const sessionStart = new Date(b.scheduled_date);
          const sessionEnd = new Date(sessionStart.getTime() + b.duration_minutes * 60 * 1000);
          const hasPassed = sessionEnd.getTime() < now.getTime();

          const isConfirmedOrPending = b.status === 'confirmed' || b.status === 'pending' || b.status === 'approved';
          const isActive = isConfirmedOrPending && !hasPassed;

          const session = {
            id: String(b.id),
            teacherId: String(b.teacher_id_read || b.teacher_id),
            teacherName: b.teacher_name,
            teacherAvatar: b.teacher_avatar || defaultAvatar,
            studentName: b.student_name,
            studentAvatar: b.student_avatar || defaultAvatar,
            subject: b.subject,
            date: b.scheduled_date,
            time: formatSlotTime(b.scheduled_date, userTimezone),
            duration: b.duration_minutes,
            relaxationHours: Number(b.relaxation_hours || 6),
            status: b.status === 'rejected' ? 'rejected' : (isActive ? 'upcoming' : (b.status === 'completed' ? 'completed' : b.status)),
            realStatus: b.status,
            tutoringMode: b.tutoring_mode,
            studentAddress: b.student_address,
            totalPaid: Number(b.amount),
            meetingLink: b.meeting_link,
            paymentStatus: b.payment_status,
            sessionStartTutor: b.session_start_tutor,
            sessionStartStudent: b.session_start_student,
            sessionStartedAt: b.session_started_at,
            sessionEndTutor: b.session_end_tutor,
            sessionEndStudent: b.session_end_student,
            sessionEndedAt: b.session_ended_at,
            extraAmount: Number(b.extra_amount || 0),
            extraPaymentStatus: b.extra_payment_status,
            isReviewed: b.is_reviewed,
            rating: b.rating,
            reviewDetails: b.review_details,
            rejectionReason: b.rejection_reason,
            description: b.description,
            notes: b.notes,
          };

          if (b.status === 'completed') {
            session.status = 'completed';
          } else if (b.status === 'rejected') {
            session.status = 'rejected';
          } else if (b.status === 'expired') {
            session.status = 'expired';
          } else if (isActive) {
            session.status = 'upcoming';
          } else {
            session.status = b.status === 'cancelled' ? 'cancelled' : 'passed';
          }
          return session;
        });

        setCurrentBookings(mapped);

        setSelectedSession(prev => {
          if (!prev) return null;
          return mapped.find(s => s.id === prev.id) || null;
        });
      } catch (err) {
        console.error('StudentDashboard failed to load bookings:', err);
      }
    })();
  }, [bookingsPage, activeTab, triggerReload, userTimezone]);

  // Reset page when tab changes
  useEffect(() => {
    setBookingsPage(1);
  }, [activeTab]);

  const handleStartSession = async (session: any) => {
    const now = new Date();
    const scheduledTime = new Date(session.date);
    const relaxationHours = session.relaxationHours || 6;
    const endTime = new Date(scheduledTime.getTime() + relaxationHours * 60 * 60 * 1000);
    // Allow starting 5 minutes before scheduled start time
    const startTime = new Date(scheduledTime.getTime() - 5 * 60 * 1000);
    
    if (now < startTime) {
      showAlert('Info', `You cannot start this session yet. Please wait until ${scheduledTime.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}.`);
      return;
    }
    if (now > endTime) {
      showAlert('Error', 'This session has already ended/expired.');
      return;
    }

    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    try {
      await startSession(token, session.id);
      setTriggerReload(prev => prev + 1);
    } catch (err: any) {
      showAlert('Error', err.message || 'Failed to start session.');
    }
  };

  const handleEndSession = async (bookingId: number) => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    try {
      await endSession(token, bookingId);
      setTriggerReload(prev => prev + 1);
    } catch (err: any) {
      showAlert('Error', err.message || 'Failed to end session.');
    }
  };

  const handleCancelBooking = (bookingId: number) => {
    showConfirm(
      'Cancel Booking',
      'Are you sure you want to cancel this booking? The slot will be returned to availability.',
      async () => {
        const token = localStorage.getItem('muallim_access_token');
        if (!token) return;
        try {
          await cancelBooking(token, bookingId);
          setTriggerReload(prev => prev + 1);
          showAlert('Success', 'Booking cancelled successfully.');
        } catch (err: any) {
          showAlert('Error', err.message || 'Failed to cancel booking.');
        }
      }
    );
  };

  const handleReportTeacherNoShow = (bookingId: number) => {
    showConfirm(
      'Report Teacher No-Show',
      'Are you sure you want to report a teacher no-show? This will mark the booking as no-show by teacher, refund your payment, and penalize the teacher.',
      async () => {
        const token = localStorage.getItem('muallim_access_token');
        if (!token) return;
        try {
          await reportTeacherNoShow(token, bookingId);
          setTriggerReload(prev => prev + 1);
          showAlert('Success', 'Teacher no-show reported successfully. Your payment has been fully refunded.');
        } catch (err: any) {
          showAlert('Error', err.message || 'Failed to report teacher no-show.');
        }
      }
    );
  };

  const handlePayExtra = (booking: any) => {
    setPayingExtraBooking(booking);
    setExtraCardNumber('');
    setExtraExpiry('');
    setExtraCvv('');
    setIsProcessingExtra(false);
    setExtraError('');
  };

  const handlePayExtraConfirm = async () => {
    if (!payingExtraBooking) return;
    if (!extraCardNumber.trim() || !extraExpiry.trim() || !extraCvv.trim()) {
      setExtraError('Please fill in all payment details.');
      return;
    }
    setIsProcessingExtra(true);
    setExtraError('');
    const token = localStorage.getItem('muallim_access_token');
    if (!token) {
      setIsProcessingExtra(false);
      return;
    }
    try {
      await payExtraFee(token, Number(payingExtraBooking.id));
      setTriggerReload(prev => prev + 1);
      setPayingExtraBooking(null);
      alert('Overtime fee paid successfully!');
    } catch (err: any) {
      setExtraError(err.message || 'Failed to pay overtime fee.');
    } finally {
      setIsProcessingExtra(false);
    }
  };
  const handleMessageUser = async (targetId: string) => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    setMessagingUserLoading(true);
    try {
      const { startThread } = await import('../../api/chat');
      const thread = await startThread(token, targetId);
      window.location.href = `/messages?threadId=${thread.id}`;
    } catch (err) {
      console.error('Failed to start chat thread:', err);
      showAlert('Error', 'Failed to start chat thread.');
    } finally {
      setMessagingUserLoading(false);
    }
  };

  const handleOpenReview = (session: any) => {
    setReviewingSession(session);
    if (session.reviewDetails) {
      setReviewRating(session.reviewDetails.rating || 5);
      setReviewTitle(session.reviewDetails.title || '');
      setReviewComment(session.reviewDetails.comment || '');
      setReviewQuality(session.reviewDetails.teaching_quality || 5);
      setReviewCommunication(session.reviewDetails.communication || 5);
      setReviewPunctuality(session.reviewDetails.punctuality || 5);
    } else {
      setReviewRating(5);
      setReviewTitle('');
      setReviewComment('');
      setReviewQuality(5);
      setReviewCommunication(5);
      setReviewPunctuality(5);
    }
    setIsSubmittingReview(false);
    setReviewError('');
  };

  const handleReviewSubmit = async () => {
    if (!reviewingSession) return;
    if (!reviewComment.trim()) {
      setReviewError('Please fill out the review description.');
      return;
    }
    setIsSubmittingReview(true);
    setReviewError('');
    const token = localStorage.getItem('muallim_access_token');
    if (!token) {
      setIsSubmittingReview(false);
      return;
    }
    try {
      const payload = {
        booking: Number(reviewingSession.id),
        rating: reviewRating,
        title: reviewComment.substring(0, 100).trim() || 'Session Review',
        comment: reviewComment,
        teaching_quality: reviewQuality,
        communication: reviewCommunication,
        punctuality: reviewPunctuality,
      };

      if (reviewingSession.reviewDetails) {
        await updateReview(token, reviewingSession.reviewDetails.id, payload);
      } else {
        await submitReview(token, payload);
      }
      
      setTriggerReload(prev => prev + 1);
      setReviewingSession(null);
      showAlert('Success', reviewingSession.reviewDetails ? 'Review updated successfully!' : 'Review submitted successfully!');
    } catch (err: any) {
      setReviewError(err.message || 'Failed to submit review.');
    } finally {
      setIsSubmittingReview(false);
    }
  };

  const sessions = currentBookings;

  return (
    <div className="min-h-screen bg-[#F8F6F1]">
      <Navbar isLoggedIn />

      <div className="pt-16">
        {/* Header */}
        <div className="bg-[#0D1B2A]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
            <div className="flex items-center gap-4">
              {userAvatar ? (
                <img src={userAvatar} alt="Profile" className="w-14 h-14 rounded-xl object-cover border-2 border-[#C8962A]/30" />
              ) : (
                <div className="w-14 h-14 rounded-xl bg-[#C8962A] flex items-center justify-center border-2 border-[#C8962A]/30 text-white text-xl" style={{ fontFamily: 'Fraunces, serif', fontWeight: 700 }}>
                  {userName ? userName.charAt(0).toUpperCase() : '?'}
                </div>
              )}
              <div>
                <p className="text-[#9CA3AF] text-sm">{getGreeting()},</p>
                <h1 className="text-white" style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.75rem' }}>
                  {userName || 'Student'}
                </h1>
              </div>
              <div className="ml-auto">
                <Link to="/search" className="inline-flex items-center gap-2 bg-[#C8962A] hover:bg-[#b8851f] text-white px-5 py-2.5 rounded-xl text-sm transition-colors" style={{ fontWeight: 600 }}>
                  Find a Teacher <ArrowRight className="w-4 h-4" />
                </Link>
              </div>
            </div>
          </div>
        </div>

        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          {/* Stats */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
            {[
              { icon: BookOpen, label: 'Sessions Completed', value: String(completedSessionsCount), color: '#C8962A' },
              { icon: Clock, label: 'Hours Learned', value: `${hoursLearned}h`, color: '#0D1B2A' },
              { icon: Star, label: 'Avg. Rating Given', value: avgRating > 0 ? avgRating.toFixed(1) : 'N/A', color: '#C8962A' },
              { icon: TrendingUp, label: 'Subjects Studied', value: String(subjectsCount), color: '#0D1B2A' },
            ].map(stat => (
              <div key={stat.label} className="bg-white rounded-2xl p-5 border border-[rgba(13,27,42,0.06)]">
                <div className="flex items-center gap-3 mb-3">
                  <div className="w-9 h-9 rounded-lg flex items-center justify-center" style={{ background: `${stat.color}15` }}>
                    <stat.icon className="w-5 h-5" style={{ color: stat.color }} />
                  </div>
                </div>
                <div style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.75rem', color: '#0D1B2A' }}>
                  {stat.value}
                </div>
                <p className="text-[#9CA3AF] text-xs mt-0.5">{stat.label}</p>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Sessions */}
            <div className="lg:col-span-2">
              <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] overflow-hidden">
                <div className="px-5 pt-5 pb-3 flex items-center justify-between">
                  <h2 style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.1rem', color: '#0D1B2A' }}>
                    My Sessions
                  </h2>
                  <div className="flex bg-[#F8F6F1] rounded-xl p-1 gap-1">
                    {(['upcoming', 'completed', 'past', 'rejected', 'expired'] as const).map(tab => (
                      <button
                        key={tab}
                        onClick={() => setActiveTab(tab)}
                        className={`px-3 py-1.5 rounded-lg text-xs capitalize transition-colors ${activeTab === tab ? 'bg-white text-[#0D1B2A] shadow-sm' : 'text-[#9CA3AF]'}`}
                        style={{ fontWeight: activeTab === tab ? 600 : 400 }}
                      >
                        {tab}
                      </button>
                    ))}
                  </div>
                </div>

                {sessions.length === 0 ? (
                  <div className="py-12 text-center">
                    <Calendar className="w-10 h-10 text-[#E5E0D8] mx-auto mb-3" />
                    <p className="text-[#9CA3AF] text-sm">No {activeTab} sessions</p>
                    <Link to="/search" className="mt-3 inline-block text-[#C8962A] text-sm hover:underline">
                      Find a teacher to book with →
                    </Link>
                  </div>
                ) : (
                  <div className="divide-y divide-[rgba(13,27,42,0.06)]">
                    {sessions.map(session => (
                      <div key={session.id} className="px-5 py-4 hover:bg-[#F8F6F1]/50 transition-colors">
                        <div className="flex items-start gap-3">
                          <img src={session.teacherAvatar} alt={session.teacherName} className="w-10 h-10 rounded-xl object-cover shrink-0" />
                          <div className="flex-1 min-w-0">
                            <div className="flex items-start justify-between gap-2">
                              <div>
                                <div className="flex items-center gap-2 flex-wrap">
                                  <p className="text-[#0D1B2A] text-sm" style={{ fontWeight: 600 }}>{session.subject}</p>
                                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                                    session.tutoringMode === 'in_person'
                                      ? 'bg-purple-100 text-purple-800'
                                      : 'bg-blue-100 text-blue-800'
                                  }`}>
                                    {session.tutoringMode === 'in_person' ? 'In-Person' : 'Remote'}
                                  </span>
                                </div>
                                <p className="text-[#9CA3AF] text-xs mt-0.5">with {session.teacherName}</p>
                              </div>
                              <div className="flex gap-2 items-center shrink-0">
                                <button
                                  onClick={() => setSelectedSession(session)}
                                  className="text-[10px] text-[#C8962A] hover:underline font-semibold mr-2"
                                >
                                  Details
                                </button>
                                <span className={`shrink-0 px-2.5 py-1 rounded-full text-xs font-semibold ${
                                  session.realStatus === 'pending' ? 'bg-amber-100 text-amber-800' :
                                  session.realStatus === 'approved' ? 'bg-emerald-100 text-emerald-800' :
                                  session.realStatus === 'confirmed' ? 'bg-emerald-100 text-emerald-800' :
                                  session.realStatus === 'completed' ? 'bg-[#F8F6F1] text-[#6B7280]' :
                                  'bg-red-100 text-red-600'
                                }`}>
                                  {session.realStatus === 'pending' ? 'pending approval' : session.realStatus}
                                </span>
                                {session.paymentStatus && (
                                  <span className="shrink-0 px-2 py-0.5 rounded-full text-[10px] bg-amber-100 text-amber-800 font-bold uppercase tracking-wider">
                                    {session.paymentStatus.replace('_', ' ')}
                                  </span>
                                )}
                              </div>
                            </div>
                            <div className="flex items-center gap-4 mt-2 flex-wrap">
                              <span className="flex items-center gap-1.5 text-xs text-[#9CA3AF]">
                                <Calendar className="w-3.5 h-3.5" />
                                {new Date(session.date).toLocaleDateString('en-AE', { timeZone: userTimezone, weekday: 'short', day: 'numeric', month: 'short' })} at {session.time}
                              </span>
                              <span className="flex items-center gap-1.5 text-xs text-[#9CA3AF]">
                                <Clock className="w-3.5 h-3.5" />
                                {session.duration} min
                              </span>
                              <span className="text-xs text-[#C8962A]" style={{ fontWeight: 600 }}>
                                AED {session.totalPaid}
                              </span>
                            </div>
                            {session.tutoringMode === 'remote' && session.realStatus === 'approved' && session.meetingLink && (
                              <a
                                href={session.meetingLink}
                                className="inline-flex items-center gap-1.5 mt-2 text-xs text-[#C8962A] hover:underline"
                                target="_blank"
                                rel="noopener noreferrer"
                              >
                                <ExternalLink className="w-3.5 h-3.5" /> Join Session Link
                              </a>
                            )}
                            {session.tutoringMode === 'remote' && session.realStatus === 'pending' && (
                              <span className="text-xs text-[#9CA3AF] italic block mt-2">
                                Meeting link will be shared once approved by tutor.
                              </span>
                            )}
                            {session.tutoringMode === 'in_person' && session.studentAddress && (
                              <div className="mt-2 text-xs text-[#0D1B2A] bg-[#F8F6F1] px-2 py-1.5 rounded-lg border border-[rgba(13,27,42,0.04)] inline-block">
                                <span style={{ fontWeight: 600 }}>Location (In-Person):</span> {session.studentAddress}
                              </div>
                            )}

                            {/* Session tracking controls */}
                            {(session.realStatus === 'approved' || session.realStatus === 'confirmed') && (
                              <div className="pt-2 border-t border-[rgba(13,27,42,0.04)] mt-2 flex flex-col gap-1 items-start">
                                {!session.sessionStartedAt ? (
                                  session.sessionStartStudent ? (
                                    <span className="text-xs text-[#9CA3AF] italic">Waiting for tutor to start...</span>
                                  ) : (
                                    <div className="flex flex-col gap-1 items-start">
                                      {session.sessionStartTutor && (
                                        <span className="text-xs text-emerald-600 font-semibold">Tutor is waiting to start!</span>
                                      )}
                                      <button
                                        onClick={() => handleStartSession(session)}
                                        className="px-3 py-1.5 bg-[#C8962A] hover:bg-[#b8851f] text-white rounded-lg text-xs font-semibold shadow-sm transition-colors"
                                      >
                                        Start Session
                                      </button>
                                    </div>
                                  )
                                ) : !session.sessionEndedAt ? (
                                  session.sessionEndStudent ? (
                                    <span className="text-xs text-[#9CA3AF] italic">Waiting for tutor to end...</span>
                                  ) : (
                                    <div className="flex flex-col gap-1 items-start">
                                      {session.sessionEndTutor && (
                                        <span className="text-xs text-emerald-600 font-semibold">Tutor has ended. Confirm end!</span>
                                      )}
                                      <button
                                        onClick={() => handleEndSession(Number(session.id))}
                                        className="px-3 py-1.5 bg-red-600 hover:bg-red-700 text-white rounded-lg text-xs font-semibold shadow-sm transition-colors"
                                      >
                                        End Session
                                      </button>
                                    </div>
                                  )
                                ) : null}
                              </div>
                            )}

                            {['pending', 'approved', 'confirmed'].includes(session.realStatus) && (
                              <div className="mt-3 flex items-center gap-2">
                                <button
                                  onClick={() => handleCancelBooking(Number(session.id))}
                                  className="px-3 py-1.5 bg-red-50 hover:bg-red-100 text-red-600 rounded-lg text-xs font-semibold shadow-sm transition-colors flex items-center gap-1 border border-red-200"
                                >
                                  <XCircle className="w-3.5 h-3.5" /> Cancel Booking
                                </button>
                                {['approved', 'confirmed'].includes(session.realStatus) && (
                                  <button
                                    onClick={() => handleReportTeacherNoShow(Number(session.id))}
                                    className="px-3 py-1.5 bg-amber-50 hover:bg-amber-100 text-amber-600 rounded-lg text-xs font-semibold shadow-sm transition-colors flex items-center gap-1 border border-amber-200"
                                  >
                                    <Shield className="w-3.5 h-3.5" /> Report Tutor No-Show
                                  </button>
                                )}
                              </div>
                            )}

                             {(session.realStatus === 'rejected' || (session.realStatus === 'cancelled' && session.rejectionReason)) && (
                              <div className="mt-2 text-xs bg-red-50 border border-red-200 text-red-700 px-3 py-2 rounded-xl">
                                <span style={{ fontWeight: 600 }}>Cancellation / Rejection Reason:</span> {session.rejectionReason || 'No reason provided.'}
                              </div>
                            )}

                            {session.realStatus === 'completed' && session.extraAmount > 0 && (
                              <div className="mt-2 text-xs bg-amber-500/10 border border-amber-500/20 p-2.5 rounded-xl max-w-xs space-y-2">
                                <div className="flex justify-between font-semibold text-[#0D1B2A] gap-4">
                                  <span>Overtime Fee:</span>
                                  <span>AED {session.extraAmount.toFixed(2)}</span>
                                </div>
                                <div className="flex justify-between items-center gap-4 text-[10px]">
                                  <span className="text-[#9CA3AF]">Status:</span>
                                  {session.extraPaymentStatus === 'completed' ? (
                                    <span className="text-emerald-600 font-bold text-xs">Paid</span>
                                  ) : (
                                    <button
                                      onClick={() => handlePayExtra(session)}
                                      className="px-2.5 py-1 bg-[#0D1B2A] hover:bg-[#1a2d45] text-white rounded-lg font-semibold transition-colors"
                                    >
                                      Pay Extra Fee
                                    </button>
                                  )}
                                </div>
                              </div>
                            )}
                            {session.realStatus === 'completed' && (
                              <div className="mt-3 flex items-center gap-2">
                                {session.isReviewed ? (
                                  session.reviewDetails?.created_at && (new Date().getTime() - new Date(session.reviewDetails.created_at).getTime()) / (1000 * 60 * 60) <= 48 ? (
                                    <button
                                      onClick={() => handleOpenReview(session)}
                                      className="px-3 py-1.5 bg-[#F8F6F1] hover:bg-[#E5E0D8] text-[#0D1B2A] rounded-lg text-xs font-semibold shadow-sm transition-colors flex items-center gap-1 border border-[rgba(13,27,42,0.08)]"
                                    >
                                      <Star className="w-3.5 h-3.5 fill-[#C8962A] text-[#C8962A]" /> Edit Review ({session.rating ? `${session.rating}/5` : 'N/A'})
                                    </button>
                                  ) : (
                                    <span className="text-xs text-[#9CA3AF] italic flex items-center gap-1">
                                      <Star className="w-3.5 h-3.5 fill-[#C8962A] text-[#C8962A]" /> Rated {session.rating ? `${session.rating}/5` : 'N/A'}
                                    </span>
                                  )
                                ) : (
                                  <button
                                    onClick={() => handleOpenReview(session)}
                                    className="px-3 py-1.5 bg-[#C8962A] hover:bg-[#b8851f] text-white rounded-lg text-xs font-semibold shadow-sm transition-colors flex items-center gap-1"
                                  >
                                    <Star className="w-3.5 h-3.5" /> Leave Review
                                  </button>
                                )}
                              </div>
                            )}
                            {session.realStatus !== 'completed' && session.status === 'completed' && (
                              <div className="mt-3 flex items-center gap-2 bg-[#F8F6F1] px-3 py-2 rounded-xl border border-[rgba(13,27,42,0.04)] max-w-sm">
                                <span className="text-[11px] text-[#9CA3AF] italic">
                                  Reviews will unlock once the tutor marks this session as completed.
                                </span>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
                
                {/* Pagination Controls */}
                {totalBookingsCount > 5 && (
                  <div className="px-5 py-4 border-t border-[rgba(13,27,42,0.06)] flex items-center justify-between">
                    <button
                      onClick={() => setBookingsPage(prev => Math.max(prev - 1, 1))}
                      disabled={bookingsPage === 1}
                      className="px-3 py-1.5 bg-[#F8F6F1] hover:bg-[#E5E0D8] disabled:opacity-50 text-[#0D1B2A] rounded-lg text-xs font-semibold shadow-sm transition-colors border border-[rgba(13,27,42,0.08)] disabled:pointer-events-none"
                    >
                      Previous
                    </button>
                    <span className="text-xs text-[#9CA3AF]">
                      Page {bookingsPage} of {Math.ceil(totalBookingsCount / 5)}
                    </span>
                    <button
                      onClick={() => setBookingsPage(prev => Math.min(prev + 1, Math.ceil(totalBookingsCount / 5)))}
                      disabled={bookingsPage >= Math.ceil(totalBookingsCount / 5)}
                      className="px-3 py-1.5 bg-[#F8F6F1] hover:bg-[#E5E0D8] disabled:opacity-50 text-[#0D1B2A] rounded-lg text-xs font-semibold shadow-sm transition-colors border border-[rgba(13,27,42,0.08)] disabled:pointer-events-none"
                    >
                      Next
                    </button>
                  </div>
                )}
              </div>
            </div>

            {/* Sidebar */}
            <div className="space-y-5">
              {/* Notifications */}
              <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] p-5">
                <h3 style={{ fontFamily: 'Fraunces, serif', fontWeight: 600, fontSize: '1rem', color: '#0D1B2A' }} className="mb-4">
                  Messages
                </h3>
                <div className="space-y-3">
                  {conversations.length === 0 ? (
                    <p className="text-xs text-[#9CA3AF] italic">No messages yet</p>
                  ) : (
                    conversations.slice(0, 3).map((conv) => (
                      <Link key={conv.id} to={`/messages?threadId=${conv.id}`} className="flex items-start gap-3 hover:bg-[#F8F6F1] rounded-lg p-2 -mx-2 transition-colors">
                        <img src={conv.participantAvatar || defaultAvatar} alt={conv.participantName} className="w-8 h-8 rounded-full object-cover shrink-0" />
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center justify-between">
                            <p className="text-[#0D1B2A] text-xs" style={{ fontWeight: 600 }}>{conv.participantName}</p>
                            <span className="text-[#9CA3AF] text-[10px]">{formatMessageTime(conv.lastMessageTime)}</span>
                          </div>
                          <p className="text-[#9CA3AF] text-xs truncate mt-0.5">{conv.lastMessage || 'Start a conversation'}</p>
                        </div>
                        {conv.unreadCount > 0 && <div className="w-2 h-2 bg-[#C8962A] rounded-full shrink-0 mt-1.5" />}
                      </Link>
                    ))
                  )}
                </div>
                <Link to="/messages" className="block text-center text-xs text-[#C8962A] hover:underline mt-3">
                  View all messages →
                </Link>
              </div>

              {/* Suggested Teachers */}
              <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] p-5">
                <h3 style={{ fontFamily: 'Fraunces, serif', fontWeight: 600, fontSize: '1rem', color: '#0D1B2A' }} className="mb-4">
                  You might like
                </h3>
                <div className="space-y-3">
                  {[].slice(2, 4).map(t => (
                    <Link key={t.id} to={`/teacher/${t.id}`} className="flex items-center gap-3 hover:bg-[#F8F6F1] rounded-xl p-2.5 -mx-2.5 transition-colors group">
                      <img src={t.avatar} alt={t.name} className="w-10 h-10 rounded-xl object-cover" />
                      <div className="flex-1 min-w-0">
                        <p className="text-[#0D1B2A] text-sm group-hover:text-[#C8962A] transition-colors truncate" style={{ fontWeight: 600 }}>
                          {t.name}
                        </p>
                        <p className="text-[#9CA3AF] text-xs">{t.skills[0]} · AED {t.hourlyRate}/h</p>
                      </div>
                      <div className="flex items-center gap-0.5 shrink-0">
                        <Star className="w-3 h-3 fill-[#C8962A] text-[#C8962A]" />
                        <span className="text-xs text-[#0D1B2A]">{t.rating}</span>
                      </div>
                    </Link>
                  ))}
                </div>
                <Link to="/search" className="block text-center text-xs text-[#C8962A] hover:underline mt-3">
                  Browse all teachers →
                </Link>
              </div>
            </div>
          </div>
        </div>
      </div>
      {payingExtraBooking && (
        <div className="fixed inset-0 bg-[#0D1B2A]/40 backdrop-blur-sm flex items-center justify-center z-50 p-4 animate-fade-in">
          <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] shadow-2xl max-w-md w-full overflow-hidden">
            <div className="px-6 py-5 border-b border-[rgba(13,27,42,0.06)] flex items-center justify-between">
              <h3 style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.25rem', color: '#0D1B2A' }}>
                Overtime Payment
              </h3>
              <button 
                onClick={() => setPayingExtraBooking(null)}
                className="text-[#9CA3AF] hover:text-[#0D1B2A] transition-colors p-1 rounded-lg hover:bg-[#F8F6F1]"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-5">
              {/* Session / Booking Info */}
              <div className="bg-[#F8F6F1] rounded-xl p-4 space-y-2 text-xs">
                <div className="flex justify-between">
                  <span className="text-[#9CA3AF]">Tutor:</span>
                  <span className="text-[#0D1B2A] font-semibold">{payingExtraBooking.teacherName}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#9CA3AF]">Subject:</span>
                  <span className="text-[#0D1B2A] font-semibold">{payingExtraBooking.subject}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#9CA3AF]">Date & Time:</span>
                  <span className="text-[#0D1B2A] font-semibold text-right">{payingExtraBooking.date} · {payingExtraBooking.time}</span>
                </div>
                <div className="flex justify-between border-t border-[rgba(13,27,42,0.06)] pt-2 mt-2">
                  <span className="text-[#9CA3AF]">Overtime Fee:</span>
                  <span className="text-[#C8962A] font-bold">AED {payingExtraBooking.extraAmount.toFixed(2)}</span>
                </div>
              </div>

              {/* Card Form */}
              <div className="space-y-3">
                <label className="block text-xs text-[#9CA3AF] font-bold uppercase tracking-wider">
                  Payment Details
                </label>
                <div className="flex items-center gap-3 border border-[rgba(13,27,42,0.15)] rounded-xl p-3 bg-[#F8F6F1]/30 focus-within:border-[#C8962A] transition-colors">
                  <CreditCard className="w-5 h-5 text-[#9CA3AF]" />
                  <input 
                    type="text"
                    placeholder="Card number" 
                    value={extraCardNumber}
                    onChange={e => setExtraCardNumber(e.target.value)}
                    className="flex-1 text-sm text-[#0D1B2A] focus:outline-none bg-transparent" 
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <input 
                    type="text"
                    placeholder="MM / YY" 
                    value={extraExpiry}
                    onChange={e => setExtraExpiry(e.target.value)}
                    className="px-4 py-3 border border-[rgba(13,27,42,0.15)] rounded-xl text-sm text-[#0D1B2A] focus:outline-none focus:border-[#C8962A] bg-[#F8F6F1]/30 transition-colors" 
                  />
                  <input 
                    type="password"
                    placeholder="CVV" 
                    value={extraCvv}
                    onChange={e => setExtraCvv(e.target.value)}
                    className="px-4 py-3 border border-[rgba(13,27,42,0.15)] rounded-xl text-sm text-[#0D1B2A] focus:outline-none focus:border-[#C8962A] bg-[#F8F6F1]/30 transition-colors" 
                  />
                </div>
              </div>

              {extraError && (
                <div className="p-3 text-red-600 bg-red-50 border border-red-200 rounded-xl text-xs">
                  {extraError}
                </div>
              )}

              {/* Action Buttons */}
              <div className="flex gap-3 pt-2">
                <button
                  onClick={() => setPayingExtraBooking(null)}
                  disabled={isProcessingExtra}
                  className="flex-1 py-3 border border-[rgba(13,27,42,0.15)] text-[#6B7280] rounded-xl text-sm hover:bg-[#F8F6F1] transition-colors font-semibold"
                >
                  Cancel
                </button>
                <button
                  onClick={handlePayExtraConfirm}
                  disabled={isProcessingExtra || !extraCardNumber.trim() || !extraExpiry.trim() || !extraCvv.trim()}
                  className="flex-1 py-3 bg-[#C8962A] hover:bg-[#b8851f] text-white rounded-xl text-sm transition-colors disabled:opacity-50 disabled:cursor-not-allowed font-semibold shadow-md shadow-[#C8962A]/20"
                >
                  {isProcessingExtra ? 'Processing...' : `Pay AED ${payingExtraBooking.extraAmount.toFixed(2)}`}
                </button>
              </div>

              <div className="flex items-center justify-center gap-1.5 text-[#9CA3AF] text-[10px]">
                <Shield className="w-3.5 h-3.5" /> Secure payments by Stripe
              </div>
            </div>
          </div>
        </div>
      )}

      {reviewingSession && (
        <div className="fixed inset-0 bg-[#0D1B2A]/40 backdrop-blur-sm flex items-center justify-center z-50 p-4 animate-fade-in">
          <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] shadow-2xl max-w-md w-full overflow-hidden">
            <div className="px-6 py-5 border-b border-[rgba(13,27,42,0.06)] flex items-center justify-between">
              <h3 style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.25rem', color: '#0D1B2A' }}>
                Write a Review
              </h3>
              <button 
                onClick={() => setReviewingSession(null)}
                className="text-[#9CA3AF] hover:text-[#0D1B2A] transition-colors p-1 rounded-lg hover:bg-[#F8F6F1]"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-4">
              <p className="text-xs text-[#6B7280]">
                Share your experience with <span className="font-semibold text-[#0D1B2A]">{reviewingSession.teacherName}</span> for <span className="font-semibold text-[#0D1B2A]">{reviewingSession.subject}</span>.
              </p>

              {/* Star Rating */}
              <div className="space-y-1 text-center">
                <label className="block text-xs text-[#9CA3AF] font-bold uppercase tracking-wider">
                  Overall Rating
                </label>
                <div className="flex gap-2 justify-center py-1.5">
                  {[1, 2, 3, 4, 5].map((star) => (
                    <button
                      key={star}
                      type="button"
                      onClick={() => setReviewRating(star)}
                      className="p-1 hover:scale-110 transition-transform focus:outline-none"
                    >
                      <Star
                        className={`w-7 h-7 ${
                          star <= reviewRating
                            ? 'fill-[#C8962A] text-[#C8962A]'
                            : 'text-gray-300'
                        }`}
                      />
                    </button>
                  ))}
                </div>
              </div>

              {/* Sub Ratings */}
              <div className="bg-[#F8F6F1] rounded-xl p-3.5 space-y-2.5">
                {[
                  { label: 'Teaching Quality', val: reviewQuality, setVal: setReviewQuality },
                  { label: 'Communication', val: reviewCommunication, setVal: setReviewCommunication },
                  { label: 'Punctuality', val: reviewPunctuality, setVal: setReviewPunctuality },
                ].map((sub, idx) => (
                  <div key={idx} className="flex items-center justify-between text-xs">
                    <span className="text-[#0D1B2A] font-semibold">{sub.label}</span>
                    <div className="flex gap-0.5">
                      {[1, 2, 3, 4, 5].map((star) => (
                        <button
                          key={star}
                          type="button"
                          onClick={() => sub.setVal(star)}
                          className="focus:outline-none p-0.5"
                        >
                          <Star
                            className={`w-4 h-4 ${
                              star <= sub.val
                                ? 'fill-[#C8962A] text-[#C8962A]'
                                : 'text-gray-300'
                            }`}
                          />
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>

              {/* Review Description */}
              <div className="space-y-3">
                <div className="space-y-1">
                  <label className="block text-xs text-[#9CA3AF] font-bold uppercase tracking-wider">
                    Review Description
                  </label>
                  <textarea
                    placeholder="What did you learn? How was the tutor's style?"
                    rows={4}
                    value={reviewComment}
                    onChange={e => setReviewComment(e.target.value)}
                    className="w-full px-4 py-2.5 border border-[rgba(13,27,42,0.15)] rounded-xl text-sm text-[#0D1B2A] focus:outline-none focus:border-[#C8962A] bg-[#F8F6F1]/30 transition-colors resize-none"
                  />
                </div>
              </div>

              {reviewError && (
                <div className="p-3 text-red-600 bg-red-50 border border-red-200 rounded-xl text-xs">
                  {reviewError}
                </div>
              )}

              {/* Action Buttons */}
              <div className="flex gap-3 pt-2">
                <button
                  onClick={() => setReviewingSession(null)}
                  disabled={isSubmittingReview}
                  className="flex-1 py-2.5 border border-[rgba(13,27,42,0.15)] text-[#6B7280] rounded-xl text-sm hover:bg-[#F8F6F1] transition-colors font-semibold"
                >
                  Cancel
                </button>
                <button
                  onClick={handleReviewSubmit}
                  disabled={isSubmittingReview || !reviewComment.trim()}
                  className="flex-1 py-2.5 bg-[#C8962A] hover:bg-[#b8851f] text-white rounded-xl text-sm transition-colors disabled:opacity-50 disabled:cursor-not-allowed font-semibold shadow-md shadow-[#C8962A]/20"
                >
                  {isSubmittingReview ? 'Submitting...' : 'Submit Review'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {selectedSession && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#0D1B2A]/40 backdrop-blur-sm">
          <div className="bg-white w-full max-w-lg rounded-2xl shadow-xl overflow-hidden border border-[rgba(13,27,42,0.06)] animate-in fade-in zoom-in-95 duration-200">
            {/* Header */}
            <div className="bg-[#0D1B2A] text-white p-6 relative">
              <button
                onClick={() => setSelectedSession(null)}
                className="absolute top-4 right-4 text-white/70 hover:text-white transition-colors"
                aria-label="Close details"
              >
                <X className="w-5 h-5" />
              </button>
              <div className="flex items-center gap-4">
                <img
                  src={selectedSession.teacherAvatar}
                  alt={selectedSession.teacherName}
                  className="w-14 h-14 rounded-xl object-cover border border-white/20"
                />
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="font-semibold text-lg" style={{ fontFamily: 'Fraunces, serif' }}>
                      {selectedSession.subject}
                    </h3>
                    <span className={`px-2 py-0.5 rounded-full text-[9px] font-bold uppercase tracking-wider ${
                      selectedSession.tutoringMode === 'in_person'
                        ? 'bg-purple-500/20 text-purple-300'
                        : 'bg-blue-500/20 text-blue-300'
                    }`}>
                      {selectedSession.tutoringMode === 'in_person' ? 'In-Person' : 'Remote'}
                    </span>
                  </div>
                  <p className="text-white/70 text-xs mt-0.5">Tutor: {selectedSession.teacherName}</p>
                </div>
              </div>
            </div>

            {/* Content */}
            <div className="p-6 space-y-5 max-h-[60vh] overflow-y-auto">
              {/* Top Stats Grid */}
              <div className="grid grid-cols-2 gap-4 bg-[#F8F6F1] p-4 rounded-xl border border-[rgba(13,27,42,0.03)]">
                <div>
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Status</span>
                  <span className={`inline-block mt-1 px-2.5 py-0.5 rounded-full text-xs font-bold ${
                    selectedSession.realStatus === 'pending'
                      ? 'bg-amber-100 text-amber-800 animate-pulse'
                      : selectedSession.realStatus === 'approved'
                      ? 'bg-emerald-100 text-emerald-800'
                      : selectedSession.realStatus === 'rejected'
                      ? 'bg-red-100 text-red-800'
                      : selectedSession.realStatus === 'completed'
                      ? 'bg-green-100 text-green-800'
                      : 'bg-gray-100 text-gray-800'
                  }`}>
                    {selectedSession.realStatus === 'pending' ? 'PENDING APPROVAL' : selectedSession.realStatus.toUpperCase()}
                  </span>
                </div>
                <div>
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Price</span>
                  <span className="text-[#0D1B2A] font-bold text-sm block mt-1">AED {selectedSession.totalPaid}</span>
                </div>
                <div>
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Scheduled Time</span>
                  <span className="text-[#0D1B2A] font-semibold text-xs block mt-1">
                    {new Date(selectedSession.date).toLocaleDateString('en-AE', { timeZone: userTimezone, weekday: 'short', day: 'numeric', month: 'short' })} at {selectedSession.time}
                  </span>
                </div>
                <div>
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Duration</span>
                  <span className="text-[#0D1B2A] font-semibold text-xs block mt-1">{selectedSession.duration} minutes</span>
                </div>
              </div>

              {/* Rejection / Cancellation Reason */}
              {(selectedSession.realStatus === 'rejected' || (selectedSession.realStatus === 'cancelled' && selectedSession.rejectionReason)) && (
                <div className="space-y-1.5 bg-red-50 p-4 rounded-xl border border-red-200">
                  <span className="text-red-700 text-[9px] uppercase font-bold tracking-wider block">Cancellation / Rejection Reason</span>
                  <p className="text-red-800 text-xs leading-relaxed">{selectedSession.rejectionReason || 'No reason provided.'}</p>
                </div>
              )}

              {/* Learning Note */}
              <div className="space-y-1.5">
                <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Learning Note</span>
                <div className="text-[#0D1B2A] text-xs leading-relaxed bg-[#F8F6F1]/50 p-3 rounded-xl border border-[rgba(13,27,42,0.04)] whitespace-pre-line">
                  {selectedSession.notes || selectedSession.description || 'No learning note provided.'}
                </div>
              </div>

              {/* Address / Meeting Link */}
              {selectedSession.tutoringMode === 'in_person' && selectedSession.studentAddress && (
                <div className="space-y-1.5 border-t border-[rgba(13,27,42,0.06)] pt-4">
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Address</span>
                  <p className="text-[#0D1B2A] text-xs font-semibold">{selectedSession.studentAddress}</p>
                </div>
              )}

              {selectedSession.tutoringMode === 'remote' && !['rejected', 'cancelled', 'completed'].includes(selectedSession.realStatus) && (
                <div className="space-y-2 border-t border-[rgba(13,27,42,0.06)] pt-4">
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Meeting Link</span>
                  {selectedSession.meetingLink ? (
                    <a
                      href={selectedSession.meetingLink}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 px-4 py-2 bg-[#C8962A] text-white rounded-xl text-xs font-bold hover:bg-[#b8851f] shadow-sm transition-colors"
                    >
                      Join Google Meet <ExternalLink className="w-4 h-4" />
                    </a>
                  ) : selectedSession.scheduledDate && !selectedSession.sessionStartedAt && (new Date().getTime() - new Date(selectedSession.scheduledDate).getTime() > 6 * 60 * 60 * 1000) ? (
                    <p className="text-red-500 text-xs italic font-medium">Link expired.</p>
                  ) : (
                    <p className="text-[#9CA3AF] text-xs italic">Meeting link will be automatically generated upon approval.</p>
                  )}
                </div>
              )}

              {/* Progress & Overtime Fees */}
              {(selectedSession.sessionStartedAt || selectedSession.extraAmount > 0) && (
                <div className="space-y-2 border-t border-[rgba(13,27,42,0.06)] pt-4">
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Session Logs</span>
                  <div className="text-[11px] text-[#0D1B2A] space-y-1 bg-gray-50 p-3 rounded-xl border border-gray-100">
                    {selectedSession.sessionStartedAt && (
                      <p><span className="font-semibold text-gray-500">Started:</span> {new Date(selectedSession.sessionStartedAt).toLocaleString('en-AE')}</p>
                    )}
                    {selectedSession.sessionEndedAt && (
                      <p><span className="font-semibold text-gray-500">Ended:</span> {new Date(selectedSession.sessionEndedAt).toLocaleString('en-AE')}</p>
                    )}
                    {selectedSession.extraAmount > 0 && (
                      <div className="pt-1.5 mt-1.5 border-t border-gray-200/60 flex justify-between items-center">
                        <span><span className="font-semibold text-gray-500">Overtime Fee:</span> AED {selectedSession.extraAmount.toFixed(2)}</span>
                        <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold ${
                          selectedSession.extraPaymentStatus === 'completed' ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
                        }`}>
                          {selectedSession.extraPaymentStatus === 'completed' ? 'Paid' : 'Pending Payment'}
                        </span>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Footer Actions */}
            <div className="bg-[#F8F6F1] px-6 py-4 flex flex-wrap gap-2 justify-between border-t border-[rgba(13,27,42,0.06)]">
              <div className="flex gap-2">
                <Link
                  to={`/teacher/${selectedSession.teacherId}`}
                  className="px-4 py-2 bg-[#C8962A]/10 text-[#C8962A] hover:bg-[#C8962A]/20 rounded-xl text-xs font-bold transition-colors flex items-center gap-1.5"
                  onClick={() => setSelectedSession(null)}
                >
                  View Profile
                </Link>
                <button
                  onClick={() => handleMessageUser(selectedSession.teacherId)}
                  disabled={messagingUserLoading}
                  className="px-4 py-2 bg-[#0D1B2A] text-white hover:bg-[#1a2d45] rounded-xl text-xs font-bold transition-colors disabled:opacity-50 flex items-center gap-1.5"
                >
                  {messagingUserLoading ? 'Connecting...' : 'Chat with Tutor'}
                </button>
              </div>
              <button
                onClick={() => setSelectedSession(null)}
                className="px-4 py-2 bg-white hover:bg-gray-100 text-[#0D1B2A] border border-gray-200 rounded-xl text-xs font-bold transition-colors"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {customDialog && customDialog.isOpen && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-[#0D1B2A]/40 backdrop-blur-sm">
          <div className="bg-white w-full max-w-md rounded-2xl shadow-xl overflow-hidden border border-[rgba(13,27,42,0.06)] animate-in fade-in zoom-in-95 duration-200">
            {/* Header */}
            <div className="bg-[#0D1B2A] text-white p-5">
              <h3 className="font-semibold text-lg" style={{ fontFamily: 'Fraunces, serif' }}>
                {customDialog.title}
              </h3>
            </div>
            
            {/* Content */}
            <div className="p-5 space-y-4">
              <p className="text-sm text-gray-600">{customDialog.message}</p>
              
              {customDialog.type === 'prompt' && (
                <input
                  type="text"
                  className="w-full px-3.5 py-2.5 bg-[#F8F6F1] border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-[#C8962A]/20 focus:border-[#C8962A] transition-all"
                  placeholder={customDialog.placeholder || 'Enter value...'}
                  value={customDialog.inputValue}
                  onChange={(e) => setCustomDialog(prev => prev ? { ...prev, inputValue: e.target.value } : null)}
                  autoFocus
                />
              )}
              
              <div className="flex gap-3 pt-2">
                {customDialog.type !== 'alert' && (
                  <button
                    onClick={customDialog.onCancel}
                    className="flex-1 py-2.5 border border-gray-200 text-gray-500 hover:bg-gray-50 rounded-xl text-sm transition-colors font-semibold"
                  >
                    Cancel
                  </button>
                )}
                <button
                  onClick={() => customDialog.onConfirm(customDialog.inputValue)}
                  disabled={customDialog.type === 'prompt' && !customDialog.inputValue?.trim()}
                  className="flex-1 py-2.5 bg-[#C8962A] hover:bg-[#b8851f] text-white rounded-xl text-sm transition-colors font-semibold shadow-md shadow-[#C8962A]/20 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {customDialog.type === 'alert' ? 'OK' : 'Confirm'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      <Footer />
    </div>
  );
}
