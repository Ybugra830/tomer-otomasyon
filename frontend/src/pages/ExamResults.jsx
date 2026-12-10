import { useEffect, useState } from 'react';
import StudentSidebar from '../components/StudentSidebar';
import { api } from '../services/api';
import {
  Eye,
  X,
  CheckCircle2,
  XCircle,
  MinusCircle,
  Loader2,
  BookOpen,
  FileText,
  AlertCircle,
} from 'lucide-react';

const STATUS_LABELS = {
  SUCCESS: 'BAŞARILI',
  RETRY_REQUIRED: 'TEKRAR GEREKİYOR',
};

const formatDate = (value) => {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? '—'
    : new Intl.DateTimeFormat('tr-TR').format(date);
};

const formatScore = (value) => {
  const score = Number(value);
  if (!Number.isFinite(score)) return '—';
  return Number.isInteger(score)
    ? String(score)
    : score.toFixed(2).replace(/0+$/, '').replace(/\.$/, '');
};

const ExamResults = () => {
  const [results, setResults] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState('');
  const [retryKey, setRetryKey] = useState(0);

  // Detaylı Soru Analizi Modal State'leri
  const [selectedReviewMeta, setSelectedReviewMeta] = useState(null);
  const [reviewData, setReviewData] = useState(null);
  const [reviewLoading, setReviewLoading] = useState(false);
  const [reviewError, setReviewError] = useState('');

  useEffect(() => {
    const controller = new AbortController();

    const fetchResults = async () => {
      setIsLoading(true);
      setErrorMessage('');

      try {
        const response = await api.get('exams/student/evaluations/', {
          signal: controller.signal,
        });
        setResults(Array.isArray(response.data) ? response.data : []);
      } catch (error) {
        if (error.code === 'ERR_CANCELED') return;
        setErrorMessage(
          error.response?.data?.error ||
          error.response?.data?.detail ||
          'Sınav sonuçları yüklenemedi. Lütfen bağlantınızı kontrol edip tekrar deneyin.'
        );
      } finally {
        if (!controller.signal.aborted) setIsLoading(false);
      }
    };

    fetchResults();
    return () => controller.abort();
  }, [retryKey]);

  const handleOpenReview = async (result) => {
    if (!result?.assignment_id || !result?.can_review) return;
    setSelectedReviewMeta(result);
    setReviewData(null);
    setReviewError('');
    setReviewLoading(true);

    try {
      const response = await api.get(`exams/student/assignment-review/${result.assignment_id}/`);
      setReviewData(response.data);
    } catch (error) {
      setReviewError(
        error.response?.data?.error ||
        error.response?.data?.detail ||
        'Sınav analizi yüklenemedi. Lütfen tekrar deneyin.'
      );
    } finally {
      setReviewLoading(false);
    }
  };

  const handleCloseReview = () => {
    setSelectedReviewMeta(null);
    setReviewData(null);
    setReviewError('');
    setReviewLoading(false);
  };

  return (
    <div className="w-full min-h-[85vh] flex flex-col md:flex-row rounded-2xl overflow-hidden shadow-2xl border border-slate-200">
      <StudentSidebar />

      <main className="flex-grow bg-slate-50 p-6 md:p-10 overflow-auto">
        <div className="max-w-5xl mx-auto space-y-8">
          <div className="bg-white rounded-2xl p-6 shadow-sm border border-slate-100">
            <h1 className="text-3xl font-bold text-slate-800">Sınav Sonuçları</h1>
            <p className="text-slate-500 mt-1">
              Geçmiş sınav performansınızı, notlarınızı ve tamamlanmış sınavlarınızın soru bazlı analizini buradan inceleyebilirsiniz.
            </p>
          </div>

          <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-100 text-slate-500 text-sm uppercase tracking-wider">
                    <th className="p-5 font-semibold">Sınav Adı</th>
                    <th className="p-5 font-semibold">Tarih</th>
                    <th className="p-5 font-semibold text-center">Puan</th>
                    <th className="p-5 font-semibold text-center">Durum</th>
                    <th className="p-5 font-semibold text-right">Analiz</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {isLoading && (
                    <tr>
                      <td colSpan="5" className="p-10 text-center text-slate-500 font-medium animate-pulse">
                        Sınav sonuçları yükleniyor...
                      </td>
                    </tr>
                  )}

                  {!isLoading && errorMessage && (
                    <tr>
                      <td colSpan="5" className="p-10 text-center">
                        <p className="text-rose-700 font-semibold">{errorMessage}</p>
                        <button
                          type="button"
                          onClick={() => setRetryKey((value) => value + 1)}
                          className="mt-4 rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-bold text-white hover:bg-slate-800"
                        >
                          Tekrar Dene
                        </button>
                      </td>
                    </tr>
                  )}

                  {!isLoading && !errorMessage && results.map((result) => {
                    const isSuccessful = result.status === 'SUCCESS';
                    const canReview = result.source === 'assignment' && result.can_review && result.assignment_id;
                    return (
                      <tr key={result.id} className="hover:bg-slate-50/50 transition-colors">
                        <td className="p-5 font-bold text-slate-800">{result.exam_name}</td>
                        <td className="p-5 text-slate-600 text-sm font-medium">{formatDate(result.date)}</td>
                        <td className="p-5 text-center">
                          <span className={`text-lg font-bold ${isSuccessful ? 'text-emerald-600' : 'text-red-600'}`}>
                            {formatScore(result.score)}
                          </span>
                        </td>
                        <td className="p-5 text-center">
                          <span className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider shadow-sm border ${isSuccessful ? 'bg-emerald-100 text-emerald-700 border-emerald-200' : 'bg-orange-100 text-orange-700 border-orange-200'}`}>
                            {STATUS_LABELS[result.status] || 'TEKRAR GEREKİYOR'}
                          </span>
                        </td>
                        <td className="p-5 text-right">
                          {canReview ? (
                            <button
                              type="button"
                              onClick={() => handleOpenReview(result)}
                              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-indigo-50 text-indigo-700 hover:bg-indigo-600 hover:text-white border border-indigo-200 text-xs font-bold transition-colors shadow-sm"
                            >
                              <Eye className="w-4 h-4" />
                              Detaylı Analiz / Cevapları Gör
                            </button>
                          ) : (
                            <span className="text-xs font-medium text-slate-400">—</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}

                  {!isLoading && !errorMessage && results.length === 0 && (
                    <tr>
                      <td colSpan="5" className="p-10 text-center text-slate-500">
                        Henüz açıklanmış bir sınav sonucunuz bulunmuyor.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </main>

      {/* Detaylı Soru Analizi Modalı */}
      {selectedReviewMeta && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="w-full max-w-4xl max-h-[90vh] bg-white rounded-2xl shadow-2xl border border-slate-200 flex flex-col overflow-hidden">
            {/* Header */}
            <div className="px-6 py-5 bg-slate-50 border-b border-slate-200 flex items-center justify-between gap-4 shrink-0">
              <div>
                <h2 className="text-xl font-black text-slate-900">
                  {reviewData?.exam_title || selectedReviewMeta.exam_name}
                </h2>
                <p className="text-xs font-semibold text-slate-500 mt-1">
                  Detaylı Soru Analizi ve Cevap Anahtarı
                </p>
              </div>
              <button
                type="button"
                onClick={handleCloseReview}
                className="p-2 rounded-xl text-slate-400 hover:text-slate-700 hover:bg-slate-200/60 transition-colors"
                aria-label="Analiz penceresini kapat"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Body */}
            <div className="p-6 overflow-y-auto flex-grow bg-slate-50/50 space-y-6">
              {reviewLoading && (
                <div className="py-16 flex flex-col items-center justify-center text-indigo-600">
                  <Loader2 className="w-10 h-10 animate-spin mb-3" />
                  <p className="text-sm font-bold text-slate-600">Soru analizi yükleniyor...</p>
                </div>
              )}

              {!reviewLoading && reviewError && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-rose-700 flex items-start gap-3">
                  <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold text-sm">{reviewError}</p>
                    <button
                      type="button"
                      onClick={() => handleOpenReview(selectedReviewMeta)}
                      className="mt-3 px-4 py-2 rounded-lg bg-rose-600 text-white text-xs font-bold hover:bg-rose-700"
                    >
                      Tekrar Dene
                    </button>
                  </div>
                </div>
              )}

              {!reviewLoading && !reviewError && reviewData && (
                <>
                  {/* Özet Kartları */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="bg-white rounded-xl p-4 border border-slate-200 text-center">
                      <p className="text-xs font-bold text-slate-400 uppercase">Puan</p>
                      <p className="text-2xl font-black text-indigo-600 mt-1">
                        {formatScore(reviewData.achieved_score)}
                      </p>
                    </div>
                    <div className="bg-emerald-50 rounded-xl p-4 border border-emerald-200 text-center">
                      <p className="text-xs font-bold text-emerald-700 uppercase">Doğru</p>
                      <p className="text-2xl font-black text-emerald-800 mt-1">
                        {reviewData.summary?.correct_count ?? 0}
                      </p>
                    </div>
                    <div className="bg-rose-50 rounded-xl p-4 border border-rose-200 text-center">
                      <p className="text-xs font-bold text-rose-700 uppercase">Yanlış</p>
                      <p className="text-2xl font-black text-rose-800 mt-1">
                        {reviewData.summary?.wrong_count ?? 0}
                      </p>
                    </div>
                    <div className="bg-slate-100 rounded-xl p-4 border border-slate-200 text-center">
                      <p className="text-xs font-bold text-slate-500 uppercase">Toplam Soru</p>
                      <p className="text-2xl font-black text-slate-800 mt-1">
                        {reviewData.summary?.total_questions ?? reviewData.questions?.length ?? 0}
                      </p>
                    </div>
                  </div>

                  {/* Soru Listesi */}
                  <div className="space-y-4">
                    {(reviewData.questions || []).map((q) => {
                      const badge = (() => {
                        if (q.is_writing) {
                          if (q.status === 'GRADED') {
                            return (
                              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-indigo-100 text-indigo-700 border border-indigo-200">
                                <FileText className="w-3.5 h-3.5" />
                                Eğitmen Puanı: {formatScore(q.instructor_score)}
                              </span>
                            );
                          }
                          return (
                            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-700 border border-amber-200">
                              Değerlendirme Bekliyor
                            </span>
                          );
                        }
                        if (q.status === 'CORRECT') {
                          return (
                            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-700 border border-emerald-200">
                              <CheckCircle2 className="w-3.5 h-3.5" />
                              Doğru
                            </span>
                          );
                        }
                        if (q.status === 'WRONG') {
                          return (
                            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-rose-100 text-rose-700 border border-rose-200">
                              <XCircle className="w-3.5 h-3.5" />
                              Yanlış
                            </span>
                          );
                        }
                        return (
                          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-slate-100 text-slate-600 border border-slate-200">
                            <MinusCircle className="w-3.5 h-3.5" />
                            Boş
                          </span>
                        );
                      })();

                      return (
                        <div
                          key={q.question_id}
                          className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-4"
                        >
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <span className="text-xs font-black uppercase tracking-wider text-slate-400">
                              Soru {q.order}
                            </span>
                            {badge}
                          </div>

                          {q.is_reading && q.reading_text && (
                            <div className="p-4 rounded-xl bg-emerald-50/50 border border-emerald-100 text-xs text-slate-700 whitespace-pre-wrap">
                              <div className="flex items-center gap-1.5 font-bold text-emerald-800 mb-1.5">
                                <BookOpen className="w-4 h-4" />
                                Okuma Parçası
                              </div>
                              {q.reading_text}
                            </div>
                          )}

                          <p className="font-bold text-slate-800 text-base">{q.text}</p>

                          {q.is_writing ? (
                            <div className="space-y-3">
                              <div className="p-4 rounded-xl bg-amber-50/50 border border-amber-200">
                                <p className="text-xs font-bold text-amber-800 uppercase mb-1">
                                  Sizin Yazma Cevabınız
                                </p>
                                <p className="text-sm text-slate-800 whitespace-pre-wrap leading-relaxed">
                                  {q.student_text || 'Bu soru boş bırakılmış.'}
                                </p>
                              </div>
                              {q.instructor_feedback && (
                                <div className="p-4 rounded-xl bg-indigo-50/60 border border-indigo-200">
                                  <p className="text-xs font-bold text-indigo-800 uppercase mb-1">
                                    Eğitmen Geri Bildirimi
                                  </p>
                                  <p className="text-sm text-indigo-900 whitespace-pre-wrap">
                                    {q.instructor_feedback}
                                  </p>
                                </div>
                              )}
                            </div>
                          ) : (
                            <div className="space-y-2">
                              {Object.entries(q.options || {}).map(([optKey, optText]) => {
                                const isCorrectOpt = q.correct_answer === optKey;
                                const isStudentOpt = q.student_answer === optKey;

                                let optClass = 'border-slate-200 bg-slate-50/50 text-slate-700';
                                if (isCorrectOpt) {
                                  optClass = 'border-emerald-400 bg-emerald-50 text-emerald-900 font-semibold';
                                } else if (isStudentOpt && !isCorrectOpt) {
                                  optClass = 'border-rose-400 bg-rose-50 text-rose-900 font-semibold';
                                }

                                return (
                                  <div
                                    key={optKey}
                                    className={`px-4 py-2.5 rounded-xl border flex items-center justify-between gap-3 text-sm ${optClass}`}
                                  >
                                    <div className="flex items-start gap-2.5">
                                      <span className="font-black shrink-0">{optKey})</span>
                                      <span>{optText}</span>
                                    </div>
                                    <div className="flex items-center gap-1.5 shrink-0 text-xs font-bold">
                                      {isStudentOpt && (
                                        <span className="px-2 py-0.5 rounded bg-white/80 border border-current">
                                          Sizin Cevabınız
                                        </span>
                                      )}
                                      {isCorrectOpt && (
                                        <span className="px-2 py-0.5 rounded bg-emerald-600 text-white">
                                          Doğru Cevap
                                        </span>
                                      )}
                                    </div>
                                  </div>
                                );
                              })}

                              <div className="pt-2 flex flex-wrap gap-4 text-xs font-bold text-slate-600">
                                <span>
                                  Verdiğiniz Cevap:{' '}
                                  <strong className={q.is_correct ? 'text-emerald-700' : 'text-rose-700'}>
                                    {q.student_answer || 'Boş'}
                                  </strong>
                                </span>
                                <span>
                                  Doğru Cevap:{' '}
                                  <strong className="text-emerald-700">
                                    {q.correct_answer || '—'}
                                  </strong>
                                </span>
                              </div>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </>
              )}
            </div>

            {/* Footer */}
            <div className="px-6 py-4 bg-white border-t border-slate-200 flex justify-end shrink-0">
              <button
                type="button"
                onClick={handleCloseReview}
                className="px-6 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-bold transition-colors"
              >
                Kapat
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ExamResults;
