import React from 'react';
import { Navigate, useLocation } from 'react-router';
import { useAuth } from '../context/AuthContext';
import { Loader2 } from 'lucide-react';

interface ProtectedRouteProps {
  children: React.ReactNode;
  requireAdmin?: boolean;
  requireTeacher?: boolean;
}

export function ProtectedRoute({ children, requireAdmin = false, requireTeacher = false }: ProtectedRouteProps) {
  const { accessToken, user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F8F6F1]">
        <Loader2 className="w-8 h-8 animate-spin text-[#0D1B2A]" />
      </div>
    );
  }

  if (!accessToken) {
    const isLogout = sessionStorage.getItem('muallim_logging_out') === 'true';
    if (isLogout) {
      sessionStorage.removeItem('muallim_logging_out');
      return <Navigate to="/login" replace />;
    }
    // Redirect to login page and keep the current URL to redirect back after logging in
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (requireAdmin) {
    const isAdmin = user?.is_staff || user?.is_superuser;
    if (!isAdmin) {
      // Admin only, user is not admin -> redirect to their user dashboard
      return <Navigate to="/dashboard" replace />;
    }
  }

  if (requireTeacher) {
    const isTeacher = user?.user_type === 'teacher' || user?.user_type === 'both' || user?.has_teacher_profile;
    if (!isTeacher) {
      // Teacher only, user is not a teacher -> redirect to student profile settings
      return <Navigate to="/settings" replace />;
    }
  }

  return <>{children}</>;
}
