import { useCallback, useMemo, useState, useEffect } from 'react';
import InstructorSidebar from './InstructorSidebar';
import EvaluationModal from './EvaluationModal';
import { api } from '../../services/AdminExamApi';
import {
  Users, BarChart2, Paperclip, X, CheckCircle, UploadCloud, CheckSquare,
  AlertCircle, Award, Loader2, FileBadge2
} from 'lucide-react';

const MODULE_EXAM_TYPES = new Set(['GRAMMAR', 'READING', 'LISTENING', 'WRITING']);
const CEFR_LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const VALID_LEVELS = new Set(CEFR_LEVELS);
const EMPTY_TASK_FORM = {
  title: '',
  taskType: 'dinleme',
  message: '',
  file: null,
};

const normalizeLevel = (value) => {
  const normalized = String(value || '').trim().toUpperCase();
  return VALID_LEVELS.has(normalized) ? normalized : '';
};

// eslint-disable-next-line react/prop-types
const ProgressBar = ({ label, value }) => {
  if (value === null || value === undefined) {
    return (
      <div className="mb-4 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4">
        <div className="flex items-center justify-between gap-3">
          <span className="text-sm font-bold text-slate-700">{label}</span>
          <span className="text-xs font-bold text-slate-400">Sınav tamamlanmadı</span>
        </div>
      </div>
    );
  }

  let colorClass = 'bg-blue-500';
  if (value < 50) colorClass = 'bg-red-500';
  else if (value >= 85) colorClass = 'bg-emerald-500';

  return (
    <div className="mb-4">
      <div className="flex justify-between items-center mb-1">
        <span className="text-sm font-bold text-slate-700">{label}</span>
        <span className="text-sm font-bold text-slate-900">%{value}</span>
      </div>
      <div className="w-full bg-slate-200 rounded-full h-2.5 overflow-hidden">
        <div className={`h-2.5 rounded-full ${colorClass} transition-all duration-500`} style={{ width: `${value}%` }}></div>
      </div>
    </div>
  );
};

