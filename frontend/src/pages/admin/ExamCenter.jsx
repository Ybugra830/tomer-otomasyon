import { useState, useEffect, useCallback } from 'react';
import { ClipboardList, Database, PlusCircle } from 'lucide-react';
import AdminSidebar from './AdminSidebar';
import InstructorSidebar from '../instructor/InstructorSidebar';
import Toast from '../../components/common/Toast';
import { useAuth } from '../../context/AuthContext';
import { useDebounce } from '../../hooks/useDebounce';
import { isAdminUser } from '../../utils/authRole';
import { cleanLevel } from '../../utils/cefr';
import { formatBranchLabel, normalizeLanguage } from '../../utils/language';
import {
  getAdminExams,
  createAdminExam,
  updateAdminExam,
  deleteAdminExam,
  getAdminQuestions,
  createAdminQuestion,
  updateAdminQuestion,
  deleteAdminQuestion,
  getExamDetail,
  toggleExamStatus,
} from '../../services/AdminExamApi';
import ActiveExamsTab from './exam-center/ActiveExamsTab';
import QuestionPoolTab from './exam-center/QuestionPoolTab';
import CreateExamTab from './exam-center/CreateExamTab';
import ExamDetailModal from './exam-center/ExamDetailModal';
import ExamEditModal from './exam-center/ExamEditModal';
import QuestionFormModal from './exam-center/QuestionFormModal';
import SelectPoolQuestionsModal from './exam-center/SelectPoolQuestionsModal';
import { normalizeQuestionType } from './exam-center/examCenterHelpers';

const createEmptyQuestion = (defaultLanguage = '') => ({
  level: 'A1',
  text: '',
  question_type: 'GRAMMAR',
  language: defaultLanguage,
  is_reading: false,
  reading_text: '',
  option_a: '',
  option_b: '',
  option_c: '',
  option_d: '',
  correct_answer: 'A',
});

