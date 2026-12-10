import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { getEffectiveUserRole, getRoleHomeRoute, mustChangePassword } from '../utils/authRole';

// eslint-disable-next-line react/prop-types
const ProtectedRoute = ({ allowedRoles = [], children }) => {
  const { user, isAuthenticated, isInitializing } = useAuth();
  const location = useLocation();

  if (isInitializing) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="text-slate-600 font-semibold animate-pulse">
          Oturum doğrulanıyor...
        </div>
      </div>
    );
  }

  const loginPath = location.pathname.startsWith('/admin') ? '/admin-login' : '/login';

  if (!isAuthenticated || !user) {
    return <Navigate to={loginPath} state={{ from: location }} replace />;
  }

  if (mustChangePassword(user) && location.pathname !== '/sifre-belirle') {
    return <Navigate to="/sifre-belirle" replace />;
  }

  const role = getEffectiveUserRole(user);

  if (allowedRoles.length > 0 && !allowedRoles.includes(role)) {
    const homeRoute = getRoleHomeRoute(role, loginPath);
    if (homeRoute === location.pathname) {
      return <Navigate to={loginPath} replace />;
    }
    return <Navigate to={homeRoute} replace />;
  }

  return children;
};

export default ProtectedRoute;