const InstructorStudents = () => {
  const [selectedStudentForStats, setSelectedStudentForStats] = useState(null);
  const [selectedStudentForTask, setSelectedStudentForTask] = useState(null);
  const [selectedStudentForExamAssign, setSelectedStudentForExamAssign] = useState(null);
  const [selectedStudentForCertificate, setSelectedStudentForCertificate] = useState(null);

  const [availableExams, setAvailableExams] = useState([]);
  const [selectedExamIds, setSelectedExamIds] = useState([]);
  const [students, setStudents] = useState([]);
  const [evaluationData, setEvaluationData] = useState(null);
  const [evaluationLoading, setEvaluationLoading] = useState(false);
  const [evaluationError, setEvaluationError] = useState('');
  const [isEvaluationModalOpen, setIsEvaluationModalOpen] = useState(false);
  const [toast, setToast] = useState({ message: '', type: 'success' });
  const [taskForm, setTaskForm] = useState(EMPTY_TASK_FORM);
  const [taskSubmitting, setTaskSubmitting] = useState(false);
  const [taskError, setTaskError] = useState('');
  const [certificateLevel, setCertificateLevel] = useState('');
  const [certificateFile, setCertificateFile] = useState(null);
  const [certificateSubmitting, setCertificateSubmitting] = useState(false);
  const [certificateError, setCertificateError] = useState('');

  const fetchStudents = useCallback(async () => {
    try {
      const response = await api.get('instructor-dashboard-summary/');
      if (response.status === 200) {
        setStudents(response.data.student_list || []);
      }
    } catch (error) {
      console.error("Öğrenciler çekilirken hata oluştu:", error);
    }
  }, []);

  const fetchExams = useCallback(async () => {
    try {
      const res = await api.get('exams/admin/list/');
      setAvailableExams(Array.isArray(res.data) ? res.data : []);
    } catch (err) {
      console.error("Sınavlar yüklenirken hata:", err);
    }
  }, []);

  useEffect(() => {
    fetchExams();
    fetchStudents();
  }, [fetchExams, fetchStudents]);

  const showToast = (message, type = 'success') => {
    setToast({ message, type });
    window.setTimeout(() => setToast({ message: '', type: 'success' }), 4000);
  };

  const handleOpenAnalysis = async (student) => {
    setSelectedStudentForStats(student);
    setEvaluationData(null);
    setEvaluationError('');
    setEvaluationLoading(true);

    try {
      const response = await api.get(`exams/instructor/student-evaluation/${student.id}/`);
      setEvaluationData(response.data);
    } catch (error) {
      setEvaluationError(
        error.response?.data?.error || 'Öğrenci değerlendirme bilgileri yüklenemedi.'
      );
    } finally {
      setEvaluationLoading(false);
    }
  };

  const handleEvaluationSuccess = async (result) => {
    await fetchStudents();
    setIsEvaluationModalOpen(false);
    setSelectedStudentForStats(null);
    setEvaluationData(null);
    showToast(
      `Karne kaydedildi. Öğrencinin yeni seviyesi: ${result.assigned_new_level}`,
      'success'
    );
  };

  const openTaskModal = (student) => {
    setTaskForm(EMPTY_TASK_FORM);
    setTaskError('');
    setSelectedStudentForTask(student);
  };

  const closeTaskModal = () => {
    if (taskSubmitting) return;
    setSelectedStudentForTask(null);
    setTaskForm(EMPTY_TASK_FORM);
    setTaskError('');
  };

  const handleTaskFieldChange = (event) => {
    const { name, value, files } = event.target;
    setTaskForm((current) => ({
      ...current,
      [name]: files ? files[0] || null : value,
    }));
  };

  const handleAssignTask = async (e) => {
    e.preventDefault();
    if (!taskForm.file || !selectedStudentForTask) {
      setTaskError('Lütfen görev için bir dosya seçin.');
      return;
    }

    const formData = new FormData();
    formData.append('title', taskForm.title.trim());
    formData.append('target', 'individual');
    formData.append('student_id', selectedStudentForTask.id);
    formData.append('materialType', taskForm.taskType);
    formData.append('message', taskForm.message.trim());
    formData.append('file', taskForm.file);

    setTaskSubmitting(true);
    setTaskError('');
    try {
      const response = await api.post('education/instructor/upload/', formData);
      showToast(response.data?.message || 'Görev öğrencinin paneline başarıyla iletildi.');
      setSelectedStudentForTask(null);
      setTaskForm(EMPTY_TASK_FORM);
    } catch (error) {
      setTaskError(error.response?.data?.error || 'Görev gönderilemedi. Lütfen tekrar deneyin.');
    } finally {
      setTaskSubmitting(false);
    }
  };

  const openCertificateModal = (student) => {
    const confirmedLevel = normalizeLevel(student.kesinlesmis_seviye);
    if (!confirmedLevel) return;
    setSelectedStudentForCertificate(student);
    setCertificateLevel(confirmedLevel);
    setCertificateFile(null);
    setCertificateError('');
  };

  const closeCertificateModal = () => {
    if (certificateSubmitting) return;
    setSelectedStudentForCertificate(null);
    setCertificateLevel('');
    setCertificateFile(null);
    setCertificateError('');
  };

  const handleCertificateFileChange = (event) => {
    const file = event.target.files?.[0] || null;
    setCertificateError('');
    if (!file) {
      setCertificateFile(null);
      return;
    }
    if (!file.name.toLowerCase().endsWith('.pdf') || (file.type && file.type !== 'application/pdf')) {
      setCertificateFile(null);
      setCertificateError('Yalnızca PDF dosyası seçebilirsiniz.');
      event.target.value = '';
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setCertificateFile(null);
      setCertificateError('Sertifika dosyası en fazla 10 MB olabilir.');
      event.target.value = '';
      return;
    }
    setCertificateFile(file);
  };

  const handleAssignCertificate = async (event) => {
    event.preventDefault();
    if (!selectedStudentForCertificate || !certificateLevel || !certificateFile) {
      setCertificateError('Seviye ve PDF dosyası zorunludur.');
      return;
    }

    const formData = new FormData();
    formData.append('student_id', selectedStudentForCertificate.id);
    formData.append('level', certificateLevel);
    formData.append('certificate_file', certificateFile);

    setCertificateSubmitting(true);
    setCertificateError('');
    try {
      const response = await api.post('education/instructor/assign-certificate/', formData);
      showToast(response.data?.message || 'Sertifika başarıyla yüklendi.');
      setSelectedStudentForCertificate(null);
      setCertificateLevel('');
      setCertificateFile(null);
    } catch (error) {
      setCertificateError(error.response?.data?.error || 'Sertifika yüklenemedi.');
    } finally {
      setCertificateSubmitting(false);
    }
  };

  const handleAssignExamsSubmit = async (e) => {
    e.preventDefault();
    if (selectedExamIds.length === 0) {
      alert("Lütfen en az bir sınav seçin.");
      return;
    }
    try {
      await api.post('exams/instructor/assign-exams/', {
        student_id: selectedStudentForExamAssign.id,
        exam_ids: selectedExamIds
      });
      alert("Sınavlar başarıyla atandı!");
      setSelectedStudentForExamAssign(null);
      setSelectedExamIds([]);
    } catch (err) {
      console.error(err);
      alert("Atama yapılırken hata oluştu: " + (err.response?.data?.error || "Bilinmeyen Hata"));
    }
  };

  const coreScoresComplete = evaluationData
    ? ['grammar_score', 'reading_score', 'listening_score', 'writing_score']
      .every((field) => evaluationData.scores?.[field] !== null && evaluationData.scores?.[field] !== undefined)
    : false;

  const estimatedAssignmentLevel = normalizeLevel(selectedStudentForExamAssign?.level);
  const confirmedAssignmentLevel = normalizeLevel(
    selectedStudentForExamAssign?.kesinlesmis_seviye
  );
  const hasConfirmedAssignmentLevel = Boolean(confirmedAssignmentLevel);
  const certificateConfirmedLevel = normalizeLevel(
    selectedStudentForCertificate?.kesinlesmis_seviye
  );
  const eligibleCertificateLevels = certificateConfirmedLevel
    ? CEFR_LEVELS.slice(0, CEFR_LEVELS.indexOf(certificateConfirmedLevel) + 1)
    : [];

  const eligibleExams = useMemo(() => {
    if (!selectedStudentForExamAssign) return [];

    return availableExams.filter((exam) => {
      if (!exam.is_published) return false;
      const examLevel = normalizeLevel(exam.level);
      const isPlacement = exam.exam_type === 'PLACEMENT';

      if (hasConfirmedAssignmentLevel) {
        return (
          !isPlacement &&
          MODULE_EXAM_TYPES.has(exam.exam_type) &&
          examLevel === confirmedAssignmentLevel
        );
      }

      if (!isPlacement) return false;
      return !estimatedAssignmentLevel || examLevel === estimatedAssignmentLevel;
    });
  }, [
    availableExams,
    confirmedAssignmentLevel,
    estimatedAssignmentLevel,
    hasConfirmedAssignmentLevel,
    selectedStudentForExamAssign,
  ]);

  return (
    <div className="flex min-h-[85vh] bg-slate-50 w-full relative z-10">
      {toast.message && (
        <div className={`fixed right-6 top-6 z-[90] flex max-w-md items-center gap-3 rounded-2xl border px-5 py-4 text-sm font-bold shadow-2xl ${toast.type === 'success' ? 'border-emerald-200 bg-emerald-50 text-emerald-700' : 'border-rose-200 bg-rose-50 text-rose-700'}`}>
          {toast.type === 'success' ? <CheckCircle className="h-5 w-5" /> : <AlertCircle className="h-5 w-5" />}
          {toast.message}
        </div>
      )}
      <InstructorSidebar />
      <main className="flex-1 p-8 lg:p-12 overflow-y-auto">
        <div className="max-w-6xl mx-auto space-y-8">

          <div className="mb-8">
            <h1 className="text-3xl font-black text-slate-900 tracking-tight flex items-center gap-3">
              <Users className="w-8 h-8 text-indigo-600" />
              Öğrencilerim ve Gelişim Takibi
            </h1>
            <p className="text-slate-500 mt-2 text-sm">Sınıfınızdaki öğrencilerin başarı durumlarını analiz edin ve hedefe yönelik görevler atayın.</p>
          </div>

          {/* Öğrenci Listesi (Grid) */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {students.length === 0 ? (
              <div className="lg:col-span-2 bg-yellow-50 text-yellow-800 p-8 rounded-2xl border border-yellow-200 text-center font-semibold">
                Bu branşa kayıtlı henüz bir öğrenci bulunmamaktadır.
              </div>
            ) : (
              students.map(student => (
                <div key={student.id} className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6 flex flex-col justify-between hover:shadow-md transition-shadow">
                  <div className="flex items-start justify-between mb-6">
                    <div className="flex items-center gap-4">
                      <div className="w-12 h-12 rounded-full bg-indigo-100 flex items-center justify-center text-indigo-700 font-bold text-xl uppercase">
                        {(student.ad?.charAt(0) || '') + (student.soyad?.charAt(0) || '')}
                      </div>
                      <div>
                        <h3 className="text-lg font-bold text-slate-800">{student.ad} {student.soyad}</h3>
                        <div className="mt-1 flex flex-wrap gap-2 text-xs font-bold">
                          <span className="rounded-md bg-slate-100 px-2.5 py-1 text-slate-600">
                            Tahmini: {normalizeLevel(student.level) || 'Belirlenmedi'}
                          </span>
                          <span className={`rounded-md px-2.5 py-1 ${student.kesinlesmis_seviye ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'}`}>
                            Kesinleşmiş: {normalizeLevel(student.kesinlesmis_seviye) || 'Belirlenmedi'}
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-3 mt-auto">
                    <button
                      onClick={() => handleOpenAnalysis(student)}
                      className="flex-1 flex justify-center items-center gap-2 px-4 py-2.5 bg-blue-50 text-blue-700 hover:bg-blue-600 hover:text-white font-bold rounded-xl transition-colors text-sm"
                    >
                      <BarChart2 className="w-4 h-4" />
                      Analiz
                    </button>
                    <button
                      onClick={() => {
                        setSelectedStudentForExamAssign(student);
                        setSelectedExamIds([]);
                      }}
                      className="flex-1 flex justify-center items-center gap-2 px-4 py-2.5 bg-indigo-50 text-indigo-700 hover:bg-indigo-600 hover:text-white font-bold rounded-xl transition-colors text-sm"
                    >
                      <CheckSquare className="w-4 h-4" />
                      Sınav Ata
                    </button>
                    <button
                      onClick={() => openTaskModal(student)}
                      className="flex-1 flex justify-center items-center gap-2 px-4 py-2.5 bg-emerald-50 text-emerald-700 hover:bg-emerald-600 hover:text-white font-bold rounded-xl transition-colors text-sm"
                    >
                      <Paperclip className="w-4 h-4" />
                      Görev
                    </button>
                    <button
                      type="button"
                      onClick={() => openCertificateModal(student)}
                      disabled={!normalizeLevel(student.kesinlesmis_seviye)}
                      title={normalizeLevel(student.kesinlesmis_seviye) ? 'Sertifika yükle' : 'Önce öğrencinin seviyesi kesinleşmelidir'}
                      className="flex justify-center items-center gap-2 px-4 py-2.5 bg-amber-50 text-amber-700 hover:bg-amber-600 hover:text-white font-bold rounded-xl transition-colors text-sm disabled:cursor-not-allowed disabled:opacity-45 disabled:hover:bg-amber-50 disabled:hover:text-amber-700"
                    >
                      <FileBadge2 className="w-4 h-4" />
                      Sertifika Ata
                    </button>
                  </div>
                </div>
              )))}
          </div>

        </div>
      </main>

      {/* MODAL 1: Gelişim Analizi */}
      {selectedStudentForStats && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="flex max-h-[92vh] w-full max-w-xl flex-col overflow-hidden rounded-3xl bg-white shadow-2xl animate-in zoom-in-95 duration-200">
            <div className="flex items-center justify-between border-b border-slate-100 bg-gradient-to-r from-blue-50 to-indigo-50 p-6">
              <div>
                <h3 className="flex items-center gap-2 text-xl font-black text-slate-900">
                  <BarChart2 className="h-5 w-5 text-blue-600" />
                  Modül Notları ve Kur Analizi
                </h3>
                <p className="mt-1 text-sm font-medium text-slate-500">{selectedStudentForStats.ad} {selectedStudentForStats.soyad}</p>
              </div>
              <button onClick={() => setSelectedStudentForStats(null)} className="rounded-xl p-2 text-slate-400 transition hover:bg-white hover:text-slate-700" aria-label="Analiz penceresini kapat">
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="overflow-y-auto p-7">
              {evaluationLoading && (
                <div className="flex min-h-72 flex-col items-center justify-center text-indigo-600">
                  <Loader2 className="h-10 w-10 animate-spin" />
                  <p className="mt-4 text-sm font-bold">Modül sonuçları hazırlanıyor...</p>
                </div>
              )}

              {!evaluationLoading && evaluationError && (
                <div className="rounded-2xl border border-rose-200 bg-rose-50 p-5 text-rose-700">
                  <div className="flex items-center gap-2 font-black"><AlertCircle className="h-5 w-5" />Veriler yüklenemedi</div>
                  <p className="mt-2 text-sm font-medium">{evaluationError}</p>
                  <button type="button" onClick={() => handleOpenAnalysis(selectedStudentForStats)} className="mt-4 rounded-xl bg-rose-600 px-4 py-2 text-sm font-bold text-white">Tekrar Dene</button>
                </div>
              )}

              {!evaluationLoading && evaluationData && (
                <>
                  <div className="mb-6 grid grid-cols-2 gap-4">
                    <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                      <p className="text-xs font-bold uppercase tracking-wide text-slate-400">Mevcut Kur</p>
                      <p className="mt-1 text-2xl font-black text-slate-900">{evaluationData.evaluated_level || '—'}</p>
                    </div>
                    <div className="rounded-2xl bg-indigo-600 p-4 text-white shadow-lg shadow-indigo-100">
                      <p className="text-xs font-bold uppercase tracking-wide text-indigo-200">Modül Ortalaması</p>
                      <p className="mt-1 text-2xl font-black">{evaluationData.average_score === null ? '—' : `%${evaluationData.average_score}`}</p>
                    </div>
                  </div>

                  <ProgressBar label="Gramer (Dilbilgisi)" value={evaluationData.scores?.grammar_score} />
                  <ProgressBar label="Okuma (Reading)" value={evaluationData.scores?.reading_score} />
                  <ProgressBar label="Dinleme (Listening)" value={evaluationData.scores?.listening_score} />
                  <ProgressBar label="Yazma (Writing)" value={evaluationData.scores?.writing_score} />

                  <div className="mt-5 rounded-2xl border border-dashed border-violet-300 bg-violet-50 p-4">
                    <div className="flex items-center gap-3">
                      <Award className="h-5 w-5 text-violet-600" />
                      <div>
                        <p className="text-sm font-black text-violet-800">Konuşma Sınavı</p>
                        <p className="text-xs font-medium text-violet-600">
                          {evaluationData.scores?.speaking_score === null ? 'Sınav yapılmadı; değerlendirme sırasında elle not girebilirsiniz.' : `%${evaluationData.scores.speaking_score}`}
                        </p>
                      </div>
                    </div>
                  </div>

                  {!coreScoresComplete && (
                    <p className="mt-4 rounded-xl bg-amber-50 p-3 text-xs font-bold text-amber-700">Karne oluşturmak için dört temel modül sınavının tamamlanması gerekir.</p>
                  )}
                </>
              )}
            </div>

            <div className="flex justify-end gap-3 border-t border-slate-100 bg-slate-50 p-5">
              <button onClick={() => setSelectedStudentForStats(null)} className="rounded-xl border border-slate-300 bg-white px-5 py-2.5 text-sm font-bold text-slate-700 transition hover:bg-slate-100">
                Kapat
              </button>
              <button onClick={() => setIsEvaluationModalOpen(true)} disabled={!coreScoresComplete || evaluationLoading} className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-black text-white shadow-md transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-40">
                <Award className="h-4 w-4" />
                Kur Değerlendirmesini Tamamla
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 2: Akıllı Görev Atama */}
      {selectedStudentForTask && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden animate-in zoom-in-95 duration-200 flex flex-col max-h-[90vh]">
            <div className="p-6 border-b border-slate-100 flex justify-between items-center bg-emerald-50">
              <div>
                <h3 className="text-xl font-bold text-emerald-800 flex items-center gap-2">
                  <Paperclip className="w-5 h-5" />
                  Özel Görev Ata
                </h3>
                <p className="text-sm text-emerald-600/80 font-medium mt-1">Hedef Öğrenci: {selectedStudentForTask.ad} {selectedStudentForTask.soyad}</p>
              </div>
              <button type="button" onClick={closeTaskModal} disabled={taskSubmitting} className="p-2 text-emerald-600/60 hover:text-emerald-800 hover:bg-emerald-100 rounded-lg transition-colors disabled:opacity-50">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleAssignTask} className="p-6 overflow-y-auto space-y-5">
              <div>
                <label className="block text-sm font-bold text-slate-700 mb-2">Görev Başlığı</label>
                <input
                  type="text"
                  name="title"
                  value={taskForm.title}
                  onChange={handleTaskFieldChange}
                  required
                  placeholder="Örn: Dinleme Pratiği Ek Çalışması"
                  className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-emerald-500 outline-none transition-all text-slate-800"
                />
              </div>

              <div>
                <label className="block text-sm font-bold text-slate-700 mb-2">Materyal Türü</label>
                <select name="taskType" value={taskForm.taskType} onChange={handleTaskFieldChange} className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-emerald-500 outline-none transition-all text-slate-800 bg-white">
                  <option value="dinleme">Dinleme Egzersizi</option>
                  <option value="okuma">Okuma Parçası</option>
                  <option value="gramer">Gramer Testi</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-bold text-slate-700 mb-2">Eğitmen Notu</label>
                <textarea
                  name="message"
                  value={taskForm.message}
                  onChange={handleTaskFieldChange}
                  rows="3"
                  required
                  placeholder='Örn: "Dinleme becerin için bu kaydı incele ve soruları yanıtla..."'
                  className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-emerald-500 outline-none transition-all text-slate-800 resize-none"
                ></textarea>
              </div>

              <div>
                <label className="block text-sm font-bold text-slate-700 mb-2">Dosya Yükle</label>
                <label className="w-full border-2 border-dashed border-slate-300 rounded-xl p-6 flex flex-col items-center justify-center text-center hover:bg-emerald-50 hover:border-emerald-400 transition-all cursor-pointer group">
                  <UploadCloud className="w-8 h-8 text-slate-400 group-hover:text-emerald-500 mb-2 transition-colors" />
                  <span className="text-sm font-bold text-slate-600 group-hover:text-emerald-700">
                    {taskForm.file ? taskForm.file.name : 'Dosya seçin'}
                  </span>
                  <span className="mt-1 text-xs text-slate-400">PDF, ses, video, Word veya görsel · En fazla 50 MB</span>
                  <input
                    type="file"
                    name="file"
                    required
                    accept=".pdf,.mp3,.wav,.ogg,.m4a,.mp4,.webm,.doc,.docx,.jpg,.jpeg,.png,.gif,.webp"
                    onChange={handleTaskFieldChange}
                    className="sr-only"
                  />
                </label>
              </div>

              {taskError && (
                <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-700">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  {taskError}
                </div>
              )}

              <div className="pt-4 border-t border-slate-100 flex justify-end gap-3">
                <button type="button" onClick={closeTaskModal} disabled={taskSubmitting} className="px-6 py-3 bg-white border border-slate-300 text-slate-700 font-bold rounded-xl hover:bg-slate-50 transition-colors disabled:opacity-50">
                  İptal
                </button>
                <button type="submit" disabled={taskSubmitting} className="px-8 py-3 bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded-xl shadow-[0_4px_14px_0_rgba(5,150,105,0.39)] hover:shadow-[0_6px_20px_rgba(5,150,105,0.23)] hover:-translate-y-0.5 transition-all flex items-center gap-2 disabled:cursor-not-allowed disabled:opacity-60">
                  {taskSubmitting ? <Loader2 className="w-5 h-5 animate-spin" /> : <CheckCircle className="w-5 h-5" />}
                  {taskSubmitting ? 'Gönderiliyor...' : 'Gönder'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 3: Sertifika Ata */}
      {selectedStudentForCertificate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden rounded-2xl bg-white shadow-2xl animate-in zoom-in-95 duration-200">
            <div className="flex items-center justify-between border-b border-amber-100 bg-amber-50 p-6">
              <div>
                <h3 className="flex items-center gap-2 text-xl font-bold text-amber-800">
                  <FileBadge2 className="h-5 w-5" /> Sertifika Ata
                </h3>
                <p className="mt-1 text-sm font-medium text-amber-700/80">
                  {selectedStudentForCertificate.ad} {selectedStudentForCertificate.soyad} · Kesin seviye: {certificateConfirmedLevel}
                </p>
              </div>
              <button type="button" onClick={closeCertificateModal} disabled={certificateSubmitting} className="rounded-lg p-2 text-amber-600/60 transition hover:bg-amber-100 hover:text-amber-800 disabled:opacity-50" aria-label="Sertifika penceresini kapat">
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleAssignCertificate} className="space-y-5 overflow-y-auto p-6">
              <div>
                <label className="mb-2 block text-sm font-bold text-slate-700">Sertifika Seviyesi</label>
                <select value={certificateLevel} onChange={(event) => setCertificateLevel(event.target.value)} required className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-slate-800 outline-none focus:ring-2 focus:ring-amber-500">
                  {eligibleCertificateLevels.map((level) => <option key={level} value={level}>{level}</option>)}
                </select>
              </div>

              <div>
                <label className="mb-2 block text-sm font-bold text-slate-700">Sertifika PDF Dosyası</label>
                <label className="group flex w-full cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 p-6 text-center transition hover:border-amber-400 hover:bg-amber-50">
                  <UploadCloud className="mb-2 h-8 w-8 text-slate-400 transition group-hover:text-amber-500" />
                  <span className="text-sm font-bold text-slate-600 group-hover:text-amber-700">{certificateFile ? certificateFile.name : 'PDF dosyası seçin'}</span>
                  <span className="mt-1 text-xs text-slate-400">Yalnızca PDF · En fazla 10 MB</span>
                  <input type="file" accept="application/pdf,.pdf" required onChange={handleCertificateFileChange} className="sr-only" />
                </label>
              </div>

              {certificateError && (
                <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-700">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" /> {certificateError}
                </div>
              )}

              <div className="flex justify-end gap-3 border-t border-slate-100 pt-4">
                <button type="button" onClick={closeCertificateModal} disabled={certificateSubmitting} className="rounded-xl border border-slate-300 bg-white px-6 py-3 font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-50">İptal</button>
                <button type="submit" disabled={certificateSubmitting} className="flex items-center gap-2 rounded-xl bg-amber-600 px-7 py-3 font-bold text-white shadow-md transition hover:bg-amber-700 disabled:cursor-not-allowed disabled:opacity-60">
                  {certificateSubmitting ? <Loader2 className="h-5 w-5 animate-spin" /> : <FileBadge2 className="h-5 w-5" />}
                  {certificateSubmitting ? 'Yükleniyor...' : 'Sertifikayı Yükle'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 4: Sınav Ata */}
      {selectedStudentForExamAssign && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden animate-in zoom-in-95 duration-200 flex flex-col max-h-[90vh]">
            <div className="p-6 border-b border-slate-100 flex justify-between items-center bg-indigo-50">
              <div>
                <h3 className="text-xl font-bold text-indigo-800 flex items-center gap-2">
                  <CheckSquare className="w-5 h-5" />
                  Sınav Ataması Yap
                </h3>
                <p className="text-sm text-indigo-600/80 font-medium mt-1">Öğrenci: {selectedStudentForExamAssign.ad} {selectedStudentForExamAssign.soyad}</p>
                <p className="text-xs text-indigo-600/70 font-semibold mt-1">
                  Tahmini: {estimatedAssignmentLevel || 'Belirlenmedi'} · Kesinleşmiş: {confirmedAssignmentLevel || 'Belirlenmedi'}
                </p>
              </div>
              <button onClick={() => setSelectedStudentForExamAssign(null)} className="p-2 text-indigo-600/60 hover:text-indigo-800 hover:bg-indigo-100 rounded-lg transition-colors">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleAssignExamsSubmit} className="p-6 overflow-y-auto space-y-4">
              <div className={`rounded-xl border p-4 text-sm font-semibold ${hasConfirmedAssignmentLevel ? 'border-emerald-200 bg-emerald-50 text-emerald-700' : 'border-amber-200 bg-amber-50 text-amber-800'}`}>
                {hasConfirmedAssignmentLevel
                  ? `Seviye kesinleşti. Yalnızca ${confirmedAssignmentLevel} seviyesindeki okuma, yazma, dinleme ve gramer sınavları atanabilir.`
                  : `Seviye henüz kesinleşmedi. ${estimatedAssignmentLevel ? `Yalnızca ${estimatedAssignmentLevel} seviyesindeki ` : 'Yalnızca '}seviye tespit sınavları atanabilir.`}
              </div>

              <p className="text-sm font-bold text-slate-700 mb-2">Lütfen atanacak sınav veya modülleri seçin:</p>

              <div className="flex flex-col gap-3">
                {eligibleExams.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-500 italic">
                    {hasConfirmedAssignmentLevel
                      ? `${confirmedAssignmentLevel} seviyesinde atanabilir modül sınavı bulunmuyor.`
                      : `${estimatedAssignmentLevel || 'Uygun'} seviyede seviye tespit sınavı bulunmuyor.`}
                  </div>
                ) : (
                  eligibleExams.map(exam => (
                    <label key={exam.id} className={`flex items-center gap-3 p-4 border rounded-xl transition-all cursor-pointer ${selectedExamIds.includes(exam.id) ? 'bg-indigo-50 border-indigo-200' : 'bg-white border-slate-200 hover:bg-slate-50'}`}>
                      <input
                        type="checkbox"
                        className="w-5 h-5 text-indigo-600 rounded focus:ring-indigo-500 border-slate-300"
                        checked={selectedExamIds.includes(exam.id)}
                        onChange={(e) => {
                          if (e.target.checked) setSelectedExamIds(prev => [...prev, exam.id]);
                          else setSelectedExamIds(prev => prev.filter(id => id !== exam.id));
                        }}
                      />
                      <div className="flex flex-col">
                        <span className="text-sm font-bold text-slate-800">{exam.title}</span>
                        <span className="text-xs text-slate-500">{exam.exam_type_display} - {exam.level || 'Ortak'} Seviye</span>
                      </div>
                    </label>
                  ))
                )}
              </div>

              <div className="pt-4 border-t border-slate-100 flex justify-end gap-3 mt-6">
                <button type="button" onClick={() => setSelectedStudentForExamAssign(null)} className="px-6 py-3 bg-white border border-slate-300 text-slate-700 font-bold rounded-xl hover:bg-slate-50 transition-colors">
                  İptal
                </button>
                <button type="submit" className="px-8 py-3 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-xl shadow-md hover:shadow-lg hover:-translate-y-0.5 transition-all flex items-center gap-2">
                  <CheckCircle className="w-5 h-5" />
                  Atamayı Tamamla
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <EvaluationModal
        isOpen={isEvaluationModalOpen}
        onClose={() => setIsEvaluationModalOpen(false)}
        student={selectedStudentForStats}
        evaluation={evaluationData}
        onSuccess={handleEvaluationSuccess}
      />

    </div>
  );
};

export default InstructorStudents;
