import { useEffect, useState } from 'react';
import StudentSidebar from '../components/StudentSidebar';
import { api } from '../services/api';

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
  return Number.isInteger(score) ? String(score) : score.toFixed(2).replace(/0+$/, '').replace(/\.$/, '');
};

const ExamResults = () => {
  const [results, setResults] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState('');
  const [retryKey, setRetryKey] = useState(0);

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

  return (
    <div className="w-full min-h-[85vh] flex flex-col md:flex-row rounded-2xl overflow-hidden shadow-2xl border border-slate-200">
      <StudentSidebar />

      <main className="flex-grow bg-slate-50 p-6 md:p-10 overflow-auto">
        <div className="max-w-5xl mx-auto space-y-8">
          <div className="bg-white rounded-2xl p-6 shadow-sm border border-slate-100">
            <h1 className="text-3xl font-bold text-slate-800">Sınav Sonuçları</h1>
            <p className="text-slate-500 mt-1">Geçmiş sınav performansınızı ve notlarınızı buradan detaylı olarak inceleyebilirsiniz.</p>
          </div>

          <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-100 text-slate-500 text-sm uppercase tracking-wider">
                    <th className="p-5 font-semibold">Sınav Adı</th>
                    <th className="p-5 font-semibold">Tarih</th>
                    <th className="p-5 font-semibold text-center">Puan</th>
                    <th className="p-5 font-semibold text-right">Durum</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {isLoading && (
                    <tr>
                      <td colSpan="4" className="p-10 text-center text-slate-500 font-medium animate-pulse">
                        Sınav sonuçları yükleniyor...
                      </td>
                    </tr>
                  )}

                  {!isLoading && errorMessage && (
                    <tr>
                      <td colSpan="4" className="p-10 text-center">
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
                    return (
                      <tr key={result.id} className="hover:bg-slate-50/50 transition-colors">
                        <td className="p-5 font-bold text-slate-800">{result.exam_name}</td>
                        <td className="p-5 text-slate-600 text-sm font-medium">{formatDate(result.date)}</td>
                        <td className="p-5 text-center">
                          <span className={`text-lg font-bold ${isSuccessful ? 'text-emerald-600' : 'text-red-600'}`}>
                            {formatScore(result.score)}
                          </span>
                        </td>
                        <td className="p-5 text-right">
                          <span className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider shadow-sm border ${isSuccessful ? 'bg-emerald-100 text-emerald-700 border-emerald-200' : 'bg-orange-100 text-orange-700 border-orange-200'}`}>
                            {STATUS_LABELS[result.status] || 'TEKRAR GEREKİYOR'}
                          </span>
                        </td>
                      </tr>
                    );
                  })}

                  {!isLoading && !errorMessage && results.length === 0 && (
                    <tr>
                      <td colSpan="4" className="p-10 text-center text-slate-500">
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
    </div>
  );
};

export default ExamResults;
