import { AlertCircle, Award, BarChart2, Loader2, X } from 'lucide-react';

/* eslint-disable react/prop-types */
const ProgressBar = ({ label, value, passingScore = 70, isPassed = null }) => {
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

  const numericValue = Number(value);
  const threshold = Number.isFinite(Number(passingScore)) ? Number(passingScore) : 70;
  const passed =
    isPassed !== null && isPassed !== undefined ? Boolean(isPassed) : numericValue >= threshold;

  let colorClass = 'bg-blue-500';
  if (!passed) colorClass = 'bg-red-500';
  else if (numericValue >= 85) colorClass = 'bg-emerald-500';

  return (
    <div className="mb-4">
      <div className="flex justify-between items-center gap-2 mb-1">
        <span className="text-sm font-bold text-slate-700">{label}</span>
        <div className="flex items-center gap-2">
          <span
            className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
              passed ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'
            }`}
          >
            {passed ? `Geçti (Baraj: ${threshold})` : `Başarısız (Baraj: ${threshold})`}
          </span>
          <span className={`text-sm font-bold ${passed ? 'text-slate-900' : 'text-rose-700'}`}>
            %{value}
          </span>
        </div>
      </div>
      <div className="w-full bg-slate-200 rounded-full h-2.5 overflow-hidden">
        <div
          className={`h-2.5 rounded-full ${colorClass} transition-all duration-500`}
          style={{ width: `${value}%` }}
        ></div>
      </div>
    </div>
  );
};

const StudentAnalysisModal = ({
  student,
  evaluationData,
  evaluationLoading,
  evaluationError,
  coreScoresComplete,
  onClose,
  onRetry,
  onOpenEvaluationModal,
}) => {
  if (!student) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
      <div className="flex max-h-[92vh] w-full max-w-xl flex-col overflow-hidden rounded-3xl bg-white shadow-2xl animate-in zoom-in-95 duration-200">
        <div className="flex items-center justify-between border-b border-slate-100 bg-gradient-to-r from-blue-50 to-indigo-50 p-6">
          <div>
            <h3 className="flex items-center gap-2 text-xl font-black text-slate-900">
              <BarChart2 className="h-5 w-5 text-blue-600" />
              Modül Notları ve Kur Analizi
            </h3>
            <p className="mt-1 text-sm font-medium text-slate-500">
              {student.ad} {student.soyad}
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-xl p-2 text-slate-400 transition hover:bg-white hover:text-slate-700"
            aria-label="Analiz penceresini kapat"
          >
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
              <div className="flex items-center gap-2 font-black">
                <AlertCircle className="h-5 w-5" />
                Veriler yüklenemedi
              </div>
              <p className="mt-2 text-sm font-medium">{evaluationError}</p>
              <button
                type="button"
                onClick={() => onRetry(student)}
                className="mt-4 rounded-xl bg-rose-600 px-4 py-2 text-sm font-bold text-white"
              >
                Tekrar Dene
              </button>
            </div>
          )}

          {!evaluationLoading && evaluationData && (
            <>
              <div className="mb-6 grid grid-cols-2 gap-4">
                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-xs font-bold uppercase tracking-wide text-slate-400">Mevcut Kur</p>
                  <p className="mt-1 text-2xl font-black text-slate-900">
                    {evaluationData.evaluated_level || '—'}
                  </p>
                </div>
                <div className="rounded-2xl bg-indigo-600 p-4 text-white shadow-lg shadow-indigo-100">
                  <p className="text-xs font-bold uppercase tracking-wide text-indigo-200">
                    Modül Ortalaması
                  </p>
                  <p className="mt-1 text-2xl font-black">
                    {evaluationData.average_score === null ? '—' : `%${evaluationData.average_score}`}
                  </p>
                </div>
              </div>

              <ProgressBar
                label="Gramer (Dilbilgisi)"
                value={evaluationData.scores?.grammar_score}
                passingScore={
                  evaluationData.sources?.grammar?.passing_score ??
                  evaluationData.passing_threshold ??
                  70
                }
                isPassed={evaluationData.sources?.grammar?.is_passed}
              />
              <ProgressBar
                label="Okuma (Reading)"
                value={evaluationData.scores?.reading_score}
                passingScore={
                  evaluationData.sources?.reading?.passing_score ??
                  evaluationData.passing_threshold ??
                  70
                }
                isPassed={evaluationData.sources?.reading?.is_passed}
              />
              <ProgressBar
                label="Dinleme (Listening)"
                value={evaluationData.scores?.listening_score}
                passingScore={
                  evaluationData.sources?.listening?.passing_score ??
                  evaluationData.passing_threshold ??
                  70
                }
                isPassed={evaluationData.sources?.listening?.is_passed}
              />
              <ProgressBar
                label="Yazma (Writing)"
                value={evaluationData.scores?.writing_score}
                passingScore={
                  evaluationData.sources?.writing?.passing_score ??
                  evaluationData.passing_threshold ??
                  70
                }
                isPassed={evaluationData.sources?.writing?.is_passed}
              />

              <div className="mt-5 rounded-2xl border border-dashed border-violet-300 bg-violet-50 p-4">
                <div className="flex items-center gap-3">
                  <Award className="h-5 w-5 text-violet-600" />
                  <div>
                    <p className="text-sm font-black text-violet-800">Konuşma Sınavı</p>
                    <p className="text-xs font-medium text-violet-600">
                      {evaluationData.scores?.speaking_score === null
                        ? 'Sınav yapılmadı; değerlendirme sırasında elle not girebilirsiniz.'
                        : `%${evaluationData.scores.speaking_score}`}
                    </p>
                  </div>
                </div>
              </div>

              {!coreScoresComplete && (
                <p className="mt-4 rounded-xl bg-amber-50 p-3 text-xs font-bold text-amber-700">
                  Karne oluşturmak için dört temel modül sınavının tamamlanması gerekir.
                </p>
              )}
            </>
          )}
        </div>

        <div className="flex justify-end gap-3 border-t border-slate-100 bg-slate-50 p-5">
          <button
            onClick={onClose}
            className="rounded-xl border border-slate-300 bg-white px-5 py-2.5 text-sm font-bold text-slate-700 transition hover:bg-slate-100"
          >
            Kapat
          </button>
          <button
            onClick={onOpenEvaluationModal}
            disabled={!coreScoresComplete || evaluationLoading}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-black text-white shadow-md transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Award className="h-4 w-4" />
            Kur Değerlendirmesini Tamamla
          </button>
        </div>
      </div>
    </div>
  );
};

export default StudentAnalysisModal;
