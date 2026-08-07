const API_BASE = '/api';

export interface AvailabilityGrid {
  Mon: string[];
  Tue: string[];
  Wed: string[];
  Thu: string[];
  Fri: string[];
  Sat: string[];
  Sun: string[];
}

export interface TeacherAvailabilityData {
  timezone: string;
  session_duration: '30' | '60';
  grid: AvailabilityGrid;
  slots_by_day?: Record<string, string[]>;
  slots_by_day_viewer?: Record<string, string[]>;
  viewer_timezone?: string;
}

export interface BookableSlot {
  time: string;
  utc: string;
  available: boolean;
}

export interface DateSlotsResponse {
  date: string;
  duration: number;
  teacher_timezone: string;
  viewer_timezone: string;
  slots: BookableSlot[];
}

export interface BookingPayload {
  teacher_id: number;
  subject: string;
  scheduled_date: string;
  duration_minutes: number;
  amount: string;
  description?: string;
  notes?: string;
  tutoring_mode?: 'remote' | 'in_person';
  student_address?: string;
}

export interface Booking {
  id: number;
  subject: string;
  scheduled_date: string;
  duration_minutes: number;
  status: string;
  amount: string;
  created_at: string;
  tutoring_mode: 'remote' | 'in_person';
  student_address?: string | null;
  meeting_link?: string | null;
}

const authHeaders = (token: string) => ({
  Authorization: `Bearer ${token}`,
  'Content-Type': 'application/json',
});

export const getMyAvailability = async (token: string): Promise<TeacherAvailabilityData> => {
  const response = await fetch(`${API_BASE}/teacher/me/availability/`, {
    headers: authHeaders(token),
  });
  if (!response.ok) throw new Error('Failed to fetch availability');
  return response.json();
};