const ExamCenter = () => {
  const { user: authPayload } = useAuth();
  const authUser = authPayload?.user || authPayload;
  const isInstructor = authUser?.user_type === 'INSTRUCTOR';
  const instructorDepartment =
    authPayload?.user?.department ||
    authPayload?.user?.instructor_profile?.department ||
    authUser?.instructor_profile?.department ||
    authUser?.department ||
    '';
  const dbLangValue = normalizeLanguage(instructorDepartment);
  const instructorLanguageLabel =
    authPayload?.user?.department_display ||
    authUser?.instructor_profile?.department_display ||
    authUser?.department_display ||
    formatBranchLabel(instructorDepartment);

  const mapLang = (value) => normalizeLanguage(value) || value;

  const [activeTab, setActiveTab] = useState('exams');

  // Aktif Sınavlar
  const [exams, setExams] = useState([]);
  const [examLanguageFilter, setExamLanguageFilter] = useState('');
  const [examSearch, setExamSearch] = useState('');
  const debouncedExamSearch = useDebounce(examSearch, 300);
  const [isLoadingExams, setIsLoadingExams] = useState(false);
  const [deletingExamId, setDeletingExamId] = useState(null);

  // Sınav Detay & Düzenleme Modalları
  const [isDetailModalOpen, setIsDetailModalOpen] = useState(false);
  const [examDetail, setExamDetail] = useState(null);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);
  const [editingExam, setEditingExam] = useState(null);
  const [editExamForm, setEditExamForm] = useState({ title: '', duration: 60, passing_score: 70 });
  const [savingExamEdit, setSavingExamEdit] = useState(false);

  // Soru Havuzu
  const [questions, setQuestions] = useState([]);
  const [filterLevel, setFilterLevel] = useState('');
  const [filterType, setFilterType] = useState('');
  const [filterLanguage, setFilterLanguage] = useState('');
  const [questionSearch, setQuestionSearch] = useState('');
  const debouncedQuestionSearch = useDebounce(questionSearch, 300);
  const [isLoadingQuestions, setIsLoadingQuestions] = useState(false);
  const [deletingQuestionId, setDeletingQuestionId] = useState(null);

  // Soru Ekle / Düzenle Modalı
  const [isQuestionModalOpen, setIsQuestionModalOpen] = useState(false);
  const [editingQuestionId, setEditingQuestionId] = useState(null);
  const [questionForm, setQuestionForm] = useState(() => createEmptyQuestion());
  const [audioFile, setAudioFile] = useState(null);
  const [savingQuestion, setSavingQuestion] = useState(false);

  // Yeni Sınav Oluştur
  const [newExam, setNewExam] = useState({
    title: '',
    exam_type: 'GRAMMAR',
    level: '',
    language: '',
    passing_score: '',
    duration: '',
  });
  const [selectedQuestionIds, setSelectedQuestionIds] = useState([]);
  const [isSelectQuestionsModalOpen, setIsSelectQuestionsModalOpen] = useState(false);
  const [poolQuestions, setPoolQuestions] = useState([]);
  const [isLoadingPool, setIsLoadingPool] = useState(false);

  // Toast
  const [toast, setToast] = useState({ message: '', type: 'success' });

  const showToast = useCallback((message, type = 'success') => {
    setToast({ message, type });
    window.setTimeout(() => setToast({ message: '', type: 'success' }), 3500);
  }, []);

  useEffect(() => {
    if (isInstructor && dbLangValue) {
      setQuestionForm((prev) => ({ ...prev, language: dbLangValue }));
      setNewExam((prev) => ({ ...prev, language: dbLangValue }));
    }
  }, [isInstructor, dbLangValue]);

  const fetchExams = useCallback(async () => {
    setIsLoadingExams(true);
    try {
      const params = {};
      if (!isInstructor && examLanguageFilter) params.language = examLanguageFilter;
      if (debouncedExamSearch.trim()) params.search = debouncedExamSearch.trim();
      setExams(await getAdminExams(params));
    } catch (e) {
      console.error('Sınavlar hata:', e);
      showToast('Sınavlar yüklenirken bir hata oluştu.', 'error');
    } finally {
      setIsLoadingExams(false);
    }
  }, [isInstructor, examLanguageFilter, debouncedExamSearch, showToast]);

  const fetchQuestions = useCallback(async () => {
    setIsLoadingQuestions(true);
    try {
      const data = await getAdminQuestions(
        cleanLevel(filterLevel),
        '',
        normalizeQuestionType(filterType),
        isInstructor ? '' : filterLanguage,
        debouncedQuestionSearch.trim(),
      );
      setQuestions(data);
    } catch (e) {
      console.error('Sorular hata:', e);
      showToast('Soru havuzu yüklenirken bir hata oluştu.', 'error');
    } finally {
      setIsLoadingQuestions(false);
    }
  }, [filterLevel, filterType, filterLanguage, debouncedQuestionSearch, isInstructor, showToast]);

  useEffect(() => {
    if (activeTab === 'exams') fetchExams();
  }, [activeTab, fetchExams]);

  useEffect(() => {
    if (activeTab === 'pool') fetchQuestions();
  }, [activeTab, fetchQuestions]);

  const handleToggleStatus = async (examId) => {
    try {
      const result = await toggleExamStatus(examId);
      showToast(result.message || 'Durum güncellendi!', 'success');
      fetchExams();
    } catch (e) {
      console.error('Durum değiştirme hatası:', e);
      showToast(e.response?.data?.error || 'Sınav durumu değiştirilemedi!', 'error');
    }
  };

  const handleDeleteExam = async (exam) => {
    const confirmed = window.confirm(
      `"${exam.title}" sınavını silmek istediğinize emin misiniz? Havuzdaki sorular silinmez.`,
    );
    if (!confirmed) return;

    setDeletingExamId(exam.id);
    try {
      await deleteAdminExam(exam.id);
      showToast('Sınav kalıcı olarak silindi.', 'success');
      await fetchExams();
    } catch (e) {
      console.error('Sınav silme hatası:', e);
      showToast(e.response?.data?.error || 'Sınav silinemedi.', 'error');
    } finally {
      setDeletingExamId(null);
    }
  };

  const handleOpenDetail = async (examId) => {
    setIsDetailModalOpen(true);
    setIsLoadingDetail(true);
    setExamDetail(null);
    try {
      setExamDetail(await getExamDetail(examId));
    } catch (e) {
      console.error('Detay hata:', e);
    } finally {
      setIsLoadingDetail(false);
    }
  };

  const handleOpenEditExam = (exam) => {
    setEditingExam(exam);
    setEditExamForm({
      title: exam.title || '',
      duration: exam.duration ?? 60,
      passing_score: exam.passing_score ?? 70,
    });
  };

  const handleEditExamSubmit = async (e) => {
    e.preventDefault();
    if (!editingExam) return;
    setSavingExamEdit(true);
    try {
      await updateAdminExam(editingExam.id, {
        title: editExamForm.title.trim(),
        duration: Number(editExamForm.duration),
        passing_score: Number(editExamForm.passing_score),
      });
      showToast('Sınav bilgileri güncellendi.', 'success');
      setEditingExam(null);
      await fetchExams();
    } catch (error) {
      showToast(error.response?.data?.error || 'Sınav güncellenemedi.', 'error');
    } finally {
      setSavingExamEdit(false);
    }
  };

  const handleOpenAddQuestion = () => {
    setEditingQuestionId(null);
    setQuestionForm(createEmptyQuestion(isInstructor ? dbLangValue : ''));
    setAudioFile(null);
    setIsQuestionModalOpen(true);
  };

  const handleOpenEditQuestion = (question) => {
    setEditingQuestionId(question.id);
    setQuestionForm({
      level: String(question.level_ad || question.level || 'A1').toUpperCase(),
      text: question.text || '',
      question_type: question.question_type || 'GRAMMAR',
      language: isInstructor ? dbLangValue : normalizeLanguage(question.language) || question.language || '',
      is_reading: Boolean(question.is_reading || question.question_type === 'READING'),
      reading_text: question.reading_text || '',
      option_a: question.option_a || '',
      option_b: question.option_b || '',
      option_c: question.option_c || '',
      option_d: question.option_d || '',
      correct_answer: question.correct_answer || 'A',
    });
    setAudioFile(null);
    setIsQuestionModalOpen(true);
  };

  const handleQuestionSubmit = async (e) => {
    e.preventDefault();
    const targetLanguage = isInstructor ? dbLangValue : mapLang(questionForm.language);
    if (!targetLanguage) {
      showToast('Lütfen soru dilini seçiniz.', 'error');
      return;
    }

    const needsOptions = !['WRITING', 'SPEAKING'].includes(questionForm.question_type);
    setSavingQuestion(true);
    try {
      const fd = new FormData();
      fd.append('level', questionForm.level);
      fd.append('text', questionForm.text);
      fd.append('question_type', questionForm.question_type);
      fd.append('language', targetLanguage);
      fd.append('is_reading', questionForm.is_reading);
      fd.append('reading_text', questionForm.reading_text || '');
      if (needsOptions) {
        fd.append('option_a', questionForm.option_a);
        fd.append('option_b', questionForm.option_b);
        fd.append('option_c', questionForm.option_c);
        fd.append('option_d', questionForm.option_d);
        fd.append('correct_answer', questionForm.correct_answer);
      }
      if (audioFile) fd.append('audio_file', audioFile);

      if (editingQuestionId) {
        await updateAdminQuestion(editingQuestionId, fd);
        showToast('Soru başarıyla güncellendi!', 'success');
      } else {
        await createAdminQuestion(fd);
        showToast('Soru başarıyla eklendi!', 'success');
      }
      setIsQuestionModalOpen(false);
      setEditingQuestionId(null);
      setQuestionForm(createEmptyQuestion(isInstructor ? dbLangValue : ''));
      setAudioFile(null);
      fetchQuestions();
    } catch (error) {
      console.error('Soru hata:', error.response?.data);
      const errMsg = error.response?.data?.error || JSON.stringify(error.response?.data) || 'Bilinmeyen hata';
      showToast(`Soru kaydedilemedi: ${errMsg}`, 'error');
    } finally {
      setSavingQuestion(false);
    }
  };

  const handleDeleteQuestion = async (question) => {
    const confirmed = window.confirm('Bu soruyu soru havuzundan kalıcı olarak silmek istediğinize emin misiniz?');
    if (!confirmed) return;

    setDeletingQuestionId(question.id);
    try {
      await deleteAdminQuestion(question.id);
      showToast('Soru havuzdan silindi.', 'success');
      await fetchQuestions();
    } catch (e) {
      console.error('Soru silme hatası:', e);
      showToast(e.response?.data?.error || 'Soru silinemedi.', 'error');
    } finally {
      setDeletingQuestionId(null);
    }
  };

  const handleCreateExamSubmit = async (e) => {
    e.preventDefault();
    if (!newExam.title.trim()) {
      showToast('Lütfen sınav adını giriniz.', 'error');
      return;
    }
    const targetLanguage = isInstructor ? dbLangValue : mapLang(newExam.language);
    if (!targetLanguage) {
      showToast('Lütfen sınav dilini seçiniz.', 'error');
      return;
    }

    try {
      await createAdminExam({
        title: newExam.title.trim(),
        exam_type: newExam.exam_type,
        level: newExam.level,
        language: targetLanguage,
        passing_score: parseInt(newExam.passing_score, 10) || 70,
        duration: parseInt(newExam.duration, 10) || 60,
        question_ids: selectedQuestionIds,
        questions: selectedQuestionIds,
        is_adaptive: false,
        random_question_count: 0,
      });
      showToast('Sınav taslak olarak oluşturuldu! Aktif Sınavlar listesinden yayına alabilirsiniz.', 'success');
      setNewExam({
        title: '',
        exam_type: 'GRAMMAR',
        level: '',
        language: isInstructor ? dbLangValue : '',
        passing_score: '',
        duration: '',
      });
      setSelectedQuestionIds([]);
      setActiveTab('exams');
    } catch (error) {
      console.error('Sınav hata:', error.response?.data);
      const errMsg = error.response?.data?.error || JSON.stringify(error.response?.data) || 'Bilinmeyen hata';
      showToast(`Sınav oluşturulamadı: ${errMsg}`, 'error');
    }
  };

  const openQuestionSelector = async () => {
    const selectedLanguage = newExam.language || (isInstructor ? dbLangValue : '');
    if (!selectedLanguage) {
      showToast(
        isInstructor
          ? 'Eğitmen branşı henüz yüklenmedi. Lütfen oturumu yenileyip tekrar deneyiniz.'
          : 'Lütfen havuzdan soru seçmeden önce Sınav Dilini belirleyiniz.',
        'error',
      );
      return;
    }
    setIsSelectQuestionsModalOpen(true);
    setIsLoadingPool(true);
    try {
      const data = await getAdminQuestions(
        cleanLevel(newExam.level),
        '',
        normalizeQuestionType(newExam.exam_type),
        isInstructor ? '' : mapLang(selectedLanguage),
      );
      setPoolQuestions(data);
    } catch (e) {
      console.error('Havuz çekme hata:', e);
      showToast('Soru havuzu getirilemedi.', 'error');
    } finally {
      setIsLoadingPool(false);
    }
  };

  const toggleQuestionSelection = (qId) => {
    setSelectedQuestionIds((prev) =>
      prev.includes(qId) ? prev.filter((id) => id !== qId) : [...prev, qId],
    );
  };

  return (
    <div className="w-full flex flex-col md:flex-row min-h-[85vh] rounded-2xl overflow-hidden shadow-2xl border border-slate-200 relative">
      <Toast
        message={toast.message}
        type={toast.type}
        variant="floating"
        tone="solid"
        onClose={() => setToast({ message: '', type: 'success' })}
      />

      {isAdminUser(authPayload) ? <AdminSidebar /> : <InstructorSidebar />}

      <main className="flex-1 min-w-0 bg-slate-50 p-6 md:p-10 overflow-auto">
        <div className="max-w-6xl mx-auto w-full">
          <div className="mb-8">
            <h1 className="text-3xl font-black text-slate-900 tracking-tight">Merkezi Sınav Yönetimi</h1>
            <p className="text-slate-500 mt-2 text-sm">
              Tüm sınavları, soru havuzunu ve değerlendirmeleri tek bir yerden yönetin.
            </p>
          </div>

          <div className="flex flex-wrap gap-2 mb-8 bg-white p-1.5 rounded-xl border border-slate-200 shadow-sm w-fit">
            {[
              {
                key: 'exams',
                label: 'Aktif Sınavlar',
                Icon: ClipboardList,
                active: 'bg-slate-900 text-white shadow-md',
                idle: 'text-slate-500 hover:text-slate-800 hover:bg-slate-100',
              },
              {
                key: 'pool',
                label: 'Soru Havuzu',
                Icon: Database,
                active: 'bg-slate-900 text-white shadow-md',
                idle: 'text-slate-500 hover:text-slate-800 hover:bg-slate-100',
              },
              {
                key: 'create',
                label: 'Yeni Sınav Oluştur',
                Icon: PlusCircle,
                active: 'bg-indigo-600 text-white shadow-md',
                idle: 'text-slate-500 hover:text-indigo-600 hover:bg-indigo-50',
              },
            ].map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() => setActiveTab(tab.key)}
                className={`flex items-center gap-2 px-5 py-2.5 text-sm font-bold rounded-lg transition-all ${
                  activeTab === tab.key ? tab.active : tab.idle
                }`}
              >
                <tab.Icon className="w-4 h-4" />
                {tab.label}
              </button>
            ))}
          </div>

          {activeTab === 'exams' && (
            <ActiveExamsTab
              exams={exams}
              isInstructor={isInstructor}
              examLanguageFilter={examLanguageFilter}
              onExamLanguageFilterChange={setExamLanguageFilter}
              examSearch={examSearch}
              onExamSearchChange={setExamSearch}
              isLoadingExams={isLoadingExams}
              deletingExamId={deletingExamId}
              onToggleStatus={handleToggleStatus}
              onOpenDetail={handleOpenDetail}
              onOpenEdit={handleOpenEditExam}
              onDeleteExam={handleDeleteExam}
            />
          )}

          {activeTab === 'pool' && (
            <QuestionPoolTab
              questions={questions}
              isInstructor={isInstructor}
              filterLanguage={filterLanguage}
              onFilterLanguageChange={setFilterLanguage}
              filterLevel={filterLevel}
              onFilterLevelChange={setFilterLevel}
              filterType={filterType}
              onFilterTypeChange={setFilterType}
              questionSearch={questionSearch}
              onQuestionSearchChange={setQuestionSearch}
              isLoadingQuestions={isLoadingQuestions}
              deletingQuestionId={deletingQuestionId}
              onOpenAddModal={handleOpenAddQuestion}
              onOpenEditModal={handleOpenEditQuestion}
              onDeleteQuestion={handleDeleteQuestion}
            />
          )}

          {activeTab === 'create' && (
            <CreateExamTab
              newExam={newExam}
              onChangeNewExam={setNewExam}
              isInstructor={isInstructor}
              dbLangValue={dbLangValue}
              instructorLanguageLabel={instructorLanguageLabel}
              selectedQuestionIds={selectedQuestionIds}
              onClearSelectedQuestions={() => setSelectedQuestionIds([])}
              onOpenQuestionSelector={openQuestionSelector}
              onSubmit={handleCreateExamSubmit}
            />
          )}
        </div>
      </main>

      <ExamDetailModal
        isOpen={isDetailModalOpen}
        isLoading={isLoadingDetail}
        examDetail={examDetail}
        onClose={() => setIsDetailModalOpen(false)}
      />

      <ExamEditModal
        exam={editingExam}
        formData={editExamForm}
        onChange={setEditExamForm}
        onSubmit={handleEditExamSubmit}
        onClose={() => setEditingExam(null)}
        saving={savingExamEdit}
      />

      <QuestionFormModal
        isOpen={isQuestionModalOpen}
        isEditing={Boolean(editingQuestionId)}
        formData={questionForm}
        onChange={setQuestionForm}
        audioFile={audioFile}
        onAudioFileChange={setAudioFile}
        isInstructor={isInstructor}
        dbLangValue={dbLangValue}
        instructorLanguageLabel={instructorLanguageLabel}
        saving={savingQuestion}
        onSubmit={handleQuestionSubmit}
        onClose={() => setIsQuestionModalOpen(false)}
      />

      <SelectPoolQuestionsModal
        isOpen={isSelectQuestionsModalOpen}
        language={newExam.language || dbLangValue}
        examType={newExam.exam_type}
        isLoadingPool={isLoadingPool}
        poolQuestions={poolQuestions}
        selectedQuestionIds={selectedQuestionIds}
        onToggleQuestion={toggleQuestionSelection}
        onConfirm={() => {
          setIsSelectQuestionsModalOpen(false);
          showToast(`${selectedQuestionIds.length} soru sınava eklendi!`, 'success');
        }}
        onClose={() => setIsSelectQuestionsModalOpen(false)}
      />
    </div>
  );
};

export default ExamCenter;
