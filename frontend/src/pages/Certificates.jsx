import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Award, Download, FileBadge2, Loader2, RefreshCw } from 'lucide-react';
import StudentSidebar from '../components/StudentSidebar';
import { api } from '../services/api';

const formatDate = (value) => {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? '—'
    : new Intl.DateTimeFormat('tr-TR', { day: '2-digit', month: '2-digit', year: 'numeric' }).format(date);
};

const Certificates = () => {
  const [certificates, setCertificates] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [downloadingId, setDownloadingId] = useState(null);

  const fetchCertificates = useCallback(async (signal) => {
    setIsLoading(true);
    setError('');
    try {
      const response = await api.get('education/student/certificates/', { signal });
      setCertificates(Array.isArray(response.data) ? response.data : []);
    } catch (requestError) {
      if (requestError.code !== 'ERR_CANCELED') {
        setError(requestError.response?.data?.error || 'Sertifikalar yüklenemedi. Lütfen tekrar deneyin.');
      }
    } finally {
      if (!signal?.aborted) setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchCertificates(controller.signal);
    return () => controller.abort();
  }, [fetchCertificates]);

  const downloadCertificate = async (certificate) => {
    setDownloadingId(certificate.id);
    setError('');
    try {
      const response = await api.get(certificate.download_url, { responseType: 'blob' });
      const objectUrl = window.URL.createObjectURL(response.data);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = `TOMER_${certificate.level}_Sertifika.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(objectUrl);
    } catch (requestError) {
      setError(requestError.response?.data?.error || 'Sertifika indirilemedi. Lütfen tekrar deneyin.');
    } finally {
      setDownloadingId(null);
    }
  };

  return (
    <div className="flex min-h-[85vh] w-full flex-col overflow-hidden rounded-2xl border border-slate-200 shadow-2xl md:flex-row">
      <StudentSidebar />
      <main className="flex-grow overflow-auto bg-slate-50 p-6 md:p-10">
        <div className="mx-auto max-w-5xl space-y-8">
          <div className="flex items-center gap-4 rounded-2xl border border-slate-100 bg-white p-6 shadow-sm">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-indigo-50">
              <Award className="h-6 w-6 text-indigo-600" />
            </div>
            <div>
              <h1 className="text-3xl font-bold text-slate-800">Sertifikalarım</h1>
              <p className="mt-1 text-slate-500">Eğitmenleriniz tarafından yüklenen resmi kur sertifikalarını güvenle indirebilirsiniz.</p>
            </div>
          </div>

          {error && (
            <div className="flex items-center justify-between gap-4 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-rose-700">
              <div className="flex items-center gap-2 text-sm font-bold"><AlertCircle className="h-5 w-5 shrink-0" />{error}</div>
              <button type="button" onClick={() => fetchCertificates()} className="flex shrink-0 items-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-sm font-bold text-white">
                <RefreshCw className="h-4 w-4" /> Tekrar Dene
              </button>
            </div>
          )}

          {isLoading ? (
            <div className="flex flex-col items-center justify-center py-20 text-indigo-600">
              <Loader2 className="mb-4 h-10 w-10 animate-spin" />
              <p className="font-semibold">Sertifikalar yükleniyor...</p>
            </div>
          ) : certificates.length === 0 ? (
            <div className="flex flex-col items-center rounded-3xl border border-dashed border-slate-300 bg-white px-6 py-16 text-center">
              <FileBadge2 className="mb-4 h-14 w-14 text-slate-300" />
              <h2 className="text-xl font-bold text-slate-700">Henüz sertifikanız bulunmuyor</h2>
              <p className="mt-2 max-w-md text-sm text-slate-500">Eğitmeniniz bir kur sertifikası yüklediğinde yalnızca yüklenen seviye burada görünecek.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-8 md:grid-cols-2 lg:grid-cols-3">
              {certificates.map((certificate) => (
                <article key={certificate.id} className="flex flex-col items-center rounded-3xl border border-emerald-100 bg-white p-8 text-center shadow-sm transition duration-300 hover:-translate-y-1 hover:shadow-xl">
                  <div className="relative mb-6 flex h-24 w-24 items-center justify-center rounded-full bg-emerald-50 text-emerald-500">
                    <Award className="h-12 w-12" />
                    <span className="absolute -bottom-1 -right-1 flex h-8 w-8 items-center justify-center rounded-full bg-white shadow-sm">
                      <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500 text-xs font-bold text-white">✓</span>
                    </span>
                  </div>
                  <div className="mb-3 rounded-full bg-indigo-50 px-4 py-1 text-sm font-black text-indigo-700">{certificate.level} Kuru</div>
                  <h2 className="mb-2 text-xl font-extrabold text-slate-800">{certificate.level} Başarı Sertifikası</h2>
                  <p className="text-sm font-semibold text-emerald-600">Yüklenme Tarihi: {formatDate(certificate.created_at)}</p>
                  <p className="mb-8 mt-2 text-xs font-medium text-slate-400">Eğitmen: {certificate.instructor_name}</p>
                  <button type="button" onClick={() => downloadCertificate(certificate)} disabled={downloadingId === certificate.id} className="mt-auto flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-500 px-4 py-3.5 text-sm font-bold text-white shadow-md transition hover:bg-emerald-600 disabled:cursor-not-allowed disabled:opacity-60">
                    {downloadingId === certificate.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                    {downloadingId === certificate.id ? 'İndiriliyor...' : 'PDF Olarak İndir'}
                  </button>
                </article>
              ))}
            </div>
          )}
        </div>
      </main>
    </div>
  );
};

export default Certificates;
