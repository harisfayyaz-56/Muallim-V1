import { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router';
import { Calendar, DollarSign, Users, Clock, Star, Settings, ExternalLink, CheckCircle, AlertCircle, ArrowRight, XCircle, X, Shield } from 'lucide-react';
import { Navbar } from '../components/Navbar';
import { Footer } from '../components/Footer';
import { getProfile, getTeacherProfile } from '../../api/profile';
import { getMyAvailability, getMyBookings, approveBooking, rejectBooking, startSession, endSession, cancelBooking, completeBooking, reportStudentNoShow, getTeacherMetrics } from '../../api/availability';
import defaultAvatar from '@/assets/def_avatar.avif';
import { DAYS_SHORT, TIME_SLOTS, EMPTY_GRID, countWeeklySlots } from '../utils/availability';
import { getTimezoneAbbr, formatSlotTime, DEFAULT_TIMEZONE } from '../../utils/preferences';

const DAYS = DAYS_SHORT;

export function TeacherDashboard() {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<'overview' | 'sessions' | 'availability'>('overview');
  const [sessionSubTab, setSessionSubTab] = useState<'upcoming' | 'completed' | 'past' | 'rejected' | 'expired'>('upcoming');
  const [teacherName, setTeacherName] = useState('Teacher');
  const [teacherAvatar, setTeacherAvatar] = useState(defaultAvatar);
  const [profileStatus, setProfileStatus] = useState<'approved' | 'pending' | 'rejected'>('pending');
  const [availabilityGrid, setAvailabilityGrid] = useState<Record<string, string[]>>({ ...EMPTY_GRID });
  const [teacherTimezone, setTeacherTimezone] = useState(DEFAULT_TIMEZONE);
  const [currentBookings, setCurrentBookings] = useState<any[]>([]);
  const [bookingsPage, setBookingsPage] = useState(1);
  const [totalBookingsCount, setTotalBookingsCount] = useState(0);
  const [allBookingsForCalendar, setAllBookingsForCalendar] = useState<any[]>([]);
  const [earningsThisMonth, setEarningsThisMonth] = useState<string | number>(0);
  const [lessonsCompleted, setLessonsCompleted] = useState(0);
  const [selectedSession, setSelectedSession] = useState<any | null>(null);
  const [messagingUserLoading, setMessagingUserLoading] = useState(false);
  const [viewingStudentProfile, setViewingStudentProfile] = useState<any | null>(null);
  const [studentProfileLoading, setStudentProfileLoading] = useState(false);
  const [reputationScore, setReputationScore] = useState(100);
  const [teacherRating, setTeacherRating] = useState('5.0');
  const [upcomingCount, setUpcomingCount] = useState(0);
  const [nextSessionSub, setNextSessionSub] = useState('No upcoming sessions');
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

  const fetchBookings = async (token: string, tz: string) => {
    try {
      const res = await getMyBookings(token, 'teacher', bookingsPage, sessionSubTab);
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
          studentId: String(b.student_id),
          studentName: b.student_name,
          studentAvatar: b.student_avatar || defaultAvatar,
          subject: b.subject,
          date: new Date(b.scheduled_date).toLocaleDateString('en-AE', { timeZone: tz, weekday: 'short', day: 'numeric', month: 'short' }),
          time: formatSlotTime(b.scheduled_date, tz),
          duration: b.duration_minutes,
          status: b.status === 'rejected' ? 'rejected' : (isActive ? 'upcoming' : (b.status === 'completed' ? 'completed' : b.status)),
          realStatus: b.status,
          tutoringMode: b.tutoring_mode,
          studentAddress: b.student_address,
          totalPaid: Number(b.amount),
          meetingLink: b.meeting_link,
          scheduledDate: b.scheduled_date,
          relaxationHours: Number(b.relaxation_hours || 6),
          paymentStatus: b.payment_status,
          sessionStartTutor: b.session_start_tutor,
          sessionStartStudent: b.session_start_student,
          sessionStartedAt: b.session_started_at,
          sessionEndTutor: b.session_end_tutor,
          sessionEndStudent: b.session_end_student,
          sessionEndedAt: b.session_ended_at,
          extraAmount: Number(b.extra_amount || 0),
          extraPaymentStatus: b.extra_payment_status,
          payoutStatus: b.payout_status,
          description: b.description,
          notes: b.notes,
          rejectionReason: b.rejection_reason,
          rating: b.rating,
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

      // Fetch official metrics from API
      try {
        const metrics = await getTeacherMetrics(token);
        setEarningsThisMonth(metrics.total_earnings);
        setLessonsCompleted(metrics.lessons_completed);
        setUpcomingCount(metrics.upcoming_sessions);
        setTeacherRating(metrics.rating !== undefined && metrics.rating !== null ? Number(metrics.rating).toFixed(1) : '5.0');
        setNextSessionSub(metrics.next_session_date ? `Next: ${new Date(metrics.next_session_date).toLocaleDateString('en-AE', { timeZone: tz, weekday: 'short', day: 'numeric', month: 'short' })}` : 'No upcoming sessions');
      } catch (metricsErr) {
        console.error('Failed to load official teacher metrics:', metricsErr);
      }

      // Keep selected session data in sync
      setSelectedSession(prev => {
        if (!prev) return null;
        return mapped.find(s => s.id === prev.id) || null;
      });
    } catch (err) {
      console.error('TeacherDashboard failed to load bookings:', err);
    }
  };

  const handleMessageUser = async (targetId: string) => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    setMessagingUserLoading(true);
    try {
      const { startThread } = await import('../../api/chat');
      const thread = await startThread(token, targetId, 'student');
      window.location.href = `/messages?threadId=${thread.id}`;
    } catch (err) {
      console.error('Failed to start chat thread:', err);
      showAlert('Error', 'Failed to start chat thread.');
    } finally {
      setMessagingUserLoading(false);
    }
  };
  const handleViewStudentProfile = async (studentId: string) => {
    setStudentProfileLoading(true);
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    try {
      const { getPublicProfile } = await import('../../api/profile');
      const profile = await getPublicProfile(token, studentId);
      setViewingStudentProfile(profile);
    } catch (err) {
      console.error('Failed to fetch student profile:', err);
      showAlert('Error', 'Failed to load student profile details.');
    } finally {
      setStudentProfileLoading(false);
    }
  };

  const handleApprove = async (bookingId: number) => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    try {
      await approveBooking(token, bookingId);
      await fetchBookings(token, teacherTimezone);
    } catch (err: any) {
      showAlert('Error', err.message || 'Failed to approve booking.');
    }
  };

  const handleReject = (bookingId: number) => {
    showPrompt(
      'Reject Booking',
      'Please enter a reason for rejecting this session:',
      'Enter reason here...',
      async (reason) => {
        const token = localStorage.getItem('muallim_access_token');
        if (!token) return;
        try {
          await rejectBooking(token, bookingId, reason);
          await fetchBookings(token, teacherTimezone);
        } catch (err: any) {
          showAlert('Error', err.message || 'Failed to reject booking.');
        }
      }
    );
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
          await fetchBookings(token, teacherTimezone);
          showAlert('Success', 'Booking cancelled successfully.');
        } catch (err: any) {
          showAlert('Error', err.message || 'Failed to cancel booking.');
        }
      }
    );
  };

  const handleStartSession = async (session: any) => {
    const now = new Date();
    const scheduledTime = new Date(session.scheduledDate);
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
      await fetchBookings(token, teacherTimezone);
    } catch (err: any) {
      showAlert('Error', err.message || 'Failed to start session.');
    }
  };

  const handleEndSession = async (bookingId: number) => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    try {
      await endSession(token, bookingId);
      await fetchBookings(token, teacherTimezone);
    } catch (err: any) {
      showAlert('Error', err.message || 'Failed to end session.');
    }
  };

  const handleCompleteBooking = (bookingId: number) => {
    showConfirm(
      'Complete Booking',
      'Are you sure you want to mark this session as completed? This will release the escrow payment.',
      async () => {
        const token = localStorage.getItem('muallim_access_token');
        if (!token) return;
        try {
          await completeBooking(token, bookingId);
          await fetchBookings(token, teacherTimezone);
        } catch (err: any) {
          showAlert('Error', err.message || 'Failed to complete booking.');
        }
      }
    );
  };

  const handleReportStudentNoShow = (bookingId: number) => {
    showConfirm(
      'Report Student No-Show',
      'Are you sure you want to report a student no-show? This will mark the booking as no-show by student and release the payout to you.',
      async () => {
        const token = localStorage.getItem('muallim_access_token');
        if (!token) return;
        try {
          await reportStudentNoShow(token, bookingId);
          await fetchBookings(token, teacherTimezone);
          showAlert('Success', 'Student no-show reported successfully.');
        } catch (err: any) {
          showAlert('Error', err.message || 'Failed to report student no-show.');
        }
      }
    );
  };

  useEffect(() => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    (async () => {
      let tz = DEFAULT_TIMEZONE;
      try {
        const profile = await getProfile(token);
        if (profile) {
          setTeacherName(`${profile.first_name || ''} ${profile.last_name || ''}`.trim() || profile.username);
          const pic = (profile as any).profile_picture || (profile as any).profile_picture_url || null;
          if (pic) setTeacherAvatar(pic);
          if (profile.timezone) {
            tz = profile.timezone;
            setTeacherTimezone(profile.timezone);
          }
        }
      } catch (err) {
        console.error('TeacherDashboard failed to load profile:', err);
      }

      try {
        const tProfile = await getTeacherProfile(token);
        if (tProfile) {
          setProfileStatus(tProfile.status || 'pending');
          setReputationScore(tProfile.reputation_score !== undefined ? tProfile.reputation_score : 100);
        } else {
          navigate('/settings/teacher');
          return;
        }
      } catch (err) {
        navigate('/settings/teacher');
        return;
      }

      try {
        const avail = await getMyAvailability(token);
        if (avail.grid) setAvailabilityGrid(avail.grid);
        if (avail.timezone) {
          tz = avail.timezone;
          setTeacherTimezone(avail.timezone);
        }
      } catch {
        // No availability set yet
      }
    })();
  }, [triggerReload]);

  // Reset page when sub-tab changes
  useEffect(() => {
    setBookingsPage(1);
  }, [sessionSubTab]);

  // Load paginated bookings
  useEffect(() => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token || !teacherTimezone) return;
    fetchBookings(token, teacherTimezone);
  }, [bookingsPage, sessionSubTab, triggerReload, teacherTimezone]);

  // Load all bookings for calendar grid
  useEffect(() => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    (async () => {
      try {
        const response = await getMyBookings(token, 'teacher', 1, undefined, undefined);
        // Wait, getMyBookings with page=1 fetches paginated. To get all bookings for calendar, we should pass a larger page size or fetch them.
        // Let's call the endpoint directly with a large page_size.
        const res = await fetch(`/api/bookings/?role=teacher&page_size=100`, {
          headers: {
            'Authorization': `Bearer ${token}`
          }
        });
        if (res.ok) {
          const data = await res.json();
          setAllBookingsForCalendar(data.results || []);
        }
      } catch (err) {
        console.error('Failed to load bookings for calendar:', err);
      }
    })();
  }, [triggerReload]);


  const filteredSessions = currentBookings;

  const upcomingSessions = allBookingsForCalendar
    .filter((b: any) => {
      const isConfirmedOrPending = ['confirmed', 'pending', 'approved'].includes(b.status);
      const sessionStart = new Date(b.scheduled_date);
      const sessionEnd = new Date(sessionStart.getTime() + b.duration_minutes * 60 * 1000);
      const hasPassed = sessionEnd.getTime() < new Date().getTime();
      return isConfirmedOrPending && !hasPassed;
    })
    .map((b: any) => {
      const tz = teacherTimezone || DEFAULT_TIMEZONE;
      const d = new Date(b.scheduled_date);
      return {
        id: b.id,
        subject: b.subject,
        date: d.toLocaleDateString('en-AE', { timeZone: tz, weekday: 'short', day: 'numeric', month: 'short' }),
        time: d.toLocaleTimeString('en-AE', { timeZone: tz, hour: '2-digit', minute: '2-digit' }),
        studentName: b.student_name,
        studentAvatar: b.student_avatar,
        status: 'upcoming',
        realStatus: b.status,
        scheduledDate: b.scheduled_date,
        meetingLink: b.meeting_link,
        durationMinutes: b.duration_minutes,
        tutoringMode: b.tutoring_mode,
      };
    })
    .sort((a, b) => new Date(a.scheduledDate).getTime() - new Date(b.scheduledDate).getTime());

  // --- Weekly Agenda ---
  const WEEK_DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const WEEK_DAYS_FULL = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

  // Build a map of day -> sessions for the current week (uses upcomingSessions defined above)
  const weeklyAgendaData = (() => {
    const now = new Date();
    const dayOfWeek = now.getDay(); // 0=Sun, 1=Mon ...
    const diffToMon = dayOfWeek === 0 ? -6 : 1 - dayOfWeek;
    const weekStart = new Date(now);
    weekStart.setHours(0, 0, 0, 0);
    weekStart.setDate(now.getDate() + diffToMon);
    const weekEnd = new Date(weekStart);
    weekEnd.setDate(weekStart.getDate() + 7);

    const byDay: Record<string, { time: string; subject: string; studentName: string; status: string }[]> = {};
    WEEK_DAYS.forEach(d => { byDay[d] = []; });

    upcomingSessions.forEach((s: any) => {
      const sDate = new Date(s.scheduledDate);
      if (sDate >= weekStart && sDate < weekEnd) {
        const tz = teacherTimezone || DEFAULT_TIMEZONE;
        const shortDay = sDate.toLocaleDateString('en-US', { timeZone: tz, weekday: 'short' });
        if (byDay[shortDay]) {
          byDay[shortDay].push({
            time: sDate.toLocaleTimeString('en-AE', { timeZone: tz, hour: '2-digit', minute: '2-digit' }),
            subject: s.subject,
            studentName: s.studentName,
            status: s.realStatus,
          });
        }
      }
    });
    return byDay;
  })();

  const [agendaExpanded, setAgendaExpanded] = useState(false);
  const visibleWeekDays = agendaExpanded ? WEEK_DAYS : WEEK_DAYS.slice(0, 4);


  return (
    <div className="min-h-screen bg-[#F8F6F1]">
      <Navbar isLoggedIn isTeacher />

      <div className="pt-16">
        {/* Header */}
        <div className="bg-[#0D1B2A]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
            <div className="flex items-start justify-between gap-4 flex-wrap">
              <div className="flex items-center gap-4">
                <img src={teacherAvatar} alt={teacherName} className="w-14 h-14 rounded-xl object-cover border-2 border-[#C8962A]/30" />
                <div>
                  <p className="text-[#9CA3AF] text-sm">Teacher Dashboard</p>
                  <h1 className="text-white" style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.75rem' }}>
                    {teacherName}
                  </h1>
                </div>
              </div>
              <div className="flex items-center gap-3">
                {profileStatus === 'approved' ? (
                  <div className="flex items-center gap-2 px-3 py-2 bg-emerald-500/15 border border-emerald-500/20 rounded-xl">
                    <CheckCircle className="w-4 h-4 text-emerald-400" />
                    <span className="text-emerald-400 text-xs" style={{ fontWeight: 600 }}>Profile Approved</span>
                  </div>
                ) : profileStatus === 'rejected' ? (
                  <div className="flex items-center gap-2 px-3 py-2 bg-red-500/15 border border-red-500/20 rounded-xl">
                    <XCircle className="w-4 h-4 text-red-400" />
                    <span className="text-red-400 text-xs" style={{ fontWeight: 600 }}>Approval Rejected</span>
                  </div>
                ) : (
                  <div className="flex items-center gap-2 px-3 py-2 bg-[#C8962A]/15 border border-[#C8962A]/20 rounded-xl">
                    <AlertCircle className="w-4 h-4 text-[#C8962A]" />
                    <span className="text-[#C8962A] text-xs" style={{ fontWeight: 600 }}>Pending Review</span>
                  </div>
                )}
                <Link to="/settings/teacher" className="flex items-center gap-2 px-3 py-2 bg-white/10 text-white rounded-xl text-xs hover:bg-white/20 transition-colors">
                  <Settings className="w-4 h-4" /> Edit Profile
                </Link>
              </div>
            </div>
          </div>

          {/* Tabs */}
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex gap-1 border-b border-white/10">
              {(['overview', 'sessions', 'availability'] as const).map(tab => (
                <button
                  key={tab}
                  onClick={() => setActiveTab(tab)}
                  className={`px-5 py-3 text-sm capitalize transition-colors duration-150 border-b-2 -mb-px ${activeTab === tab ? 'border-[#C8962A] text-white' : 'border-transparent text-white/50 hover:text-white/80'
                    }`}
                  style={{ fontWeight: activeTab === tab ? 600 : 400 }}
                >
                  {tab}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          {activeTab === 'overview' && (
            <div className="space-y-6">
              {/* Stats */}
              <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
                {[
                  { icon: DollarSign, label: 'Earnings', value: typeof earningsThisMonth === 'number' ? `AED ${earningsThisMonth}` : `AED ${Number(earningsThisMonth).toFixed(2)}`, sub: 'All-time earnings', color: '#C8962A' },
                  { icon: CheckCircle, label: 'Lessons Completed', value: String(lessonsCompleted), sub: 'Completed sessions', color: '#0D1B2A' },
                  { icon: Calendar, label: 'Upcoming Sessions', value: String(upcomingCount), sub: nextSessionSub, color: '#C8962A' },
                  { icon: Star, label: 'Rating', value: teacherRating, sub: 'Based on your sessions', color: '#0D1B2A' },
                  { icon: Shield, label: 'Reputation Score', value: `${reputationScore}%`, sub: 'Keep it high to attract students', color: '#C8962A' },
                ].map(stat => (
                  <div key={stat.label} className="bg-white rounded-2xl p-5 border border-[rgba(13,27,42,0.06)]">
                    <div className="flex items-center gap-3 mb-3">
                      <div className="w-9 h-9 rounded-lg flex items-center justify-center" style={{ background: `${stat.color}15` }}>
                        <stat.icon className="w-5 h-5" style={{ color: stat.color }} />
                      </div>
                    </div>
                    <div style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.5rem', color: '#0D1B2A' }}>
                      {stat.value}
                    </div>
                    <p className="text-[#9CA3AF] text-xs mt-0.5">{stat.label}</p>
                    <p className="text-emerald-600 text-xs mt-1">{stat.sub}</p>
                  </div>
                ))}
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
                {/* Weekly Agenda */}
                <div className="lg:col-span-2 bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] overflow-hidden">
                  <div className="px-6 pt-5 pb-4 flex items-center justify-between border-b border-[rgba(13,27,42,0.06)]">
                    <div className="flex items-center gap-2.5">
                      <div className="w-8 h-8 rounded-lg flex items-center justify-center" style={{ background: '#0D1B2A10' }}>
                        <Calendar className="w-4 h-4 text-[#0D1B2A]" />
                      </div>
                      <div>
                        <h3 style={{ fontFamily: 'Fraunces, serif', fontWeight: 600, fontSize: '1rem', color: '#0D1B2A' }}>Weekly Agenda</h3>
                        <p className="text-xs text-[#9CA3AF] -mt-0.5">This Week</p>
                      </div>
                    </div>
                    <span className="text-xs text-[#0D1B2A] border border-[rgba(13,27,42,0.12)] rounded-lg px-3 py-1.5 font-semibold">
                      {upcomingSessions.filter((s: any) => {
                        const sDate = new Date(s.scheduledDate);
                        const now = new Date();
                        const dayOfWeek = now.getDay();
                        const diffToMon = dayOfWeek === 0 ? -6 : 1 - dayOfWeek;
                        const weekStart = new Date(now); weekStart.setHours(0,0,0,0); weekStart.setDate(now.getDate() + diffToMon);
                        const weekEnd = new Date(weekStart); weekEnd.setDate(weekStart.getDate() + 7);
                        return sDate >= weekStart && sDate < weekEnd;
                      }).length} sessions this week
                    </span>
                  </div>

                  <div className="divide-y divide-[rgba(13,27,42,0.05)]">
                    {visibleWeekDays.map((day, i) => {
                      const sessions = weeklyAgendaData[day] || [];
                      const hasClasses = sessions.length > 0;
                      return (
                        <div key={day} className={`px-6 py-4 flex gap-5 items-start transition-colors ${hasClasses ? 'hover:bg-[#F8F6F1]/70' : 'opacity-60'}`}>
                          {/* Day label */}
                          <div className="w-28 flex-shrink-0">
                            <p className="text-sm text-[#0D1B2A]" style={{ fontWeight: 700 }}>{WEEK_DAYS_FULL[i]}</p>
                            {hasClasses ? (
                              <p className="text-[11px] mt-0.5" style={{ color: '#C8962A', fontWeight: 600 }}>
                                {sessions.length} Session{sessions.length > 1 ? 's' : ''}
                              </p>
                            ) : (
                              <p className="text-[11px] text-[#9CA3AF] mt-0.5">No Sessions</p>
                            )}
                          </div>

                          {/* Sessions list */}
                          <div className="flex-1 space-y-1.5">
                            {hasClasses ? sessions.map((s, idx) => (
                              <div key={idx} className="flex items-center gap-3">
                                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 flex-shrink-0" />
                                <span className="text-xs text-[#6B7280] font-mono w-12 flex-shrink-0">{s.time}</span>
                                <span className="text-sm text-[#0D1B2A]" style={{ fontWeight: 500 }}>{s.subject}</span>
                                {s.status === 'pending' && (
                                  <span className="px-1.5 py-0.5 rounded-full text-[9px] bg-amber-100 text-amber-800 font-bold tracking-wide animate-pulse">PENDING</span>
                                )}
                              </div>
                            )) : (
                              <div className="flex items-center gap-2">
                                <span className="w-6 h-px bg-[#E5E7EB]" />
                                <span className="text-xs text-[#D1D5DB]">—</span>
                              </div>
                            )}
                          </div>

                          <ArrowRight className="w-4 h-4 text-[#D1D5DB] flex-shrink-0 self-center" />
                        </div>
                      );
                    })}
                  </div>

                  {/* View Full Week toggle */}
                  <div className="px-6 py-3 border-t border-[rgba(13,27,42,0.06)]">
                    <button
                      onClick={() => setAgendaExpanded(!agendaExpanded)}
                      className="flex items-center gap-1.5 mx-auto text-[#C8962A] text-xs hover:underline"
                      style={{ fontWeight: 600 }}
                    >
                      {agendaExpanded ? 'Show Less' : 'View Full Week'}
                      <ArrowRight className={`w-3.5 h-3.5 transition-transform ${agendaExpanded ? 'rotate-90' : 'rotate-0'}`} />
                    </button>
                  </div>
                </div>

                {/* Upcoming Sessions */}
                <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] p-5">
                  <h3 style={{ fontFamily: 'Fraunces, serif', fontWeight: 600, fontSize: '1rem', color: '#0D1B2A' }} className="mb-4">
                    Next Sessions
                  </h3>
                  <div className="space-y-3">
                    {upcomingSessions.length === 0 ? (
                      <p className="text-xs text-[#9CA3AF]">No upcoming sessions</p>
                    ) : (
                      upcomingSessions.slice(0, 3).map(s => (
                        <div key={s.id} className="bg-[#F8F6F1] rounded-xl p-3 space-y-1.5">
                          <div className="flex items-center justify-between gap-2 flex-wrap">
                            <p className="text-[#0D1B2A] text-sm" style={{ fontWeight: 600 }}>{s.subject}</p>
                            <div className="flex items-center gap-2">
                              {s.realStatus === 'pending' && (
                                <span className="px-1.5 py-0.5 rounded-full text-[8px] bg-amber-100 text-amber-800 font-bold tracking-wider animate-pulse">
                                  PENDING
                                </span>
                              )}
                              <button
                                onClick={() => setSelectedSession(s)}
                                className="text-[10px] text-[#C8962A] hover:underline font-semibold"
                              >
                                Details
                              </button>
                            </div>
                          </div>
                          <p className="text-[#9CA3AF] text-xs">Student: {s.studentName}</p>
                          <div className="flex items-center justify-between gap-2 mt-2">
                            <span className="text-[#C8962A] text-xs">{s.date} · {s.time}</span>
                            {s.realStatus === 'pending' ? (
                              <div className="flex gap-1">
                                <button
                                  onClick={() => handleApprove(Number(s.id))}
                                  className="px-2 py-0.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-[10px] font-semibold transition-colors"
                                >
                                  Approve
                                </button>
                                <button
                                  onClick={() => handleReject(Number(s.id))}
                                  className="px-2 py-0.5 bg-red-600 hover:bg-red-700 text-white rounded text-[10px] font-semibold transition-colors"
                                >
                                  Reject
                                </button>
                              </div>
                            ) : (
                              s.tutoringMode === 'remote' && s.meetingLink && s.realStatus === 'approved' && (
                                <a href={s.meetingLink} className="text-[#9CA3AF] hover:text-[#C8962A] transition-colors" target="_blank" rel="noopener noreferrer">
                                  <ExternalLink className="w-3.5 h-3.5" />
                                </a>
                              )
                            )}
                          </div>
                          {s.tutoringMode === 'in_person' && s.studentAddress && (
                            <p className="text-[#0D1B2A] text-[10px] pt-1.5 border-t border-[rgba(13,27,42,0.04)] truncate" title={s.studentAddress}>
                              <span style={{ fontWeight: 600 }}>Addr:</span> {s.studentAddress}
                            </p>
                          )}

                          {(s.realStatus === 'approved' || s.realStatus === 'confirmed') && (
                            <div className="pt-2 border-t border-[rgba(13,27,42,0.04)] mt-2 flex flex-col gap-1">
                              {!s.sessionStartedAt ? (
                                s.sessionStartTutor ? (
                                  <span className="text-[10px] text-[#9CA3AF] italic">Waiting for student to start...</span>
                                ) : (
                                  <div className="flex flex-col gap-1">
                                    {s.sessionStartStudent && (
                                      <span className="text-[10px] text-emerald-600 font-semibold">Student is waiting to start!</span>
                                    )}
                                    <button
                                      onClick={() => handleStartSession(Number(s.id))}
                                      className="w-full text-center py-1 bg-[#C8962A] hover:bg-[#b8851f] text-white rounded text-[10px] font-semibold transition-colors"
                                    >
                                      Start Session
                                    </button>
                                  </div>
                                )
                              ) : !s.sessionEndedAt ? (
                                s.sessionEndTutor ? (
                                  <span className="text-[10px] text-[#9CA3AF] italic">Waiting for student to end...</span>
                                ) : (
                                  <div className="flex flex-col gap-1">
                                    {s.sessionEndStudent && (
                                      <span className="text-[10px] text-emerald-600 font-semibold">Student has ended. Confirm end!</span>
                                    )}
                                    <button
                                      onClick={() => handleEndSession(Number(s.id))}
                                      className="w-full text-center py-1 bg-red-600 hover:bg-red-700 text-white rounded text-[10px] font-semibold transition-colors"
                                    >
                                      End Session
                                    </button>
                                  </div>
                                )
                              ) : null}
                              {['approved', 'confirmed'].includes(s.realStatus) && (
                                <div className="flex gap-1 mt-1">
                                  <button
                                    onClick={() => handleCompleteBooking(Number(s.id))}
                                    className="flex-1 text-center py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-[10px] font-semibold transition-colors"
                                  >
                                    Mark Completed
                                  </button>
                                  <button
                                    onClick={() => handleCancelBooking(Number(s.id))}
                                    className="flex-1 text-center py-1 bg-red-50 hover:bg-red-100 text-red-600 border border-red-200 rounded text-[10px] font-semibold transition-colors"
                                  >
                                    Cancel Booking
                                  </button>
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                  <button onClick={() => setActiveTab('sessions')} className="block w-full text-center text-xs text-[#C8962A] hover:underline mt-3">
                    View all sessions →
                  </button>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'sessions' && (
            <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] overflow-hidden">
              <div className="px-5 py-4 border-b border-[rgba(13,27,42,0.06)] flex items-center justify-between flex-wrap gap-2">
                <h3 style={{ fontFamily: 'Fraunces, serif', fontWeight: 600, fontSize: '1.1rem', color: '#0D1B2A' }}>My Sessions</h3>
                <div className="flex bg-[#F8F6F1] rounded-xl p-1 gap-1">
                  {(['upcoming', 'completed', 'past', 'rejected', 'expired'] as const).map(subTab => (
                    <button
                      key={subTab}
                      onClick={() => setSessionSubTab(subTab)}
                      className={`px-3 py-1.5 rounded-lg text-xs capitalize transition-colors ${sessionSubTab === subTab
                          ? 'bg-white text-[#0D1B2A] shadow-sm'
                          : 'text-[#9CA3AF]'
                        }`}
                      style={{ fontWeight: sessionSubTab === subTab ? 600 : 400 }}
                    >
                      {subTab}
                    </button>
                  ))}
                </div>
              </div>
              <div className="divide-y divide-[rgba(13,27,42,0.06)]">
                {filteredSessions.length === 0 ? (
                  <div className="px-5 py-8 text-center text-[#9CA3AF] text-sm">
                    No {sessionSubTab} sessions found
                  </div>
                ) : (
                  filteredSessions.map(session => (
                    <div key={session.id} className="px-5 py-4 flex flex-col sm:flex-row sm:items-center gap-4 hover:bg-[#F8F6F1]/50 transition-colors">
                      <div className="w-10 h-10 rounded-xl bg-[#F8F6F1] flex items-center justify-center shrink-0">
                        <Calendar className="w-5 h-5 text-[#C8962A]" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <p className="text-[#0D1B2A] text-sm" style={{ fontWeight: 600 }}>{session.subject}</p>
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${session.tutoringMode === 'in_person'
                              ? 'bg-purple-100 text-purple-800'
                              : 'bg-blue-100 text-blue-800'
                            }`}>
                            {session.tutoringMode === 'in_person' ? 'In-Person' : 'Remote'}
                          </span>
                          {session.realStatus === 'pending' && (
                            <span className="px-2 py-0.5 rounded-full text-[10px] bg-amber-100 text-amber-800 font-bold tracking-wider animate-pulse">
                              PENDING APPROVAL
                            </span>
                          )}
                          {session.realStatus === 'approved' && (
                            <span className="px-2 py-0.5 rounded-full text-[10px] bg-emerald-100 text-emerald-800 font-bold tracking-wider">
                              APPROVED
                            </span>
                          )}
                          {session.realStatus === 'rejected' && (
                            <span className="px-2 py-0.5 rounded-full text-[10px] bg-red-100 text-red-800 font-bold tracking-wider">
                              REJECTED
                            </span>
                          )}
                          {session.realStatus === 'cancelled' && (
                            <span className="px-2 py-0.5 rounded-full text-[10px] bg-gray-100 text-gray-800 font-bold tracking-wider">
                              CANCELLED
                            </span>
                          )}
                        </div>
                        {(session.realStatus === 'rejected' || (session.realStatus === 'cancelled' && session.rejectionReason)) && (
                          <div className="mt-2 text-xs bg-red-50 border border-red-200 text-red-700 px-3 py-2 rounded-xl">
                            <span style={{ fontWeight: 600 }}>Cancellation / Rejection Reason:</span> {session.rejectionReason || 'No reason provided.'}
                          </div>
                        )}
                        <p className="text-[#9CA3AF] text-xs mt-0.5">{session.date} · {session.time} · {session.duration}min · Student: {session.studentName}</p>
                        {session.tutoringMode === 'in_person' && session.studentAddress && (
                          <p className="text-[#0D1B2A] text-xs mt-1 bg-[#F8F6F1] px-2 py-1 rounded-lg border border-[rgba(13,27,42,0.04)] inline-block">
                            <span style={{ fontWeight: 600 }}>Address:</span> {session.studentAddress}
                          </p>
                        )}
                        {session.tutoringMode === 'remote' && session.meetingLink && session.realStatus === 'approved' && (
                          <div className="mt-1 flex items-center gap-1.5">
                            <span className="text-[#9CA3AF] text-xs">Meeting:</span>
                            <a href={session.meetingLink} className="text-[#C8962A] hover:underline text-xs flex items-center gap-0.5" target="_blank" rel="noopener noreferrer">
                              Join Meeting <ExternalLink className="w-3 h-3" />
                            </a>
                          </div>
                        )}
                        {/* Session tracking controls */}
                        {(session.realStatus === 'approved' || session.realStatus === 'confirmed') && (
                          <div className="pt-2 border-t border-[rgba(13,27,42,0.04)] mt-2 flex flex-col gap-1 items-start">
                            {!session.sessionStartedAt ? (
                              session.sessionStartTutor ? (
                                <span className="text-xs text-[#9CA3AF] italic">Waiting for student to start...</span>
                              ) : (
                                <div className="flex flex-col gap-1 items-start">
                                  {session.sessionStartStudent && (
                                    <span className="text-xs text-emerald-600 font-semibold">Student is waiting to start!</span>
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
                              session.sessionEndTutor ? (
                                <span className="text-xs text-[#9CA3AF] italic">Waiting for student to end...</span>
                              ) : (
                                <div className="flex flex-col gap-1 items-start">
                                  {session.sessionEndStudent && (
                                    <span className="text-xs text-emerald-600 font-semibold">Student has ended. Confirm end!</span>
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

                        {session.realStatus === 'completed' && session.extraAmount > 0 && (
                          <div className="mt-2 text-xs bg-amber-500/10 border border-amber-500/20 p-2.5 rounded-xl max-w-xs space-y-1">
                            <div className="flex justify-between font-semibold text-[#0D1B2A] gap-4">
                              <span>Overtime Fee:</span>
                              <span>AED {session.extraAmount.toFixed(2)}</span>
                            </div>
                            <div className="flex justify-between text-[10px]">
                              <span className="text-[#9CA3AF]">Status:</span>
                              <span className={session.extraPaymentStatus === 'completed' ? 'text-emerald-600 font-bold' : 'text-amber-600 font-bold animate-pulse'}>
                                {session.extraPaymentStatus === 'completed' ? 'Paid' : 'Pending Student Payment'}
                              </span>
                            </div>
                          </div>
                        )}
                      </div>
                      <div className="text-right flex flex-row sm:flex-col items-center sm:items-end justify-between sm:justify-start gap-2 shrink-0">
                        <div>
                          <p className="text-[#C8962A] text-sm" style={{ fontWeight: 600 }}>AED {session.totalPaid}</p>
                          <div className="flex gap-2 items-center justify-end flex-wrap mt-1">
                            {session.paymentStatus && (
                              <span className="shrink-0 px-2 py-0.5 rounded-full text-[9px] bg-amber-100 text-amber-800 font-bold uppercase tracking-wider">
                                {session.paymentStatus.replace('_', ' ')}
                              </span>
                            )}
                            {session.realStatus === 'completed' && (
                              <span className="shrink-0 px-2 py-0.5 rounded-full text-[9px] bg-amber-500/15 text-amber-600 font-bold uppercase tracking-wider">
                                Payout: {session.payoutStatus || 'pending'}
                              </span>
                            )}
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-1.5 justify-end">
                          <button
                            onClick={() => setSelectedSession(session)}
                            className="px-3 py-1 bg-white hover:bg-[#F8F6F1] text-[#0D1B2A] border border-[rgba(13,27,42,0.12)] rounded-lg text-xs font-semibold shadow-sm transition-colors"
                          >
                            View Details
                          </button>
                          {session.realStatus === 'pending' && (
                            <>
                              <button
                                onClick={() => handleApprove(Number(session.id))}
                                className="px-3 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-semibold shadow-sm transition-colors"
                              >
                                Approve
                              </button>
                              <button
                                onClick={() => handleReject(Number(session.id))}
                                className="px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded-lg text-xs font-semibold shadow-sm transition-colors"
                              >
                                Reject
                              </button>
                            </>
                          )}
                          {['approved', 'confirmed'].includes(session.realStatus) && (
                            <>
                              <button
                                onClick={() => handleCompleteBooking(Number(session.id))}
                                className="px-3 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-semibold shadow-sm transition-colors"
                              >
                                Mark Completed
                              </button>
                              <button
                                onClick={() => handleCancelBooking(Number(session.id))}
                                className="px-3 py-1 bg-red-50 hover:bg-red-100 text-red-600 border border-red-200 rounded-lg text-xs font-semibold shadow-sm transition-colors"
                              >
                                Cancel Booking
                              </button>
                            </>
                          )}
                        </div>
                      </div>
                    </div>
                  ))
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
          )}

          {activeTab === 'availability' && (() => {
            const bookedKeys = new Set<string>();
            allBookingsForCalendar.forEach((s: any) => {
              const isBlockingStatus = s.status === 'pending' || s.status === 'approved' || s.status === 'confirmed';
              const sessionStart = new Date(s.scheduled_date);
              const sessionEnd = new Date(sessionStart.getTime() + s.duration_minutes * 60 * 1000);
              const isFuture = sessionEnd.getTime() > new Date().getTime();
              
              if (s.scheduled_date && isBlockingStatus && isFuture) {
                try {
                  const d = new Date(s.scheduled_date);
                  const dayName = d.toLocaleDateString('en-US', { timeZone: teacherTimezone, weekday: 'short' });
                  const localTime = d.toLocaleTimeString('en-US', { timeZone: teacherTimezone, hour12: false, hour: '2-digit', minute: '2-digit' });
                  bookedKeys.add(`${dayName}-${localTime}`);
                } catch (e) {
                  console.error('Error parsing scheduled_date for booked set:', e);
                }
              }
            });

            const DAYS_FULL = {
              Mon: 'Monday',
              Tue: 'Tuesday',
              Wed: 'Wednesday',
              Thu: 'Thursday',
              Fri: 'Friday',
              Sat: 'Saturday',
              Sun: 'Sunday'
            };

            // Count total available slots across all days
            let totalAvailable = 0;
            DAYS.forEach(day => {
              const slots = availabilityGrid[day] || [];
              const availableSlots = slots.filter((slot: any) => {
                const startTime = typeof slot === 'string' ? slot : slot.start;
                const key = `${day}-${startTime}`;
                return !bookedKeys.has(key);
              });
              totalAvailable += availableSlots.length;
            });

            return (
              <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] overflow-hidden">
                <div className="px-5 py-4 border-b border-[rgba(13,27,42,0.06)] flex items-center justify-between">
                  <div>
                    <h3 style={{ fontFamily: 'Fraunces, serif', fontWeight: 600, fontSize: '1.1rem', color: '#0D1B2A' }}>Available Slots</h3>
                    <p className="text-[#9CA3AF] text-xs mt-0.5">
                      All times in {getTimezoneAbbr(teacherTimezone)} · {totalAvailable} active available slots
                    </p>
                  </div>
                  <Link to="/settings/teacher" className="flex items-center gap-1.5 text-xs text-[#C8962A] hover:underline">
                    <Settings className="w-3.5 h-3.5" /> Manage in Settings
                  </Link>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6 p-6">
                  {DAYS.map(day => {
                    const slots = availabilityGrid[day] || [];

                    return (
                      <div key={day} className="bg-white rounded-2xl border border-[rgba(13,27,42,0.08)] p-5 flex flex-col shadow-sm">
                        <h4 style={{ fontFamily: 'Fraunces, serif', fontWeight: 600, color: '#0D1B2A' }} className="border-b border-[rgba(13,27,42,0.06)] pb-2 mb-3 text-sm">
                          {DAYS_FULL[day as keyof typeof DAYS_FULL]}
                        </h4>
                        <div className="space-y-2 flex-1">
                          {slots.length === 0 ? (
                            <p className="text-xs text-[#9CA3AF] italic">No slots configured</p>
                          ) : (
                            slots.map((slot: any, idx: number) => {
                              const startTime = typeof slot === 'string' ? slot : slot.start;
                              const key = `${day}-${startTime}`;
                              const isBooked = bookedKeys.has(key);
                              let endTime = '';
                              let dur = 30;
                              if (typeof slot === 'string') {
                                const [h, m] = slot.split(':').map(Number);
                                let eh = h;
                                let em = m + 30;
                                if (em >= 60) { eh += 1; em -= 60; }
                                endTime = `${String(eh).padStart(2, '0')}:${String(em).padStart(2, '0')}`;
                              } else {
                                endTime = slot.end;
                                const [sh, sm] = slot.start.split(':').map(Number);
                                const [eh, em] = slot.end.split(':').map(Number);
                                dur = (eh * 60 + em) - (sh * 60 + sm);
                              }
                              return (
                                <div
                                  key={idx}
                                  className={`flex items-center justify-between rounded-xl px-3 py-2 border transition-all ${
                                    isBooked
                                      ? 'bg-[#E5E7EB] border-transparent opacity-55 blur-[0.6px] cursor-not-allowed select-none'
                                      : 'bg-[#F8F6F1] border-[rgba(13,27,42,0.03)]'
                                  }`}
                                >
                                  <span className={`text-xs font-semibold ${isBooked ? 'text-[#4B5563]' : 'text-[#0D1B2A]'}`}>{startTime} - {endTime}</span>
                                  <span className={`text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full ${
                                    isBooked
                                      ? 'bg-gray-300 text-[#4B5563]'
                                      : 'bg-[#C8962A]/10 text-[#C8962A]'
                                  }`}>
                                    {isBooked ? 'Booked' : `${dur} min`}
                                  </span>
                                </div>
                              );
                            })
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })()}
        </div>
      </div>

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
                  src={selectedSession.studentAvatar}
                  alt={selectedSession.studentName}
                  className="w-14 h-14 rounded-xl object-cover border border-white/20"
                />
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="font-semibold text-lg" style={{ fontFamily: 'Fraunces, serif' }}>
                      {selectedSession.subject}
                    </h3>
                    <span className={`px-2 py-0.5 rounded-full text-[9px] font-bold uppercase tracking-wider ${selectedSession.tutoringMode === 'in_person'
                        ? 'bg-purple-500/20 text-purple-300'
                        : 'bg-blue-500/20 text-blue-300'
                      }`}>
                      {selectedSession.tutoringMode === 'in_person' ? 'In-Person' : 'Remote'}
                    </span>
                  </div>
                  <p className="text-white/70 text-xs mt-0.5">Student: {selectedSession.studentName}</p>
                </div>
              </div>
            </div>

            {/* Content */}
            <div className="p-6 space-y-5 max-h-[60vh] overflow-y-auto">
              {/* Top Stats Grid */}
              <div className="grid grid-cols-2 gap-4 bg-[#F8F6F1] p-4 rounded-xl border border-[rgba(13,27,42,0.03)]">
                <div>
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Status</span>
                  <span className={`inline-block mt-1 px-2.5 py-0.5 rounded-full text-xs font-bold ${selectedSession.realStatus === 'pending'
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
                {selectedSession.realStatus === 'completed' && (
                  <div>
                    <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Payout Status</span>
                    <span className="text-amber-600 font-bold text-xs block mt-1">
                      {(selectedSession.payoutStatus || 'pending').toString().toUpperCase()}
                      {(selectedSession.payoutStatus || 'pending') === 'pending' && (
                        <span className="text-[9.5px] text-gray-500 font-normal ml-0.5">(Stripe Launch Pending)</span>
                      )}
                    </span>
                  </div>
                )}
                <div>
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Scheduled Time</span>
                  <span className="text-[#0D1B2A] font-semibold text-xs block mt-1">{selectedSession.date} at {selectedSession.time}</span>
                </div>
                <div>
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Duration</span>
                  <span className="text-[#0D1B2A] font-semibold text-xs block mt-1">{selectedSession.duration} minutes</span>
                </div>
                <div>
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Student Rating</span>
                  <span className="text-[#0D1B2A] font-semibold text-xs block mt-1">
                    {selectedSession.rating ? `${selectedSession.rating} ★` : 'N/A'}
                  </span>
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
                        <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold ${selectedSession.extraPaymentStatus === 'completed' ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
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
                <button
                  onClick={() => handleViewStudentProfile(selectedSession.studentId)}
                  disabled={studentProfileLoading}
                  className="px-4 py-2 bg-[#C8962A]/10 text-[#C8962A] hover:bg-[#C8962A]/20 rounded-xl text-xs font-bold transition-colors flex items-center gap-1.5"
                >
                  {studentProfileLoading ? 'Loading...' : 'View Profile'}
                </button>
                <button
                  onClick={() => handleMessageUser(selectedSession.studentId)}
                  disabled={messagingUserLoading}
                  className="px-4 py-2 bg-[#0D1B2A] text-white hover:bg-[#1a2d45] rounded-xl text-xs font-bold transition-colors disabled:opacity-50 flex items-center gap-1.5"
                >
                  {messagingUserLoading ? 'Connecting...' : 'Chat with Student'}
                </button>
                {['approved', 'confirmed'].includes(selectedSession.realStatus) && (
                  <button
                    onClick={() => handleCancelBooking(Number(selectedSession.id))}
                    className="px-4 py-2 bg-red-50 hover:bg-red-100 text-red-600 border border-red-200 rounded-xl text-xs font-bold transition-colors"
                  >
                    Cancel Booking
                  </button>
                )}
              </div>
              <div className="flex gap-2">
                <button
                  onClick={() => setSelectedSession(null)}
                  className="px-4 py-2 bg-white hover:bg-gray-100 text-[#0D1B2A] border border-gray-200 rounded-xl text-xs font-bold transition-colors"
                >
                  Close
                </button>
                {selectedSession.realStatus === 'pending' && (
                  <>
                    <button
                      onClick={() => handleReject(Number(selectedSession.id))}
                      className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded-xl text-xs font-bold transition-colors"
                    >
                      Reject
                    </button>
                    <button
                      onClick={() => handleApprove(Number(selectedSession.id))}
                      className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold transition-colors"
                    >
                      Approve
                    </button>
                  </>
                )}
                {['approved', 'confirmed'].includes(selectedSession.realStatus) && (
                  <>
                    {!selectedSession.sessionStartedAt ? (
                      !selectedSession.sessionStartTutor && (
                        <button
                          onClick={() => handleStartSession(selectedSession)}
                          className="px-4 py-2 bg-[#C8962A] hover:bg-[#b8851f] text-white rounded-xl text-xs font-bold transition-colors"
                        >
                          Start Session
                        </button>
                      )
                    ) : !selectedSession.sessionEndedAt ? (
                      !selectedSession.sessionEndTutor && (
                        <button
                          onClick={() => handleEndSession(Number(selectedSession.id))}
                          className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded-xl text-xs font-bold transition-colors"
                        >
                          End Session
                        </button>
                      )
                    ) : null}
                    <button
                      onClick={() => handleReportStudentNoShow(Number(selectedSession.id))}
                      className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white rounded-xl text-xs font-bold transition-colors"
                    >
                      Report Student No-Show
                    </button>
                    <button
                      onClick={() => handleCompleteBooking(Number(selectedSession.id))}
                      className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold transition-colors"
                    >
                      Mark Completed
                    </button>
                  </>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {viewingStudentProfile && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-[#0D1B2A]/40 backdrop-blur-sm">
          <div className="bg-white w-full max-w-md rounded-2xl shadow-xl overflow-hidden border border-[rgba(13,27,42,0.06)] animate-in fade-in zoom-in-95 duration-200">
            {/* Header */}
            <div className="bg-[#0D1B2A] text-white p-6 relative">
              <button
                onClick={() => setViewingStudentProfile(null)}
                className="absolute top-4 right-4 text-white/70 hover:text-white transition-colors"
                aria-label="Close profile"
              >
                <X className="w-5 h-5" />
              </button>
              <div className="flex items-center gap-4">
                <img
                  src={viewingStudentProfile.avatar || defaultAvatar}
                  alt={viewingStudentProfile.name}
                  className="w-14 h-14 rounded-xl object-cover border border-white/20"
                />
                <div>
                  <h3 className="font-semibold text-lg" style={{ fontFamily: 'Fraunces, serif' }}>
                    {viewingStudentProfile.name}
                  </h3>
                  <p className="text-white/70 text-xs mt-0.5">{viewingStudentProfile.email}</p>
                </div>
              </div>
            </div>

            {/* Content */}
            <div className="p-6 space-y-4 max-h-[60vh] overflow-y-auto">
              {viewingStudentProfile.bio && (
                <div className="space-y-1">
                  <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Bio</span>
                  <p className="text-[#0D1B2A] text-xs leading-relaxed">{viewingStudentProfile.bio}</p>
                </div>
              )}

              <div className="space-y-1">
                <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Location</span>
                <p className="text-[#0D1B2A] text-xs font-semibold">{viewingStudentProfile.location || 'Not provided'}</p>
              </div>

              <div className="space-y-1">
                <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Timezone</span>
                <p className="text-[#0D1B2A] text-xs font-semibold">{viewingStudentProfile.timezone}</p>
              </div>

              {viewingStudentProfile.student_profile ? (
                <div className="space-y-3 pt-3 border-t border-[rgba(13,27,42,0.06)]">
                  {viewingStudentProfile.student_profile.grade_level && (
                    <div className="space-y-1">
                      <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Grade Level</span>
                      <p className="text-[#0D1B2A] text-xs font-semibold">{viewingStudentProfile.student_profile.grade_level}</p>
                    </div>
                  )}

                  {viewingStudentProfile.student_profile.learning_goals && (
                    <div className="space-y-1">
                      <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Learning Goals</span>
                      <p className="text-[#0D1B2A] text-xs leading-relaxed whitespace-pre-line">{viewingStudentProfile.student_profile.learning_goals}</p>
                    </div>
                  )}

                  {viewingStudentProfile.student_profile.preferred_subjects && (
                    <div className="space-y-1">
                      <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Preferred Subjects</span>
                      <div className="flex flex-wrap gap-1 mt-1">
                        {viewingStudentProfile.student_profile.preferred_subjects.split(',').map((subj: string) => (
                          <span key={subj} className="px-2.5 py-1 bg-[#F8F6F1] border border-[rgba(13,27,42,0.06)] text-[#0D1B2A] text-[10px] rounded-lg font-medium">
                            {subj.trim()}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {viewingStudentProfile.student_profile.languages && (
                    <div className="space-y-1">
                      <span className="text-[#9CA3AF] text-[9px] uppercase font-bold tracking-wider block">Languages</span>
                      <p className="text-[#0D1B2A] text-xs">{viewingStudentProfile.student_profile.languages}</p>
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-[#9CA3AF] text-xs italic pt-3 border-t border-[rgba(13,27,42,0.06)]">No student goals or subjects configured yet.</p>
              )}
            </div>

            {/* Footer */}
            <div className="bg-[#F8F6F1] px-6 py-4 flex justify-end border-t border-[rgba(13,27,42,0.06)]">
              <button
                onClick={() => setViewingStudentProfile(null)}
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
