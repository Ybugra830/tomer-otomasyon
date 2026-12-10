import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import {
  BookOpen,
  Headphones,
  PenTool,
  FileText,
  Clock,
  HelpCircle
} from 'lucide-react';
import StudentSidebar from '../components/StudentSidebar';
const StudentDashboard = () => {
  const { user, isAuthenticated, isInitializing } = useAuth();
  const navigate = useNavigate();
  const [availableExams, setAvailableExams] = useState([]);
  const [isDashboardLoading, setIsDashboardLoading] = useState(false);
  const [dashboardError, setDashboardError] = useState('');
  const restoredProfile = user?.profile;
  const realLevel = restoredProfile?.kesinSeviye?.toUpperCase() || '';
  const levelProgressMap = {
    A1: 17,
    A2: 33,
    B1: 50,
    B2: 67,
    C1: 83,
    C2: 100,
  };
  const progressPercent = levelProgressMap[realLevel] ?? 0;

  useEffect(() => {
    // AuthProvider profil yüklemesini tamamlamadan dashboard isteği gönderme.
    if (isInitializing || !isAuthenticated || !restoredProfile) return undefined;

    let isActive = true;
    const controller = new AbortController();

    const fetchDashboardData = async () => {
      setIsDashboardLoading(true);
      setDashboardError('');

      try {
        const examsRes = await api.get('exams/student/available-exams/', {
          signal: controller.signal,
        });
        const rawExams = Array.isArray(examsRes.data) ? examsRes.data : [];
        if (isActive) setAvailableExams(rawExams);
      } catch (error) {
        if (error.code === 'ERR_CANCELED') return;
        console.error('Sınav verileri eğitmen havuzundan çekilemedi! Detay:', error);
        if (isActive) {
          setDashboardError(
            error.response?.data?.detail ||
            'Sınav bilgileri yüklenemedi. Lütfen bağlantınızı kontrol edip tekrar deneyin.'
          );
        }
      } finally {
        if (isActive) setIsDashboardLoading(false);
      }
    };
    fetchDashboardData();

    return () => {
      isActive = false;
      controller.abort();
    };
  }, [isAuthenticated, isInitializing, restoredProfile]);

  // DİNAMİK İSİM
  const authUser = user?.user || user;
  const studentName = (() => {
    if (authUser?.first_name && authUser?.last_name) return `${authUser.first_name} ${authUser.last_name}`;
    if (authUser?.ad && authUser?.soyad) return `${authUser.ad} ${authUser.soyad}`;
    if (authUser?.first_name) return authUser.first_name;
    if (authUser?.username) return authUser.username;
    return 'Öğrenci';
  })();

  // Dinamik olarak backend'den islenen statuler kullanildigi icin statik liste silindi

  return (
    <div className="w-full min-h-[85vh] flex flex-col md:flex-row rounded-2xl overflow-hidden shadow-2xl border border-slate-200">
      <StudentSidebar />
      <main className="flex-grow bg-slate-50 p-6 md:p-10 overflow-auto">
        <div className="max-w-5xl mx-auto">
          <div className="bg-white rounded-2xl p-8 mb-10 shadow-sm border border-slate-100 grid grid-cols-1 md:grid-cols-3 gap-8">
            <div className="md:col-span-2 flex flex-col justify-center">
              <h1 className="text-3xl font-bold text-slate-800 mb-2">Hoş geldin, <span className="text-indigo-600">{studentName}</span> 👋</h1>
              <p className="text-slate-500">Aktif sınav modüllerine aşağıdan ulaşabilir ve sınavlarını başlatabilirsin. Başarılar dileriz!</p>
            </div>
            <div className="bg-slate-50 rounded-xl p-5 border border-slate-100 flex flex-col justify-center">
              <div className="flex justify-between items-end mb-2">
                <span className="text-sm font-semibold text-slate-600">Genel İlerleme</span>
                <span className="text-xl font-bold text-indigo-600">%{progressPercent}</span>
              </div>
              <div className="w-full bg-slate-200 rounded-full h-2.5 mb-4">
                <div className="bg-indigo-600 h-2.5 rounded-full transition-all" style={{ width: `${progressPercent}%` }}></div>
              </div>
              <div className="flex justify-between items-center text-sm mt-1">
                <span className="text-slate-500">Mevcut Seviye:</span>
                <span className="font-semibold text-slate-700">{realLevel || 'Belirlenmedi'}</span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {isDashboardLoading ? (
              <div className="md:col-span-2 bg-white text-slate-600 p-6 rounded-xl border border-slate-200 text-center font-medium animate-pulse">
                Sınav bilgileri yükleniyor...
              </div>
            ) : dashboardError ? (
              <div className="md:col-span-2 bg-rose-50 text-rose-700 p-6 rounded-xl border border-rose-200 text-center font-medium">
                {dashboardError}
              </div>
            ) : availableExams.length === 0 ? (
              <div className="md:col-span-2 bg-yellow-50 text-yellow-800 p-6 rounded-xl border border-yellow-200 text-center font-medium">
                Şu an adınıza atanmış aktif sınav bulunmamaktadır, lütfen eğitmeninizden atama yapmasını bekleyiniz.
              </div>
            ) : (
              availableExams.map((assignment) => {
                // Gerçek sınav verisi her zaman assignment.exam içindedir!
                const exam = assignment.exam;
                if (!exam) return null; // Veri hatası varsa patlama, geç.

                // Tema ayarları (Basit tutuldu)
                let icon = <BookOpen className="w-7 h-7" />;
                let colorClass = 'bg-slate-100 text-slate-600';
                let btnClass = 'bg-slate-600 hover:bg-slate-700';
                let desc = 'Sınavı en iyi şekilde tamamlamanız beklenmektedir.';

                if (exam.exam_type === 'PLACEMENT') {
                  icon = <FileText className="w-7 h-7" />; colorClass = 'bg-blue-100 text-blue-600'; btnClass = 'bg-blue-600 hover:bg-blue-700'; desc = 'Seviye belirleme modülü.';
                } else if (exam.exam_type === 'GRAMMAR') {
                  icon = <BookOpen className="w-7 h-7" />; colorClass = 'bg-orange-100 text-orange-600'; btnClass = 'bg-orange-600 hover:bg-orange-700'; desc = 'Gramer bilginizi ölçen modül.';
                } else if (exam.exam_type === 'LISTENING') {
                  icon = <Headphones className="w-7 h-7" />; colorClass = 'bg-indigo-100 text-indigo-600'; btnClass = 'bg-indigo-600 hover:bg-indigo-700'; desc = 'Dinleme becerinizi ölçen modül.';
                } else if (exam.exam_type === 'READING') {
                  icon = <BookOpen className="w-7 h-7" />; colorClass = 'bg-teal-100 text-teal-600'; btnClass = 'bg-teal-600 hover:bg-teal-700'; desc = 'Okuduğunu anlama modülü.';
                } else if (exam.exam_type === 'WRITING') {
                  icon = <PenTool className="w-7 h-7" />; colorClass = 'bg-purple-100 text-purple-600'; btnClass = 'bg-purple-600 hover:bg-purple-700'; desc = 'Yazma becerinizi ölçen modül.';
                }

                const durationText = exam.duration ? `${exam.duration} Dakika` : '-- Dakika';
                const questionsText = exam.total_questions ? `${exam.total_questions} Soru` : '-- Soru';

                return (
                  <div key={assignment.id || exam.id} className="bg-white rounded-2xl p-6 shadow-sm border border-slate-100 flex flex-col h-full hover:shadow-md transition-all relative">
                    <div className="absolute top-6 right-6">
                      <span className="px-3 py-1 bg-emerald-100 text-emerald-700 text-xs font-bold uppercase tracking-wider rounded-full shadow-sm">Hazır</span>
                    </div>
                    <div className="flex items-center gap-4 mb-4 pr-24">
                      <div className={`w-14 h-14 rounded-2xl flex items-center justify-center shrink-0 ${colorClass}`}>
                        {icon}
                      </div>
                      <div>
                        <h3 className="text-xl font-bold text-slate-800">{exam.title || exam.exam_title}</h3>
                      </div>
                    </div>
                    <p className="text-slate-600 text-sm mb-4 flex-grow">{desc}</p>
                    <div className="flex items-center gap-5 text-sm text-slate-500 mb-6 font-medium">
                      <div className="flex items-center gap-1.5"><Clock className="w-4 h-4 text-slate-400" />{durationText}</div>
                      <div className="flex items-center gap-1.5"><HelpCircle className="w-4 h-4 text-slate-400" />{questionsText}</div>
                    </div>
                    <button
                      onClick={() =>
                        navigate(`/sinav-coz/${exam.id}`, {
                          state: { assignmentId: assignment.id },
                        })
                      }
                      className={`w-full py-3 text-white font-semibold rounded-xl text-sm ${btnClass}`}
                    >
                      Sınava Başla
                    </button>
                  </div>
                );
              })
            )}
          </div>

        </div>
      </main>
    </div>
  );
};

export default StudentDashboard;
