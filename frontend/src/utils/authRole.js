export const ROLE_HOME_ROUTES = {
  ADMIN: '/admin-panel',
  INSTRUCTOR: '/egitmen-panel',
  STUDENT: '/ogrenci-panel',
};

const getCandidateUserObjects = (authStateUser) => {
  if (!authStateUser || typeof authStateUser !== 'object') return [];
  return [
    authStateUser.user,
    authStateUser.profile?.user,
    authStateUser.profile,
    authStateUser,
  ].filter((candidate) => candidate && typeof candidate === 'object');
};

export const isAdminUser = (authStateUser) => {
  const candidates = getCandidateUserObjects(authStateUser);
  return candidates.some((candidate) => {
    const role = String(candidate.user_type || '').trim().toUpperCase();
    return (
      role === 'ADMIN' ||
      candidate.is_superuser === true ||
      candidate.is_staff === true
    );
  });
};

export const getEffectiveUserRole = (authStateUser) => {
  if (isAdminUser(authStateUser)) {
    return 'ADMIN';
  }

  const candidates = getCandidateUserObjects(authStateUser);
  for (const candidate of candidates) {
    const role = String(candidate.user_type || '').trim().toUpperCase();
    if (role) return role;
  }

  return '';
};

export const getRoleHomeRoute = (role, fallbackPath = '/login') => {
  const normalized = String(role || '').trim().toUpperCase();
  return ROLE_HOME_ROUTES[normalized] || fallbackPath;
};

export const mustChangePassword = (authStateUser) => {
  const candidates = getCandidateUserObjects(authStateUser);
  return candidates.some((candidate) => candidate.must_change_password === true);
};
