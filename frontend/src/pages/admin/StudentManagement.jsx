import { useState, useEffect, useCallback } from 'react';
import { Ban, Clock, Search, ShieldCheck } from 'lucide-react';
import AdminSidebar from './AdminSidebar';
import Toast from '../../components/common/Toast';
import { assignExam } from '../../services/AdminExamApi';
import {
  deleteStudent,
  getAdminDashboardStats,
  getAdminStudents,
  getStudentDetails,
  reviewStudentApplication,
} from '../../services/AdminApi';
import { useExperimentLogger } from '../../hooks/useExperimentLogger';
import { useDebounce } from '../../hooks/useDebounce';
import { extractPaginatedData } from '../../utils/pagination';
import { LANGUAGE_FILTER_OPTIONS } from '../../utils/language';
import StudentTable from './student-management/StudentTable';
import StudentDetailModal from './student-management/StudentDetailModal';

const TAB_TO_STATUS = {
  bekleyen: 'BEKLIYOR',
  aktif: 'ONAYLANDI',
  reddedilen: 'REDDEDILDI',
};

const StudentManagement = () => {
  const { startTask, finishTask } = useExperimentLogger({ taskCode: 'G4' });
  const [activeTab, setActiveTab] = useState('bekleyen');
  const [searchTerm, setSearchTerm] = useState('');
  const debouncedSearchTerm = useDebounce(searchTerm, 300);
  const [languageFilter, setLanguageFilter] = useState('');
  const [page, setPage] = useState(1);
  const [pagination, setPagination] = useState({ count: 0, next: null, previous: null });
  const [counts, setCounts] = useState({
    pending_approvals: 0,
    approved_students: 0,
    rejected_students: 0,
  });

  const [selectedStudent, setSelectedStudent] = useState(null);
  const [detailData, setDetailData] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);

  const [students, setStudents] = useState([]);
  const [loading, setLoading] = useState(true);

  const [assignLoading, setAssignLoading] = useState(false);
  const [assignDone, setAssignDone] = useState(false);
  const [toast, setToast] = useState({ message: '', type: 'success' });

  const showToast = useCallback((message, type = 'success') => {
    setToast({ message, type });
    window.setTimeout(() => setToast({ message: '', type: 'success' }), 4000);
  }, []);

  const fetchCounts = useCallback(async () => {
    try {
      const stats = await getAdminDashboardStats();
      setCounts({
        pending_approvals: stats.pending_approvals || 0,
        approved_students: stats.approved_students || 0,
        rejected_students: stats.rejected_students || 0,
      });
    } catch (error) {
      console.error('Özet sayıları alınamadı:', error);
    }
  }, []);

  const fetchStudents = useCallback(async () => {
    setLoading(true);
    try {
      const params = {
        status: TAB_TO_STATUS[activeTab],
        page,
      };
      if (debouncedSearchTerm.trim()) {
        params.search = debouncedSearchTerm.trim();
      }
      if (languageFilter) {
        params.language = languageFilter;
      }
      const rawData = await getAdminStudents(params);
      const { items, count, next, previous } = extractPaginatedData(rawData);

      const mapped = items.map((item, idx) => ({
        id: item.id ?? idx + 1,
        adSoyad: item.ad_soyad,
        kimlikNo: item.tc,
        basvuruTuru: item.basvuru_turu,
        dil: item.dil || 'Belirtilmedi',
        seviye: item.seviye || '-',
        kimlikDosyasiUrl: item.kimlik_dosyasi_url,
        durum: item.durum || 'Bekliyor',
        durumCode: item.durum_code || 'BEKLIYOR',
      }));
      setStudents(mapped);
      setPagination({ count, next, previous });
    } catch (error) {
      console.error('Öğrenci verileri alınamadı:', error);
      showToast('Öğrenci listesi yüklenemedi.', 'error');
    } finally {
      setLoading(false);
    }
  }, [activeTab, page, debouncedSearchTerm, languageFilter, showToast]);

  useEffect(() => {
    fetchCounts();
  }, [fetchCounts]);

  useEffect(() => {
    fetchStudents();
  }, [fetchStudents]);

  const handleTabChange = (tab) => {
    setActiveTab(tab);
    setPage(1);
  };

  const handleSearchChange = (event) => {
    setSearchTerm(event.target.value);
    setPage(1);
  };

  const handleLanguageChange = (event) => {
    setLanguageFilter(event.target.value);
    setPage(1);
  };

  const handleViewDetail = async (student) => {
    startTask({ taskCode: 'G4' });
    setSelectedStudent(student);
    setDetailLoading(true);
    setDetailData(null);
    setAssignDone(false);

    try {
      const data = await getStudentDetails(student.kimlikNo);
      setDetailData(data);
    } catch (error) {
      console.error('Detay alınamadı:', error);
    } finally {
      setDetailLoading(false);
    }
  };

  const handleApprove = async () => {
    if (!detailData?.aday) return;
    setActionLoading(true);

    try {
      await reviewStudentApplication(detailData.aday.tc_pasaport_no, 'approve');
      await finishTask({
        taskCode: 'G4',
        actionType: 'ADMIN_APPLICATION_APPROVE_UI',
        targetType: 'Student',
        targetId: detailData.aday.id,
        isSuccess: true,
      });
      showToast('Öğrenci kaydı başarıyla onaylandı.', 'success');
      setSelectedStudent(null);
      setDetailData(null);
      await Promise.all([fetchStudents(), fetchCounts()]);
    } catch (error) {
      showToast(error.response?.data?.error || 'Onay sırasında bir hata oluştu.', 'error');
    } finally {
      setActionLoading(false);
    }
  };

  const handleReject = async () => {
    if (!detailData?.aday) return;
    const confirmed = window.confirm(
      `${detailData.aday.ad} ${detailData.aday.soyad} başvurusunu reddetmek istediğinize emin misiniz? Öğrenci ve tüm ilişkili kayıt/belgeleri veritabanından kalıcı olarak silinecektir.`,
    );
    if (!confirmed) return;
    setActionLoading(true);

    try {
      await reviewStudentApplication(detailData.aday.tc_pasaport_no, 'reject');
      showToast('Öğrenci başvurusu reddedildi ve tüm kayıtları kalıcı olarak silindi.', 'success');
      setSelectedStudent(null);
      setDetailData(null);
      await Promise.all([fetchStudents(), fetchCounts()]);
    } catch (error) {
      showToast(error.response?.data?.error || 'Reddetme sırasında bir hata oluştu.', 'error');
    } finally {
      setActionLoading(false);
    }
  };

  const handleDeleteStudent = async (studentId, fullName) => {
    if (!studentId) return;
    const confirmed = window.confirm(
      `${fullName || 'Bu öğrenci'} ve ona bağlı tüm kayıtlar (profil, sınavlar, cevaplar, sonuçlar, görevler, sertifikalar, belgeler) veritabanından KALICI olarak silinecektir. Devam etmek istiyor musunuz?`,
    );
    if (!confirmed) return;

    setActionLoading(true);
    try {
      await deleteStudent(studentId);
      showToast('Öğrenci ve tüm ilişkili kayıtları veritabanından kalıcı olarak silindi.', 'success');
      if (selectedStudent?.id === studentId) {
        setSelectedStudent(null);
        setDetailData(null);
      }
      await Promise.all([fetchStudents(), fetchCounts()]);
    } catch (error) {
      showToast(error.response?.data?.error || 'Öğrenci silinirken bir hata oluştu.', 'error');
    } finally {
      setActionLoading(false);
    }
  };

  const handleAssignExam = async () => {
    if (!detailData?.aday?.tc_pasaport_no) return;
    setAssignLoading(true);

    try {
      await assignExam(detailData.aday.tc_pasaport_no);
      await finishTask({
        taskCode: 'G4',
        actionType: 'EXAM_ASSIGN_UI',
        targetType: 'Student',
        targetId: detailData.aday.id,
        isSuccess: true,
      });
      setAssignDone(true);
      showToast('Seviye Tespit Sınavı başarıyla atandı!', 'success');
    } catch (error) {
      await finishTask({
        taskCode: 'G4',
        actionType: 'EXAM_ASSIGN_UI',
        targetType: 'Student',
        targetId: detailData.aday.id,
        isSuccess: false,
        errorType: 'EXAM_ASSIGN_ERROR',
      });
      showToast(error.response?.data?.error || 'Sınav atanamadı. Bir hata oluştu.', 'error');
    } finally {
      setAssignLoading(false);
    }
  };

  const currentTabTitle =
    activeTab === 'bekleyen'
      ? 'İnceleme Bekleyen Başvurular'
      : activeTab === 'aktif'
        ? 'Onaylı Öğrenciler'
        : 'Reddedilen Başvurular';

  return (
    <div className="w-full flex flex-col md:flex-row min-h-[85vh] rounded-2xl overflow-hidden shadow-2xl border border-slate-200 relative">
      <Toast
        message={toast.message}
        type={toast.type}
        variant="floating"
        tone="solid"
        onClose={() => setToast({ message: '', type: 'success' })}
      />

      <AdminSidebar />

      <main className="flex-grow min-w-0 bg-slate-50 p-6 md:p-10 overflow-auto">
        <div className="max-w-6xl mx-auto space-y-6">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <h1 className="text-3xl font-black text-slate-800 tracking-tight">Öğrenci Yönetimi</h1>
              <p className="text-slate-500 font-medium mt-1">
                Sisteme kayıt olan öğrencilerin onay süreçlerini tek veri kaynağı üzerinden yönetin.
              </p>
            </div>

            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 w-full md:w-auto">
              <select
                aria-label="Dil Filtresi"
                value={languageFilter}
                onChange={handleLanguageChange}
                className="px-4 py-2.5 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent text-sm font-semibold text-slate-700 shadow-sm bg-white"
              >
                {LANGUAGE_FILTER_OPTIONS.map((opt) => (
                  <option key={opt.value || 'all'} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>

              <div className="relative w-full sm:w-64">
                <input
                  type="text"
                  placeholder="Öğrenci veya TC Ara..."
                  value={searchTerm}
                  onChange={handleSearchChange}
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent text-sm shadow-sm bg-white"
                />
                <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
              </div>
            </div>
          </div>

          <div className="flex flex-wrap gap-2 bg-slate-200/50 p-1 rounded-xl w-max">
            <button
              onClick={() => handleTabChange('bekleyen')}
              className={`flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-bold transition-all ${
                activeTab === 'bekleyen'
                  ? 'bg-white text-blue-700 shadow-sm'
                  : 'text-slate-500 hover:text-slate-700 hover:bg-slate-200/50'
              }`}
            >
              <Clock className="w-4 h-4" />
              Onay Bekleyenler
              <span className="bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full text-xs ml-1">
                {counts.pending_approvals}
              </span>
            </button>
            <button
              onClick={() => handleTabChange('aktif')}
              className={`flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-bold transition-all ${
                activeTab === 'aktif'
                  ? 'bg-white text-emerald-700 shadow-sm'
                  : 'text-slate-500 hover:text-slate-700 hover:bg-slate-200/50'
              }`}
            >
              <ShieldCheck className="w-4 h-4" />
              Onaylı Öğrenciler
              <span className="bg-emerald-100 text-emerald-700 px-2 py-0.5 rounded-full text-xs ml-1">
                {counts.approved_students}
              </span>
            </button>
            <button
              onClick={() => handleTabChange('reddedilen')}
              className={`flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-bold transition-all ${
                activeTab === 'reddedilen'
                  ? 'bg-white text-rose-700 shadow-sm'
                  : 'text-slate-500 hover:text-slate-700 hover:bg-slate-200/50'
              }`}
            >
              <Ban className="w-4 h-4" />
              Reddedilenler
              <span className="bg-rose-100 text-rose-700 px-2 py-0.5 rounded-full text-xs ml-1">
                {counts.rejected_students}
              </span>
            </button>
          </div>

          <StudentTable
            title={currentTabTitle}
            students={students}
            loading={loading}
            actionLoading={actionLoading}
            page={page}
            pagination={pagination}
            onPageChange={setPage}
            onViewDetail={handleViewDetail}
            onDeleteStudent={handleDeleteStudent}
          />
        </div>
      </main>

      <StudentDetailModal
        selectedStudent={selectedStudent}
        detailData={detailData}
        detailLoading={detailLoading}
        actionLoading={actionLoading}
        assignLoading={assignLoading}
        assignDone={assignDone}
        onClose={() => {
          setSelectedStudent(null);
          setDetailData(null);
          setAssignDone(false);
        }}
        onApprove={handleApprove}
        onReject={handleReject}
        onDeleteStudent={handleDeleteStudent}
        onAssignExam={handleAssignExam}
        onShowToast={showToast}
      />
    </div>
  );
};

export default StudentManagement;
