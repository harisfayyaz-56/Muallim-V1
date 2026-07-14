const API_BASE = '/api';

const authHeaders = (token: string) => ({
  Authorization: `Bearer ${token}`,
  'Content-Type': 'application/json',
});

export interface ReviewPayload {
  booking: number;
  rating: number;
  title: string;
  comment: string;
  teaching_quality?: number;
  communication?: number;
  punctuality?: number;
}

export const submitReview = async (token: string, data: ReviewPayload): Promise<any> => {
  const response = await fetch(`${API_BASE}/reviews/`, {
    method: 'POST',
    headers: authHeaders(token),
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    const msg = err.detail || Object.values(err)[0]?.[0] || 'Failed to submit review';
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
  }
  return response.json();
};

export const getTeacherReviews = async (teacherId: number): Promise<any[]> => {
  const response = await fetch(`${API_BASE}/reviews/?teacher=${teacherId}`);
  if (!response.ok) throw new Error('Failed to fetch reviews');
  return response.json();
};
