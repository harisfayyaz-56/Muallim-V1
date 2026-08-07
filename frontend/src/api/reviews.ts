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

export const updateReview = async (token: string, reviewId: number, data: Partial<ReviewPayload>): Promise<any> => {
  const response = await fetch(`${API_BASE}/reviews/${reviewId}/`, {
    method: 'PATCH',
    headers: authHeaders(token),
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    const msg = err.detail || Object.values(err)[0]?.[0] || 'Failed to update review';
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
  }
  return response.json();
};

export interface PaginatedReviews {
  count: number;
  next: string | null;
  previous: string | null;
  results: any[];
}

export const getTeacherReviews = async (teacherId: number, page = 1, pageSize = 5): Promise<PaginatedReviews> => {
  const response = await fetch(`${API_BASE}/reviews/?teacher=${teacherId}&page=${page}&page_size=${pageSize}`);
  if (!response.ok) throw new Error('Failed to fetch reviews');
  return response.json();
};
