import { useCallback, useMemo, useState, useEffect } from 'react';
import { Users } from 'lucide-react';
import InstructorSidebar from './InstructorSidebar';
import EvaluationModal from './EvaluationModal';
import Toast from '../../components/common/Toast';
import { api } from '../../services/api';
import { useExperimentLogger } from '../../hooks/useExperimentLogger';
import { CEFR_LEVELS, normalizeLevel } from '../../utils/cefr';
import StudentCardGrid from './students/StudentCardGrid';
import StudentAnalysisModal from './students/StudentAnalysisModal';
import AssignTaskModal from './students/AssignTaskModal';
import AssignCertificateModal from './students/AssignCertificateModal';
import AssignExamModal from './students/AssignExamModal';

const MODULE_EXAM_TYPES = new Set(['GRAMMAR', 'READING', 'LISTENING', 'WRITING']);
const EMPTY_TASK_FORM = {
  title: '',
  taskType: 'dinleme',
  message: '',
  file: null,
};

const InstructorStudents = () => {
  const { startTask: startG4Task, finishTask: finishG4Task } = useExperimentLogger({ taskCode: 'G4' });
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
      console.error('Öğrenciler çekilirken hata oluştu:', error);
    }
  }, []);

  const fetchExams = useCallback(async () => {
    try {
      const res = await api.get('exams/admin/list/');
      setAvailableExams(Array.isArray(res.data) ? res.data : []);
    } catch (err) {
      console.error('Sınavlar yüklenirken hata:', err);
    }
  }, []);

  useEffect(() => {
    fetchExams();
    fetchStudents();
  }, [fetchExams, fetchStudents]);

  const showToast = useCallback((message, type = 'success') => {
    setToast({ message, type });
    window.setTimeout(() => setToast({ message: '', type: 'success' }), 4000);
  }, []);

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
        error.response?.data?.error || 'Öğrenci değerlendirme bilgileri yüklenemedi.',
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
    showToast(`Karne kaydedildi. Öğrencinin yeni seviyesi: ${result.assigned_new_level}`, 'success');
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
    if (!selectedStudentForTask) return;
    if (!taskForm.title.trim()) {
      setTaskError('Lütfen bir görev başlığı girin.');
      return;
    }
    if (!taskForm.file) {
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

  const handleOpenExamAssign = (student) => {
    startG4Task({ taskCode: 'G4' });
    setSelectedStudentForExamAssign(student);
    setSelectedExamIds([]);
  };

  const handleToggleExam = (examId, checked) => {
    if (checked) setSelectedExamIds((prev) => [...prev, examId]);
    else setSelectedExamIds((prev) => prev.filter((id) => id !== examId));
  };

  const handleAssignExamsSubmit = async (e) => {
    e.preventDefault();
    if (selectedExamIds.length === 0) {
      showToast('Lütfen en az bir sınav seçin.', 'error');
      return;
    }
    try {
      await api.post('exams/instructor/assign-exams/', {
        student_id: selectedStudentForExamAssign.id,
        exam_ids: selectedExamIds,
      });
      await finishG4Task({
        taskCode: 'G4',
        actionType: 'EXAM_ASSIGN_UI',
        targetType: 'Student',
        targetId: selectedStudentForExamAssign.id,
        isSuccess: true,
        metadata: { exam_ids: selectedExamIds },
      });
      showToast('Sınavlar başarıyla atandı!', 'success');
      setSelectedStudentForExamAssign(null);
      setSelectedExamIds([]);
    } catch (err) {
      console.error(err);
      await finishG4Task({
        taskCode: 'G4',
        actionType: 'EXAM_ASSIGN_UI',
        targetType: 'Student',
        targetId: selectedStudentForExamAssign.id,
        isSuccess: false,
        errorType: 'EXAM_ASSIGN_ERROR',
      });
      showToast(err.response?.data?.error || 'Atama yapılırken hata oluştu.', 'error');
    }
  };

  const coreScoresComplete = evaluationData
    ? ['grammar_score', 'reading_score', 'listening_score', 'writing_score'].every(
        (field) => evaluationData.scores?.[field] !== null && evaluationData.scores?.[field] !== undefined,
      )
    : false;

  const estimatedAssignmentLevel = normalizeLevel(
    selectedStudentForExamAssign?.tahmini_seviye ||
      selectedStudentForExamAssign?.estimated_level ||
      selectedStudentForExamAssign?.level,
  );
  const confirmedAssignmentLevel = normalizeLevel(selectedStudentForExamAssign?.kesinlesmis_seviye);
  const hasConfirmedAssignmentLevel = Boolean(confirmedAssignmentLevel);

  const certificateConfirmedLevel = normalizeLevel(selectedStudentForCertificate?.kesinlesmis_seviye);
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
      <Toast
        message={toast.message}
        type={toast.type}
        variant="floating"
        tone="soft"
        onClose={() => setToast({ message: '', type: 'success' })}
      />
      <InstructorSidebar />
      <main className="flex-1 p-8 lg:p-12 overflow-y-auto">
        <div className="max-w-6xl mx-auto space-y-8">
          <div className="mb-8">
            <h1 className="text-3xl font-black text-slate-900 tracking-tight flex items-center gap-3">
              <Users className="w-8 h-8 text-indigo-600" />
              Öğrencilerim ve Gelişim Takibi
            </h1>
            <p className="text-slate-500 mt-2 text-sm">
              Sınıfınızdaki öğrencilerin başarı durumlarını analiz edin ve hedefe yönelik görevler atayın.
            </p>
          </div>

          <StudentCardGrid
            students={students}
            onOpenAnalysis={handleOpenAnalysis}
            onOpenExamAssign={handleOpenExamAssign}
            onOpenTaskModal={openTaskModal}
            onOpenCertificateModal={openCertificateModal}
          />
        </div>
      </main>

      <StudentAnalysisModal
        student={selectedStudentForStats}
        evaluationData={evaluationData}
        evaluationLoading={evaluationLoading}
        evaluationError={evaluationError}
        coreScoresComplete={coreScoresComplete}
        onClose={() => setSelectedStudentForStats(null)}
        onRetry={handleOpenAnalysis}
        onOpenEvaluationModal={() => setIsEvaluationModalOpen(true)}
      />

      <AssignTaskModal
        student={selectedStudentForTask}
        taskForm={taskForm}
        taskSubmitting={taskSubmitting}
        taskError={taskError}
        onFieldChange={handleTaskFieldChange}
        onSubmit={handleAssignTask}
        onClose={closeTaskModal}
      />

      <AssignCertificateModal
        student={selectedStudentForCertificate}
        confirmedLevel={certificateConfirmedLevel}
        eligibleLevels={eligibleCertificateLevels}
        certificateLevel={certificateLevel}
        certificateFile={certificateFile}
        certificateSubmitting={certificateSubmitting}
        certificateError={certificateError}
        onLevelChange={setCertificateLevel}
        onFileChange={handleCertificateFileChange}
        onSubmit={handleAssignCertificate}
        onClose={closeCertificateModal}
      />

      <AssignExamModal
        student={selectedStudentForExamAssign}
        estimatedLevel={estimatedAssignmentLevel}
        confirmedLevel={confirmedAssignmentLevel}
        hasConfirmedLevel={hasConfirmedAssignmentLevel}
        eligibleExams={eligibleExams}
        selectedExamIds={selectedExamIds}
        onToggleExam={handleToggleExam}
        onSubmit={handleAssignExamsSubmit}
        onClose={() => setSelectedStudentForExamAssign(null)}
      />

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
