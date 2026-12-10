/* eslint-disable react/prop-types */
import { useEffect, useMemo, useRef, useState } from 'react';
import { Award, CheckCircle2, Loader2, X } from 'lucide-react';
import { api } from '../../services/api';
import { useExperimentLogger } from '../../hooks/useExperimentLogger';

const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];

const getNextLevel = (currentLevel) => {
  const index = LEVELS.indexOf(currentLevel);
  if (index < 0) return 'A1';
  return LEVELS[Math.min(index + 1, LEVELS.length - 1)];
};

const EvaluationModal = ({ isOpen, onClose, student, evaluation, onSuccess }) => {
  const { startTask, finishTask } = useExperimentLogger({ taskCode: 'G6' });
  const [speakingScore, setSpeakingScore] = useState('');
  const [isPassed, setIsPassed] = useState(null);
  const [assignedNewLevel, setAssignedNewLevel] = useState('A1');
  const [instructorNotes, setInstructorNotes] = useState('');
  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const isSubmittingRef = useRef(false);

  const currentLevel = evaluation?.evaluated_level || student?.level || 'A1';
  const scores = useMemo(() => evaluation?.scores || {}, [evaluation?.scores]);
  const failedModules = useMemo(() => {
    const sources = evaluation?.sources || {};
    return Object.entries(sources)
      .filter(([, meta]) => meta && meta.is_passed === false)
      .map(([mod]) => mod.toUpperCase());
  }, [evaluation?.sources]);

  useEffect(() => {
    if (!isOpen) return;
    startTask({ taskCode: 'G6' });
    setSpeakingScore(scores.speaking_score ?? '');
    setIsPassed(null);
    setAssignedNewLevel(currentLevel);
    setInstructorNotes('');
    setError('');
    setIsSubmitting(false);
    isSubmittingRef.current = false;
  }, [isOpen, currentLevel, scores.speaking_score, startTask]);

  const averageScore = useMemo(() => {
    const values = [
      scores.grammar_score,
      scores.reading_score,
      scores.listening_score,
      scores.writing_score,
      speakingScore === '' ? null : Number(speakingScore),
    ].filter((value) => value !== null && value !== undefined && Number.isFinite(Number(value)));

    if (values.length === 0) return null;
    return values.reduce((total, value) => total + Number(value), 0) / values.length;
  }, [scores, speakingScore]);

  if (!isOpen) return null;

  const handleDecisionChange = (nextDecision) => {
    setIsPassed(nextDecision);
    setError('');
    setAssignedNewLevel(nextDecision ? getNextLevel(currentLevel) : currentLevel);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (isSubmittingRef.current) return;

    if (isPassed !== true && isPassed !== false) {
      setError('Lütfen nihai karar (Geçti veya Kaldı) seçiniz.');
      return;
    }

    if (speakingScore !== '') {
      const numericSpeakingScore = Number(speakingScore);
      if (!Number.isFinite(numericSpeakingScore) || numericSpeakingScore < 0 || numericSpeakingScore > 100) {
        setError('Konuşma notu 0 ile 100 arasında olmalıdır.');
        return;
      }
    }

    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setError('');

    try {
      const response = await api.post(`exams/instructor/student-evaluation/${student.id}/`, {
        grammar_score: scores.grammar_score,
        reading_score: scores.reading_score,
        listening_score: scores.listening_score,
        writing_score: scores.writing_score,
        speaking_score: speakingScore === '' ? null : Number(speakingScore),
        is_passed: isPassed,
        assigned_new_level: assignedNewLevel,
        instructor_notes: instructorNotes.trim(),
      });
      await finishTask({
        taskCode: 'G6',
        actionType: 'LEVEL_EVALUATION_UI',
        targetType: 'StudentLevelEvaluation',
        targetId: response.data?.evaluation?.id || student.id,
        isSuccess: true,
        metadata: {
          student_id: student.id,
          assigned_new_level: assignedNewLevel,
          is_passed: isPassed,
        },
      });
      await onSuccess(response.data);
    } catch (requestError) {
      await finishTask({
        taskCode: 'G6',
        actionType: 'LEVEL_EVALUATION_UI',
        targetType: 'StudentLevelEvaluation',
        targetId: student.id,
        isSuccess: false,
        errorType: 'LEVEL_EVALUATION_ERROR',
      });
      setError(
        requestError.response?.data?.error ||
        'Karne kaydedilirken beklenmeyen bir hata oluştu.'
      );
      isSubmittingRef.current = false;
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm">
      <div className="flex max-h-[92vh] w-full max-w-2xl flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-start justify-between border-b border-slate-100 bg-gradient-to-r from-indigo-50 to-violet-50 p-6">
          <div className="flex gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-white shadow-lg shadow-indigo-200">
              <Award className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-xl font-black text-slate-900">Kur Değerlendirmesini Tamamla</h2>
              <p className="mt-1 text-sm font-medium text-slate-500">
                {student.ad} {student.soyad} · Değerlendirilen kur: {currentLevel}
              </p>
            </div>
          </div>
          <button type="button" onClick={onClose} disabled={isSubmitting} className="rounded-xl p-2 text-slate-400 transition hover:bg-white hover:text-slate-700 disabled:opacity-50" aria-label="Değerlendirme penceresini kapat">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="overflow-y-auto p-6">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              ['Gramer', scores.grammar_score],
              ['Okuma', scores.reading_score],
              ['Dinleme', scores.listening_score],
              ['Yazma', scores.writing_score],
            ].map(([label, score]) => (
              <div key={label} className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-center">
                <p className="text-xs font-bold uppercase tracking-wide text-slate-500">{label}</p>
                <p className="mt-2 text-2xl font-black text-slate-900">{score ?? '—'}</p>
              </div>
            ))}
          </div>

          <div className="mt-5 grid gap-5 sm:grid-cols-2">
            <div>
              <label htmlFor="speaking-score" className="mb-2 block text-sm font-bold text-slate-700">Konuşma Notu (İsteğe bağlı)</label>
              <input id="speaking-score" type="number" min="0" max="100" step="0.01" value={speakingScore} onChange={(event) => setSpeakingScore(event.target.value)} placeholder="Sınav yapılmadıysa boş bırakın" className="w-full rounded-xl border border-slate-300 px-4 py-3 outline-none transition focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100" />
            </div>
            <div className="rounded-2xl bg-indigo-600 p-5 text-white shadow-lg shadow-indigo-100">
              <p className="text-xs font-bold uppercase tracking-wider text-indigo-200">Kur Ortalaması</p>
              <p className="mt-1 text-4xl font-black">{averageScore === null ? '—' : `%${averageScore.toFixed(2)}`}</p>
              <p className="mt-1 text-xs text-indigo-200">Nihai değer backend tarafından yeniden hesaplanır.</p>
            </div>
          </div>

          <div className="mt-6">
            <span className="mb-2 block text-sm font-bold text-slate-700">Nihai Karar *</span>
            {failedModules.length > 0 && (
              <div className="mb-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs font-bold text-amber-800">
                Dikkat: Öğrencinin baraj altında kalan modülleri var ({failedModules.join(', ')}).
              </div>
            )}
            <div className="grid grid-cols-2 gap-3 rounded-2xl bg-slate-100 p-1.5">
              <button
                type="button"
                onClick={() => handleDecisionChange(true)}
                className={`rounded-xl px-4 py-3 text-sm font-black transition ${
                  isPassed === true ? 'bg-emerald-600 text-white shadow' : 'text-slate-600 hover:bg-white'
                }`}
              >
                Geçti
              </button>
              <button
                type="button"
                onClick={() => handleDecisionChange(false)}
                className={`rounded-xl px-4 py-3 text-sm font-black transition ${
                  isPassed === false ? 'bg-rose-600 text-white shadow' : 'text-slate-600 hover:bg-white'
                }`}
              >
                Kaldı
              </button>
            </div>
            {isPassed === null && (
              <p className="mt-1.5 text-xs font-semibold text-amber-700">
                Kaydetmek için önce Geçti veya Kaldı kararını seçiniz.
              </p>
            )}
          </div>

          <div className="mt-5">
            <label htmlFor="assigned-level" className="mb-2 block text-sm font-bold text-slate-700">Yeni Atanacak Kur</label>
            <select id="assigned-level" value={assignedNewLevel} onChange={(event) => setAssignedNewLevel(event.target.value)} className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 font-bold text-slate-800 outline-none transition focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100">
              {LEVELS.map((level) => <option key={level} value={level}>{level}</option>)}
            </select>
          </div>

          <div className="mt-5">
            <label htmlFor="instructor-notes" className="mb-2 block text-sm font-bold text-slate-700">Eğitmen Notu</label>
            <textarea id="instructor-notes" rows="4" value={instructorNotes} onChange={(event) => setInstructorNotes(event.target.value)} placeholder="Öğrencinin güçlü yönleri ve gelişim önerileri..." className="w-full resize-none rounded-xl border border-slate-300 px-4 py-3 outline-none transition focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100" />
          </div>

          {error && <div className="mt-5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm font-bold text-rose-700">{error}</div>}

          <div className="mt-6 flex justify-end gap-3 border-t border-slate-100 pt-5">
            <button type="button" onClick={onClose} disabled={isSubmitting} className="rounded-xl border border-slate-300 px-5 py-3 text-sm font-bold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50">İptal</button>
            <button type="submit" disabled={isSubmitting || isPassed === null} className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 text-sm font-black text-white shadow-lg shadow-indigo-200 transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60">
              {isSubmitting ? <Loader2 className="h-5 w-5 animate-spin" /> : <CheckCircle2 className="h-5 w-5" />}
              {isSubmitting ? 'Kaydediliyor...' : 'Karneyi Onayla ve Seviyeyi Güncelle'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default EvaluationModal;
