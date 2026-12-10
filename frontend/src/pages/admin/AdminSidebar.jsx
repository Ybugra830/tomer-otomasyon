import { useNavigate, useLocation } from 'react-router-dom';
import {
  LayoutDashboard,
  Users,
  UserCheck,
  ClipboardList,
  Megaphone,
  LogOut,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

const ADMIN_NAV_ITEMS = [
  { path: '/admin-panel', label: 'Genel Bakış', Icon: LayoutDashboard },
  { path: '/admin-ogrenciler', label: 'Öğrenci Yönetimi', Icon: Users },
  { path: '/admin-egitmen-ekle', label: 'Eğitmen Yönetimi', Icon: UserCheck },
  { path: '/admin-sinav-merkezi', label: 'Sınav Merkezi', Icon: ClipboardList },
  { path: '/admin-duyurular', label: 'Sistem Duyuruları', Icon: Megaphone },
];

const AdminSidebar = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, logout } = useAuth();

  const handleLogout = async () => {
    await logout();
    navigate('/admin-login', { replace: true });
  };

  const adminUser = user?.user || user;
  const displayName =
    `${adminUser?.first_name || adminUser?.ad || ''} ${adminUser?.last_name || adminUser?.soyad || ''}`.trim() ||
    'Yönetici Hesabı';

  const getLinkClass = (path) => {
    return location.pathname === path
      ? 'w-full text-left flex items-center gap-3 p-3 rounded-xl bg-blue-600 text-white font-bold shadow-md transition-all'
      : 'w-full text-left flex items-center gap-3 p-3 rounded-xl text-slate-400 hover:bg-slate-800 hover:text-white font-medium transition-all group';
  };

  const getIconClass = (path) => {
    return location.pathname === path
      ? 'w-5 h-5 text-white'
      : 'w-5 h-5 text-slate-500 group-hover:text-slate-300 transition-colors';
  };

  return (
    <aside className="w-full md:w-72 bg-slate-950 shadow-2xl flex flex-col relative z-10 shrink-0 min-h-[85vh]">
      <div className="p-8 border-b border-slate-800/50 flex items-center justify-center">
        <h2 className="text-xl font-black text-white tracking-widest uppercase">
          Süper Admin
        </h2>
      </div>

      <nav className="flex-grow p-6 space-y-2 overflow-y-auto">
        {ADMIN_NAV_ITEMS.map(({ path, label, Icon }) => (
          <button
            key={path}
            type="button"
            onClick={() => navigate(path)}
            className={getLinkClass(path)}
          >
            <Icon className={getIconClass(path)} />
            {label}
          </button>
        ))}
      </nav>

      <div className="p-6 border-t border-slate-800/50 mt-auto bg-slate-900/50 space-y-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-blue-600 flex items-center justify-center text-white font-bold text-lg shadow-inner">
            {displayName.charAt(0).toUpperCase()}
          </div>
          <div>
            <p className="text-sm font-bold text-white">{displayName}</p>
            <p className="text-xs text-slate-400">Sistem Yetkilisi</p>
          </div>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="w-full flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-slate-800/80 hover:bg-rose-600 text-slate-200 hover:text-white font-bold text-sm transition-colors border border-slate-700 hover:border-rose-500"
        >
          <LogOut className="w-4 h-4" />
          Çıkış Yap
        </button>
      </div>
    </aside>
  );
};

export default AdminSidebar;
