import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import AdminSidebar from './admin/AdminSidebar';
import {
  Users,
  UserCheck,
  Clock,
  FileCheck,
  CheckCircle2,
  XCircle,
  Globe,
  ArrowRight,
  Loader,
} from 'lucide-react';
import { getAdminDashboardStats } from '../services/AdminApi';

const AdminDashboard = () => {
  const navigate = useNavigate();
  const [dashboardData, setDashboardData] = useState({
    total_students: 0,
    active_instructors: 0,
    total_instructors: 0,
    pending_approvals: 0,
    approved_students: 0,
    rejected_students: 0,
    exams_solved_today: 0,
    language_distribution: [],
    recent_applications: [],
  });
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const fetchDashboardData = async () => {
      try {
        const data = await getAdminDashboardStats();
        setDashboardData((prev) => ({
          ...prev,
          ...data,
          language_distribution: Array.isArray(data?.language_distribution)
            ? data.language_distribution
            : [],
          recent_applications: Array.isArray(data?.recent_applications)
            ? data.recent_applications
            : [],
        }));
      } catch (error) {
        console.error('Dashboard verileri çekilirken hata:', error);
      } finally {
        setIsLoading(false);
      }
    };
    fetchDashboardData();
  }, []);

  const stats = [
    {
      title: 'Toplam Öğrenci',
      value: dashboardData.total_students,
      icon: <Users className="w-7 h-7 text-blue-600" />,
      bg: 'bg-blue-100',
      trend: 'Tek veri kaynağı (StudentProfile)',
    },
    {
      title: 'Bekleyen Onay',
      value: dashboardData.pending_approvals,
      icon: <Clock className="w-7 h-7 text-amber-600" />,
      bg: 'bg-amber-100',
      trend: 'İnceleme bekleyen başvurular',
    },
    {
      title: 'Onaylı Öğrenci',
      value: dashboardData.approved_students,
      icon: <CheckCircle2 className="w-7 h-7 text-emerald-600" />,
      bg: 'bg-emerald-100',
      trend: 'Aktif kayıtlı öğrenciler',
    },
    {
      title: 'Reddedilen Başvuru',
      value: dashboardData.rejected_students,
      icon: <XCircle className="w-7 h-7 text-rose-600" />,
      bg: 'bg-rose-100',
      trend: 'Reddedilmiş kayıtlar',
    },
    {
      title: 'Aktif Eğitmen',
      value: dashboardData.active_instructors,
      icon: <UserCheck className="w-7 h-7 text-indigo-600" />,
      bg: 'bg-indigo-100',
      trend: `Toplam ${dashboardData.total_instructors ?? dashboardData.active_instructors} eğitmen`,
    },
    {
      title: 'Bugün Çözülen Sınav',
      value: dashboardData.exams_solved_today,
      icon: <FileCheck className="w-7 h-7 text-purple-600" />,
      bg: 'bg-purple-100',
      trend: 'Son 24 saat',
    },
  ];

  const getStatusBadgeClasses = (app) => {
    const code = app.durum_code || app.durum;
    if (code === 'BEKLIYOR' || code === 'Bekliyor') {
      return {
        pill: 'bg-amber-50 text-amber-700 border-amber-100',
        dot: 'bg-amber-500',
      };
    }
    if (code === 'ONAYLANDI' || code === 'Onaylandı') {
      return {
        pill: 'bg-emerald-50 text-emerald-700 border-emerald-100',
        dot: 'bg-emerald-500',
      };
    }
    return {
      pill: 'bg-rose-50 text-rose-700 border-rose-100',
      dot: 'bg-rose-500',
    };
  };

  return (
    <div className="w-full flex flex-col md:flex-row min-h-[85vh] rounded-2xl overflow-hidden shadow-2xl border border-slate-200">
      <AdminSidebar />

      <main className="flex-grow min-w-0 bg-slate-50 p-6 md:p-10 overflow-auto">
        <div className="max-w-6xl mx-auto space-y-8">
          <div>
            <h1 className="text-3xl font-black text-slate-800 tracking-tight">Genel Bakış</h1>
            <p className="text-slate-500 font-medium mt-1">
              Sistem istatistikleri, öğrenci onay durumu ve dil/branş dağılımını buradan takip edebilirsiniz.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {stats.map((stat, idx) => (
              <div
                key={idx}
                className="bg-white rounded-2xl p-6 shadow-sm border border-slate-100 flex flex-col hover:shadow-md transition-shadow relative overflow-hidden group"
              >
                <div className="flex justify-between items-start mb-4">
                  <div className={`p-3 rounded-xl ${stat.bg}`}>{stat.icon}</div>
                </div>
                <div>
                  <h3 className="text-3xl font-black text-slate-800 mb-1">{stat.value}</h3>
                  <p className="text-sm font-bold text-slate-500 uppercase tracking-wide">{stat.title}</p>
                </div>
                <div className="mt-4 text-xs font-semibold text-slate-400">{stat.trend}</div>
              </div>
            ))}
          </div>

          {/* Dil / Branş Dağılımı */}
          {dashboardData.language_distribution.length > 0 && (
            <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6">
              <div className="flex items-center gap-2 mb-4">
                <Globe className="w-5 h-5 text-blue-600" />
                <h2 className="text-lg font-bold text-slate-800">Dil / Branş Dağılımı</h2>
              </div>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                {dashboardData.language_distribution.map((item) => (
                  <div
                    key={item.language}
                    className="p-4 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-between"
                  >
                    <span className="text-sm font-bold text-slate-700">{item.label}</span>
                    <span className="px-3 py-1 rounded-full bg-blue-100 text-blue-700 text-xs font-black">
                      {item.count}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Recent Applications Table */}
          <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
            <div className="p-6 border-b border-slate-100 flex justify-between items-center bg-white">
              <h2 className="text-xl font-bold text-slate-800">Son Öğrenci Kayıtları</h2>
              <button
                onClick={() => navigate('/admin-ogrenciler')}
                className="text-sm font-bold text-blue-600 hover:text-blue-800 bg-blue-50 px-4 py-2 rounded-lg transition-colors flex items-center gap-2"
              >
                Tümünü Gör
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>

            <div className="overflow-x-auto">
              {isLoading ? (
                <div className="flex flex-col items-center justify-center p-10">
                  <Loader className="w-8 h-8 text-blue-600 animate-spin mb-4" />
                  <p className="text-slate-500 font-medium">Veriler yükleniyor...</p>
                </div>
              ) : (
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-slate-50 text-slate-500 text-xs uppercase tracking-wider font-bold">
                      <th className="px-6 py-4 border-b border-slate-100">Kayıt ID</th>
                      <th className="px-6 py-4 border-b border-slate-100">Ad Soyad</th>
                      <th className="px-6 py-4 border-b border-slate-100">Dil / Seviye</th>
                      <th className="px-6 py-4 border-b border-slate-100">Kayıt Tarihi</th>
                      <th className="px-6 py-4 border-b border-slate-100">Durum</th>
                      <th className="px-6 py-4 border-b border-slate-100 text-right">İşlem</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {dashboardData.recent_applications.length > 0 ? (
                      dashboardData.recent_applications.map((app) => {
                        const badge = getStatusBadgeClasses(app);
                        return (
                          <tr key={app.id} className="hover:bg-slate-50/50 transition-colors group">
                            <td className="px-6 py-4 text-sm font-bold text-slate-500">{app.id}</td>
                            <td className="px-6 py-4 font-bold text-slate-800">{app.ad_soyad}</td>
                            <td className="px-6 py-4 text-sm text-slate-600 font-medium">
                              {app.dil || '-'} {app.seviye ? `(${app.seviye})` : ''}
                            </td>
                            <td className="px-6 py-4 text-sm text-slate-600 font-medium">
                              {app.basvuru_tarihi}
                            </td>
                            <td className="px-6 py-4">
                              <span
                                className={`px-3 py-1 rounded-full text-xs font-bold border flex items-center gap-1.5 w-max ${badge.pill}`}
                              >
                                <span className={`w-1.5 h-1.5 rounded-full ${badge.dot}`}></span>
                                {app.durum}
                              </span>
                            </td>
                            <td className="px-6 py-4 text-right">
                              <button
                                onClick={() => navigate('/admin-ogrenciler')}
                                className="inline-flex items-center gap-2 bg-slate-900 hover:bg-slate-800 text-white px-4 py-2 rounded-lg text-sm font-bold transition-all shadow-sm"
                              >
                                Hızlı İncele
                              </button>
                            </td>
                          </tr>
                        );
                      })
                    ) : (
                      <tr>
                        <td colSpan="6" className="px-6 py-8 text-center text-slate-500 font-medium">
                          Henüz öğrenci kaydı bulunmamaktadır.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
};

export default AdminDashboard;
