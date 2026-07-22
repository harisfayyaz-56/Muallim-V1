import { useState, useEffect } from 'react';
import { Link, useSearchParams, useNavigate } from 'react-router';
import { BookOpen, Mail, Loader, CheckCircle, AlertCircle, RefreshCw } from 'lucide-react';
import * as authAPI from '../../api/auth';
import { useAuth } from '../context/AuthContext';

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const [status, setStatus] = useState<'waiting' | 'verifying' | 'success' | 'error'>('waiting');
  const [email] = useState(searchParams.get('email') || '');
  const [fallbackUrl, setFallbackUrl] = useState(searchParams.get('fallback_url') || '');
  const [errorMessage, setErrorMessage] = useState('');
  const [resendStatus, setResendStatus] = useState<'idle' | 'sending' | 'sent' | 'error'>('idle');

  // OTP logic states
  const [otp, setOtp] = useState('');
  const [verifyingOtp, setVerifyingOtp] = useState(false);
  const [otpError, setOtpError] = useState('');
  const [devOtpCode, setDevOtpCode] = useState(searchParams.get('otp_code') || '');

  const navigate = useNavigate();
  const { setTokens } = useAuth();

  useEffect(() => {
    const uid = searchParams.get('uid');
    const token = searchParams.get('token');

    if (uid && token) {
      setStatus('verifying');
      verifyEmail(uid, token);
    }
  }, [searchParams]);

  const verifyEmail = async (uid: string, token: string) => {
    try {
      const response = await authAPI.verifyEmail({ uid, token });
      setStatus('success');

      // Auto-login: store tokens via AuthContext and redirect to dashboard
      if (response.access && response.refresh) {
        setTokens(response.access, response.refresh);
        setTimeout(() => navigate('/dashboard'), 2000);
      }
    } catch (err: any) {
      setStatus('error');
      setErrorMessage(err.message || 'Email verification failed');
      console.error(err);
    }
  };

  const handleOtpVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (otp.length !== 6) {
      setOtpError('Please enter a valid 6-digit code');
      return;
    }
    setOtpError('');
    setVerifyingOtp(true);
    // Temporarily set verifying state
    const originalStatus = status;
    setStatus('verifying');
    try {
      const response = await authAPI.verifyEmail({ email, otp });
      setStatus('success');
      if (response.access && response.refresh) {
        setTokens(response.access, response.refresh);
        setTimeout(() => navigate('/dashboard'), 2000);
      }
    } catch (err: any) {
      setStatus(originalStatus);
      setOtpError(err.message || 'Verification failed. Please check the code and try again.');
    } finally {
      setVerifyingOtp(false);
    }
  };

  const handleResend = async () => {
    if (!email || resendStatus === 'sending') return;
    setResendStatus('sending');
    try {
      const response = await authAPI.resendVerification(email);
      setResendStatus('sent');
      if (response && response.verify_url) {
        setFallbackUrl(response.verify_url);
      }
      if (response && response.otp) {
        setDevOtpCode(response.otp);
      }
      setTimeout(() => setResendStatus('idle'), 5000);
    } catch {
      setResendStatus('error');
      setTimeout(() => setResendStatus('idle'), 4000);
    }
  };

  return (
    <div className="min-h-screen bg-[#F8F6F1] flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-md">
        <div className="bg-white rounded-2xl shadow-sm border border-[rgba(13,27,42,0.08)] p-8 text-center">
          <Link to="/" className="flex items-center gap-2 justify-center mb-8">
            <div className="w-8 h-8 bg-[#0D1B2A] rounded-lg flex items-center justify-center">
              <BookOpen className="w-4 h-4 text-white" />
            </div>
            <span style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.25rem', color: '#0D1B2A' }}>
              muallim
            </span>
          </Link>

          {/* ─── Waiting / Verifying ─── */}
          {(status === 'waiting' || status === 'verifying') && (
            <>
              <div className="relative w-20 h-20 bg-[#F8F6F1] rounded-2xl flex items-center justify-center mx-auto mb-6">
                {status === 'verifying'
                  ? <Loader className="w-10 h-10 text-[#C8962A] animate-spin" />
                  : <Mail className="w-10 h-10 text-[#C8962A]" />}
              </div>

              <h1 style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.75rem', color: '#0D1B2A' }}>
                {status === 'verifying' ? 'Verifying your email...' : 'Check your inbox'}
              </h1>
              <p className="text-[#6B7280] mt-3 text-sm leading-relaxed max-w-sm mx-auto">
                {status === 'verifying'
                  ? 'Please wait while we verify your email and log you in...'
                  : email
                    ? <>We sent a verification link to <span className="font-semibold text-[#0D1B2A]">{email}</span>. Click it to activate your account.</>
                    : "We've sent a verification link to your email. Click the link to verify."}
              </p>

              {status === 'waiting' && (
                <>
                  <form onSubmit={handleOtpVerify} className="mt-8 space-y-4">
                    <div className="text-left">
                      <label className="block text-sm text-[#0D1B2A] mb-1.5" style={{ fontWeight: 500 }}>
                        Enter 6-Digit Verification Code
                      </label>
                      <input
                        type="text"
                        maxLength={6}
                        value={otp}
                        onChange={e => setOtp(e.target.value.replace(/\D/g, ''))}
                        placeholder="123456"
                        className="w-full text-center tracking-[0.5em] text-lg font-bold px-4 py-3 rounded-xl border border-[rgba(13,27,42,0.15)] bg-white text-[#0D1B2A] placeholder-[#9CA3AF] focus:outline-none focus:ring-2 focus:ring-[#C8962A]/30 focus:border-[#C8962A] transition-all"
                        required
                        disabled={verifyingOtp}
                      />
                      {otpError && (
                        <p className="mt-2 text-sm text-red-600 font-medium">
                          {otpError}
                        </p>
                      )}
                    </div>

                    <button
                      type="submit"
                      disabled={verifyingOtp || otp.length !== 6}
                      className="w-full py-3 bg-[#0D1B2A] text-white rounded-xl font-semibold hover:bg-[#1a2d45] transition-colors duration-150 disabled:opacity-50"
                    >
                      {verifyingOtp ? 'Verifying...' : 'Verify Code'}
                    </button>
                  </form>

                  {devOtpCode && (
                    <div className="mt-6 p-4 bg-amber-50 border border-amber-200 rounded-xl text-left">
                      <p className="text-amber-800 text-xs font-semibold uppercase tracking-wider mb-1">Development Mode OTP</p>
                      <p className="text-[#6B7280] text-xs">
                        Use this code to verify instantly: <span className="font-mono font-bold text-sm bg-white px-2 py-0.5 border rounded text-[#0D1B2A]">{devOtpCode}</span>
                      </p>
                    </div>
                  )}

                  <div className="relative my-8">
                    <div className="absolute inset-0 flex items-center">
                      <div className="w-full border-t border-[rgba(13,27,42,0.08)]" />
                    </div>
                    <div className="relative flex justify-center text-xs uppercase">
                      <span className="bg-white px-2 text-[#9CA3AF]">Or follow verification link</span>
                    </div>
                  </div>

                  <div className="bg-[#F8F6F1] rounded-xl p-4 text-left space-y-3">
                    <p className="text-sm text-[#0D1B2A]" style={{ fontWeight: 600 }}>What happens next?</p>
                    {[
                      { step: '1', text: 'Open the email from Muallim in your inbox' },
                      { step: '2', text: 'Type the 6-digit code from the email' },
                      { step: '3', text: "Click 'Verify Code'. You'll be logged in" },
                    ].map(item => (
                      <div key={item.step} className="flex items-center gap-3">
                        <div className="w-6 h-6 rounded-full bg-[#0D1B2A] text-white flex items-center justify-center text-xs shrink-0">
                          {item.step}
                        </div>
                        <p className="text-[#6B7280] text-sm">{item.text}</p>
                      </div>
                    ))}
                  </div>

                  <div className="mt-6 space-y-3">
                    <button
                      onClick={handleResend}
                      disabled={resendStatus === 'sending' || resendStatus === 'sent'}
                      className={`w-full flex items-center justify-center gap-2 py-3 rounded-xl border transition-colors text-sm ${resendStatus === 'sent'
                        ? 'border-emerald-300 bg-emerald-50 text-emerald-700 cursor-default'
                        : resendStatus === 'error'
                          ? 'border-red-300 bg-red-50 text-red-600'
                          : 'border-[rgba(13,27,42,0.15)] text-[#6B7280] hover:border-[#C8962A] hover:text-[#C8962A]'
                        }`}
                      style={{ fontWeight: 500 }}
                    >
                      {resendStatus === 'sending'
                        ? <Loader className="w-4 h-4 animate-spin" />
                        : <RefreshCw className="w-4 h-4" />}
                      {resendStatus === 'sent'
                        ? '✓ Email resent!'
                        : resendStatus === 'error'
                          ? 'Failed — try again'
                          : "Didn't get it? Resend email"}
                    </button>

                    <p className="text-[#9CA3AF] text-xs">
                      Wrong email?{' '}
                      <Link to="/register" className="text-[#C8962A] hover:underline">Sign up again</Link>
                    </p>
                  </div>

                  {fallbackUrl && (
                    <div className="mt-6 p-4 bg-amber-50 border border-amber-200 rounded-xl text-left">
                      <p className="text-amber-800 text-xs font-semibold uppercase tracking-wider mb-1">Development Fallback Mode</p>
                      <p className="text-[#6B7280] text-xs mb-3">
                        SMTP credentials are not configured or email sending failed. Click below to verify instantly via link:
                      </p>
                      <a
                        href={fallbackUrl}
                        className="w-full inline-flex items-center justify-center py-2.5 px-3 bg-[#0D1B2A] text-white rounded-lg text-xs font-semibold hover:bg-[#1a2d45] transition-colors"
                      >
                        Verify Instantly
                      </a>
                    </div>
                  )}
                </>
              )}
            </>
          )}

          {/* ─── Success ─── */}
          {status === 'success' && (
            <>
              <div className="relative w-20 h-20 bg-green-100 rounded-2xl flex items-center justify-center mx-auto mb-6">
                <CheckCircle className="w-10 h-10 text-green-600" />
              </div>
              <h1 style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.75rem', color: '#0D1B2A' }}>
                Email verified!
              </h1>
              <p className="text-[#6B7280] mt-3 text-sm leading-relaxed">
                Your account is active. Redirecting you to your dashboard...
              </p>
              <div className="mt-4 flex justify-center">
                <Loader className="w-5 h-5 text-[#C8962A] animate-spin" />
              </div>
            </>
          )}

          {/* ─── Error ─── */}
          {status === 'error' && (
            <>
              <div className="w-20 h-20 bg-red-100 rounded-2xl flex items-center justify-center mx-auto mb-6">
                <AlertCircle className="w-10 h-10 text-red-600" />
              </div>
              <h1 style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.75rem', color: '#0D1B2A' }}>
                Verification failed
              </h1>
              <p className="text-[#6B7280] mt-3 text-sm leading-relaxed">
                {errorMessage || 'The verification link may have expired or is invalid. Please try registering again.'}
              </p>
              <Link
                to="/register"
                className="w-full mt-6 bg-[#C8962A] hover:bg-[#B07F1F] text-white px-4 py-3 rounded-xl transition-colors duration-150 font-semibold inline-block"
              >
                Register Again
              </Link>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
