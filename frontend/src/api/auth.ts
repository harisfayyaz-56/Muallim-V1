const API_URL = '/api';

export interface AuthResponse {
  access: string;
  refresh: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  password2: string;
  first_name?: string;
  last_name?: string;
  timezone?: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface VerifyEmailPayload {
  uid?: string;
  token?: string;
  email?: string;
  otp?: string;
}

export interface PasswordResetPayload {
  email: string;
}

export interface PasswordResetConfirmPayload {
  email: string;
  otp: string;
  new_password: string;
}

// Helper to handle bad response parsing robustly
async function handleError(res: Response, defaultMessage: string): Promise<never> {
  let errMsg = defaultMessage;
  try {
    const data = await res.json();
    errMsg = data.detail || data.non_field_errors?.[0] || data.email?.[0] || data.message || errMsg;
  } catch {
    try {
      const text = await res.text();
      errMsg = text || errMsg;
    } catch (_) {}
    if (!errMsg || errMsg === defaultMessage) {
      errMsg = `Server error (${res.status}): ${res.statusText || defaultMessage}`;
    }
  }
  throw new Error(errMsg);
}

// Register a new user
export async function register(payload: RegisterPayload) {
  const res = await fetch(`${API_URL}/auth/register/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    await handleError(res, 'Registration failed');
  }
  return res.json();
}

// Verify email with uid and token
export async function verifyEmail(payload: VerifyEmailPayload) {
  const res = await fetch(`${API_URL}/auth/verify-email/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    await handleError(res, 'Email verification failed');
  }
  return res.json();
}

// Set password by email
export async function setPasswordByEmail(payload: { email: string; password: string }) {
  const res = await fetch(`${API_URL}/auth/set-password-by-email/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    await handleError(res, 'Failed to set password');
  }
  return res.json();
}

// Resend verification email
export async function resendVerification(email: string) {
  const res = await fetch(`${API_URL}/auth/resend-verification/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email }),
  });
  if (!res.ok) {
    await handleError(res, 'Failed to resend verification email');
  }
  return res.json();
}

// Login with email and password
export async function login(payload: LoginPayload): Promise<AuthResponse> {
  const res = await fetch(`${API_URL}/auth/token/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    await handleError(res, 'Login failed');
  }
  return res.json();
}

// Google sign-in with id_token
export async function googleAuth(idToken: string, timezone?: string): Promise<AuthResponse> {
  const res = await fetch(`${API_URL}/auth/google/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id_token: idToken, timezone }),
  });
  if (!res.ok) {
    await handleError(res, 'Google authentication failed');
  }
  return res.json();
}

// Request password reset
export async function passwordResetRequest(payload: PasswordResetPayload) {
  const res = await fetch(`${API_URL}/auth/password-reset/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    await handleError(res, 'Password reset request failed');
  }
  return res.json();
}

// Verify password reset OTP
export async function passwordResetVerifyOtp(email: string, otp: string) {
  const res = await fetch(`${API_URL}/auth/password-reset-verify/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, otp }),
  });
  if (!res.ok) {
    await handleError(res, 'Invalid or expired code');
  }
  return res.json();
}

// Confirm password reset
export async function passwordResetConfirm(payload: PasswordResetConfirmPayload) {
  const res = await fetch(`${API_URL}/auth/password-reset-confirm/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    await handleError(res, 'Password reset failed');
  }
  return res.json();
}

// Logout (blacklist refresh token)
export async function logout(refreshToken: string) {
  const res = await fetch(`${API_URL}/auth/logout/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh: refreshToken }),
  });
  if (!res.ok) {
    await handleError(res, 'Logout failed');
  }
  return res.json();
}

// Refresh access token
export async function refreshToken(refreshToken: string): Promise<AuthResponse> {
  const res = await fetch(`${API_URL}/auth/token/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh: refreshToken }),
  });
  if (!res.ok) {
    await handleError(res, 'Token refresh failed');
  }
  return res.json();
}