export const updateMyAvailability = async (
  token: string,
  data: { grid: AvailabilityGrid; session_duration: '30' | '60' }
): Promise<TeacherAvailabilityData> => {
  const response = await fetch(`${API_BASE}/teacher/me/availability/`, {
    method: 'PATCH',
    headers: authHeaders(token),
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to save availability');
  }
  return response.json();
};

export const getTeacherAvailability = async (
  teacherId: string,
  viewerTimezone?: string,
  token?: string
): Promise<TeacherAvailabilityData> => {
  const params = viewerTimezone ? `?timezone=${encodeURIComponent(viewerTimezone)}` : '';
  const headers: Record<string, string> = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  const response = await fetch(`${API_BASE}/teacher/${teacherId}/availability/${params}`, {
    method: 'GET',
    headers,
  });
  if (!response.ok) throw new Error('Failed to fetch teacher availability');
  return response.json();
};

export const getTeacherSlotsForDate = async (
  teacherId: string,
  date: string,
  duration: number,
  viewerTimezone?: string,
  token?: string
): Promise<DateSlotsResponse> => {
  const params = new URLSearchParams({ date, duration: String(duration) });
  if (viewerTimezone) params.set('timezone', viewerTimezone);
  const headers: Record<string, string> = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  const response = await fetch(`${API_BASE}/teacher/${teacherId}/slots/?${params}`, {
    method: 'GET',
    headers,
  });
  if (!response.ok) throw new Error('Failed to fetch available slots');
  return response.json();
};

export const createBooking = async (token: string, data: BookingPayload): Promise<Booking> => {
  const response = await fetch(`${API_BASE}/bookings/`, {
    method: 'POST',
    headers: authHeaders(token),
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    const msg = err.scheduled_date?.[0] || err.detail || 'Failed to create booking';
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
  }
  return response.json();
};

export interface PaginatedBookings {
  count: number;
  next: string | null;
  previous: string | null;
  results: any[];
}

export const getMyBookings = async (
  token: string,
  role?: 'student' | 'teacher',
  page = 1,
  tab?: 'upcoming' | 'completed' | 'past' | 'rejected',
  status?: string
): Promise<PaginatedBookings> => {
  let url = role ? `${API_BASE}/bookings/?role=${role}` : `${API_BASE}/bookings/`;
  url += url.includes('?') ? `&page=${page}` : `?page=${page}`;
  if (tab) {
    url += `&tab=${tab}`;
  }
  if (status) {
    url += `&status=${status}`;
  }
  const response = await fetch(url, {
    headers: authHeaders(token),
  });
  if (!response.ok) throw new Error('Failed to fetch bookings');
  return response.json();
};

export const approveBooking = async (token: string, bookingId: number): Promise<any> => {
  const response = await fetch(`${API_BASE}/bookings/${bookingId}/approve/`, {
    method: 'POST',
    headers: authHeaders(token),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to approve booking');
  }
  return response.json();
};

export const rejectBooking = async (token: string, bookingId: number, reason?: string): Promise<any> => {
  const response = await fetch(`${API_BASE}/bookings/${bookingId}/reject/`, {
    method: 'POST',
    headers: {
      ...authHeaders(token),
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ reason }),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to reject booking');
  }
  return response.json();
};

export const startSession = async (token: string, bookingId: number): Promise<any> => {
  const response = await fetch(`${API_BASE}/bookings/${bookingId}/start_session/`, {
    method: 'POST',
    headers: authHeaders(token),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to start session');
  }
  return response.json();
};

export const endSession = async (token: string, bookingId: number): Promise<any> => {
  const response = await fetch(`${API_BASE}/bookings/${bookingId}/end_session/`, {
    method: 'POST',
    headers: authHeaders(token),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to end session');
  }
  return response.json();
};

export const payExtraFee = async (token: string, bookingId: number): Promise<any> => {
  const response = await fetch(`${API_BASE}/bookings/${bookingId}/pay_extra/`, {
    method: 'POST',
    headers: authHeaders(token),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to process overtime payment');
  }
  return response.json();
};

export const cancelBooking = async (token: string, bookingId: number): Promise<any> => {
  const response = await fetch(`${API_BASE}/bookings/${bookingId}/cancel/`, {
    method: 'POST',
    headers: authHeaders(token),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to cancel booking');
  }
  return response.json();
};

export const completeBooking = async (token: string, bookingId: number): Promise<any> => {
  const response = await fetch(`${API_BASE}/bookings/${bookingId}/complete/`, {
    method: 'POST',
    headers: authHeaders(token),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to complete booking');
  }
  return response.json();
};

export const reportTeacherNoShow = async (token: string, bookingId: number): Promise<any> => {
  const response = await fetch(`${API_BASE}/bookings/${bookingId}/report_teacher_no_show/`, {
    method: 'POST',
    headers: authHeaders(token),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to report teacher no-show');
  }
  return response.json();
};

export const reportStudentNoShow = async (token: string, bookingId: number): Promise<any> => {
  const response = await fetch(`${API_BASE}/bookings/${bookingId}/report_student_no_show/`, {
    method: 'POST',
    headers: authHeaders(token),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to report student no-show');
  }
  return response.json();
};

export const adminOverrideNoShow = async (token: string, bookingId: number): Promise<any> => {
  const response = await fetch(`${API_BASE}/bookings/${bookingId}/admin_override_no_show/`, {
    method: 'POST',
    headers: authHeaders(token),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to override no-show');
  }
  return response.json();
};

export const adminToggleDispute = async (token: string, bookingId: number): Promise<any> => {
  const response = await fetch(`${API_BASE}/bookings/${bookingId}/admin_toggle_dispute/`, {
    method: 'POST',
    headers: authHeaders(token),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to toggle dispute flag');
  }
  return response.json();
};

export interface StudentMetrics {
  completed_sessions: number;
  hours_learned: number;
  subjects_studied: number;
  avg_rating_given: number;
}

export const getStudentMetrics = async (token: string): Promise<StudentMetrics> => {
  const response = await fetch(`${API_BASE}/bookings/student_metrics/`, {
    headers: authHeaders(token),
  });
  if (!response.ok) throw new Error('Failed to fetch student metrics');
  return response.json();
};

export interface TeacherMetrics {
  total_earnings: string;
  unique_students: number;
  upcoming_sessions: number;
  next_session_date: string | null;
  rating: number | string;
  lessons_completed: number;
}

export const getTeacherMetrics = async (token: string): Promise<TeacherMetrics> => {
  const response = await fetch(`${API_BASE}/bookings/teacher_metrics/`, {
    headers: authHeaders(token),
  });
  if (!response.ok) throw new Error('Failed to fetch teacher metrics');
  return response.json();
};
