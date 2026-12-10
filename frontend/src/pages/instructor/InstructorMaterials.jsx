import { useState, useEffect, useRef } from 'react';
import InstructorSidebar from './InstructorSidebar';
import {
  UploadCloud,
  FileText,
  Send,
  Headphones,
  PlayCircle,
  Link2,
  Trash2,
  GraduationCap,
  CheckCircle2,
  Clock,
  Info,
} from 'lucide-react';
import { api } from '../../services/api';
import Toast from '../../components/common/Toast';
import { openAuthenticatedFile } from '../../utils/fileDownload';

const MATERIAL_TYPE_OPTIONS = [
  { value: 'Ders Notları (PDF)', label: 'PDF Dokümanı (.pdf)' },
  { value: 'Dinleme Materyalleri', label: 'Ses Dosyası (.mp3 / .wav)' },
  { value: 'Video Dersleri', label: 'Video (.mp4 / .webm)' },
];

const CEFR_LEVEL_OPTIONS = [
  { value: 'A1', label: 'A1 - Başlangıç' },
  { value: 'A2', label: 'A2 - Temel' },
  { value: 'B1', label: 'B1 - Orta' },
  { value: 'B2', label: 'B2 - Orta Üstü' },
  { value: 'C1', label: 'C1 - İleri' },
  { value: 'C2', label: 'C2 - Uzman' },
];

const ACCEPTED_MATERIAL_EXTENSIONS = '.pdf,.mp3,.wav,.ogg,.m4a,.mp4,.webm';

const InstructorMaterials = () => {
  const fileInputRef = useRef(null);

  // Form State'leri (yalnızca Sınıf/Kur Ders Materyali)
  const [title, setTitle] = useState('');
  const [materialType, setMaterialType] = useState('Ders Notları (PDF)');
  const [targetLevel, setTargetLevel] = useState('B1');
  const [file, setFile] = useState(null);
  const [fileName, setFileName] = useState('');

  // Arşiv State'i
  const [archive, setArchive] = useState([]);

  // UI State'leri
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [deletingArchiveId, setDeletingArchiveId] = useState(null);
  const [toastMessage, setToastMessage] = useState('');
  const [toastType, setToastType] = useState('success');

  const fetchArchive = async () => {
    try {
      const res = await api.get('education/instructor/archive/');
      setArchive(Array.isArray(res.data) ? res.data : []);
    } catch (err) {
      console.error('Arşiv çekilemedi:', err);
    }
  };

  useEffect(() => {
    fetchArchive();
  }, []);

  const showToast = (msg, type = 'success') => {
    setToastMessage(msg);
    setToastType(type);
    window.setTimeout(() => setToastMessage(''), 4000);
  };

  const handleFileChange = (e) => {
    const selectedFile = e.target.files?.[0];
    if (selectedFile) {
      setFile(selectedFile);
      setFileName(selectedFile.name);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!title.trim()) return showToast('Materyal adı zorunludur.', 'error');
    if (!file) return showToast('Dosya yüklemek zorunludur.', 'error');

    setIsSubmitting(true);
    const formData = new FormData();
    formData.append('title', title.trim());
    formData.append('type', materialType);
    formData.append('target', 'all_class');
    formData.append('level', targetLevel);
    formData.append('file', file);

    try {
      const res = await api.post('education/instructor/upload/', formData);
      showToast(res.data?.message || 'Materyal başarıyla gönderildi!', 'success');

      // Formu tamamen sıfırla
      setTitle('');
      setMaterialType('Ders Notları (PDF)');
      setTargetLevel('B1');
      setFile(null);
      setFileName('');
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }

      fetchArchive();
    } catch (err) {
      showToast(err.response?.data?.error || err.message || 'Bir hata oluştu.', 'error');
      console.error('Detaylı Hata:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDeleteArchiveItem = async (item) => {
    const confirmed = window.confirm(
      `"${item.title}" kaydını arşivden kalıcı olarak silmek istediğinize emin misiniz?`,
    );
    if (!confirmed) return;

    const isTask = item.kind === 'task' || String(item.id || '').startsWith('task_');
    const numericId = item.raw_id || String(item.id || '').replace(/^(mat_|task_)/, '');
    const endpoint = isTask
      ? `education/instructor/tasks/${numericId}/`
      : `education/instructor/materials/${numericId}/`;

    setDeletingArchiveId(item.id);
    try {
      await api.delete(endpoint);
      showToast(isTask ? 'Görev kalıcı olarak silindi.' : 'Materyal kalıcı olarak silindi.', 'success');
      fetchArchive();
    } catch (err) {
      showToast(err.response?.data?.error || 'Kayıt silinirken bir hata oluştu.', 'error');
    } finally {
      setDeletingArchiveId(null);
    }
  };

  const getTypeInfo = (type) => {
    const t = (type || '').toLowerCase();
    if (t.includes('audio') || t.includes('mp3') || t.includes('wav') || t.includes('ses') || t.includes('dinleme')) {
      return { bg: 'bg-purple-100', text: 'text-purple-600', label: 'SES', icon: <Headphones className="w-4 h-4" /> };
    }
    if (t.includes('video') || t.includes('mp4') || t.includes('webm')) {
      return { bg: 'bg-blue-100', text: 'text-blue-600', label: 'VİDEO', icon: <PlayCircle className="w-4 h-4" /> };
    }
    if (t.includes('link') || t.includes('bağlantı')) {
      return { bg: 'bg-teal-100', text: 'text-teal-600', label: 'LINK', icon: <Link2 className="w-4 h-4" /> };
    }
    return { bg: 'bg-red-100', text: 'text-red-600', label: 'PDF', icon: <FileText className="w-4 h-4" /> };
  };

  return (
    <div className="w-full min-h-[85vh] flex flex-col md:flex-row rounded-2xl overflow-hidden shadow-2xl border border-slate-200 bg-slate-50 relative">
      <InstructorSidebar />

      <Toast
        message={toastMessage}
        type={toastType}
        variant="floating"
        tone="soft"
        onClose={() => setToastMessage('')}
      />

      <main className="flex-1 min-w-0 bg-slate-50 px-6 py-8 md:px-10 md:py-10 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-8">

          <div className="bg-white rounded-2xl p-6 shadow-sm border border-slate-200/80 flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-indigo-50 flex items-center justify-center shrink-0">
              <UploadCloud className="w-6 h-6 text-indigo-600" />
            </div>
            <div className="min-w-0">
              <h1 className="text-2xl md:text-3xl font-black text-slate-900 tracking-tight leading-tight">
                Sınıf / Kur Ders Materyali Gönder
              </h1>
              <p className="text-slate-500 mt-1 text-sm leading-relaxed">
                Branşınızdaki öğrencilere hedef kur seviyesine göre PDF dokümanı, ses dosyası veya video yükleyin.
              </p>
            </div>
          </div>

          <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
            <div className="p-6 border-b border-slate-100 bg-slate-50/60 flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-indigo-100 flex items-center justify-center shrink-0">
                <FileText className="w-5 h-5 text-indigo-600" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-slate-800">Yeni Sınıf/Kur Ders Materyali</h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Seçilen kur ve üzerindeki kesinleşmiş seviyeye sahip branş öğrencileriniz materyale erişebilir.
                </p>
              </div>
            </div>

            <form className="p-6 space-y-6" onSubmit={handleSubmit}>
              <div>
                <label htmlFor="material-title" className="block text-sm font-bold text-slate-700 mb-2">
                  Materyal Adı
                </label>
                <input
                  id="material-title"
                  type="text"
                  placeholder="Örn: B1 Hafta 2 Okuma Parçası"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-indigo-500 outline-none transition-all text-slate-800"
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <label htmlFor="material-type" className="block text-sm font-bold text-slate-700 mb-2">
                    Materyal Türü
                  </label>
                  <select
                    id="material-type"
                    value={materialType}
                    onChange={(e) => setMaterialType(e.target.value)}
                    className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-indigo-500 outline-none transition-all text-slate-800 bg-white"
                  >
                    {MATERIAL_TYPE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="material-level" className="block text-sm font-bold text-slate-700 mb-2">
                    Hedef Kur Seviyesi (A1–C2)
                  </label>
                  <select
                    id="material-level"
                    value={targetLevel}
                    onChange={(e) => setTargetLevel(e.target.value)}
                    className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-indigo-500 outline-none transition-all text-slate-800 bg-white"
                  >
                    {CEFR_LEVEL_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-sm font-bold text-slate-700 mb-2">Dosya Yükle</label>
                <label className="w-full border-2 border-dashed border-slate-300 rounded-xl p-10 flex flex-col items-center justify-center text-center hover:bg-indigo-50 hover:border-indigo-400 transition-all cursor-pointer group bg-slate-50/50">
                  <input
                    ref={fileInputRef}
                    type="file"
                    className="hidden"
                    accept={ACCEPTED_MATERIAL_EXTENSIONS}
                    onChange={handleFileChange}
                  />
                  <div className="w-14 h-14 bg-white shadow-sm rounded-full flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
                    <UploadCloud className="w-6 h-6 text-indigo-600" />
                  </div>
                  {fileName ? (
                    <h4 className="text-sm font-bold text-indigo-700 mb-1">Seçilen dosya: {fileName}</h4>
                  ) : (
                    <>
                      <h4 className="text-sm font-bold text-slate-700 mb-1">Tıklayın veya sürükleyip bırakın</h4>
                      <p className="text-xs text-slate-500">
                        Desteklenen formatlar: .pdf, .mp3, .wav, .ogg, .m4a, .mp4, .webm (Maks. 50 MB)
                      </p>
                    </>
                  )}
                </label>
              </div>

              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-2">
                <p className="text-xs text-slate-500 flex items-center gap-1.5">
                  <Info className="w-4 h-4 text-indigo-500 shrink-0" />
                  Bireysel öğrenciye özel ödev/görev atamak için <strong>Öğrencilerim</strong> sayfasındaki <strong>Görev</strong> butonunu kullanabilirsiniz.
                </p>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-8 py-3.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-xl shadow-[0_4px_14px_0_rgba(79,70,229,0.39)] hover:shadow-[0_6px_20px_rgba(79,70,229,0.23)] hover:-translate-y-0.5 transition-all flex items-center justify-center gap-2 disabled:opacity-50 disabled:hover:translate-y-0 shrink-0"
                >
                  <Send className="w-5 h-5" />
                  {isSubmitting ? 'Gönderiliyor...' : 'Materyali Gönder'}
                </button>
              </div>
            </form>
          </div>

          {/* Gönderilen Materyal ve Görevler Arşivi */}
          <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
            <div className="p-6 border-b border-slate-100 bg-slate-50/60 flex items-center justify-between gap-4">
              <h2 className="text-lg font-bold text-slate-800">Gönderilen Materyal ve Görevler Arşivi</h2>
              <span className="text-xs font-bold text-slate-500 bg-white border border-slate-200 px-3 py-1 rounded-full">
                {archive.length} kayıt
              </span>
            </div>
            <div className="p-6 space-y-3">
              {archive.length === 0 ? (
                <p className="text-center text-slate-400 py-8 font-medium">Henüz gönderilmiş materyal bulunmuyor.</p>
              ) : (
                archive.map((item) => {
                  const info = getTypeInfo(item.type);
                  const isTask = item.kind === 'task';
                  return (
                    <div
                      key={item.id}
                      className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-4 border border-slate-100 rounded-xl hover:shadow-md transition-shadow bg-white"
                    >
                      <div className="flex items-center gap-4 min-w-0">
                        <div className={`w-10 h-10 rounded-lg ${info.bg} flex items-center justify-center shrink-0`}>
                          <span className={`${info.text}`}>{info.icon}</span>
                        </div>
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <h4 className="font-bold text-slate-800 truncate">{item.title}</h4>
                            {!isTask && item.level && (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-bold bg-indigo-50 text-indigo-700 border border-indigo-100">
                                <GraduationCap className="w-3 h-3" />
                                {item.level} Kuru
                              </span>
                            )}
                            {isTask && (
                              <span
                                className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-bold border ${
                                  item.is_completed
                                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                                    : 'bg-amber-50 text-amber-700 border-amber-200'
                                }`}
                              >
                                {item.is_completed ? (
                                  <>
                                    <CheckCircle2 className="w-3 h-3" />
                                    Tamamlandı
                                  </>
                                ) : (
                                  <>
                                    <Clock className="w-3 h-3" />
                                    Bekliyor
                                  </>
                                )}
                              </span>
                            )}
                          </div>
                          <p className="text-xs text-slate-500 mt-0.5">
                            <span className="font-semibold text-slate-600">{item.target}</span>
                            {item.target_language && item.target === 'Tüm Sınıf' && (
                              <span className="ml-1 text-indigo-500">({item.target_language})</span>
                            )}
                            <span className="mx-1.5">•</span>
                            {item.date}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3 shrink-0 self-end sm:self-center">
                        {(item.download_url || item.file_url) && (
                          <button
                            type="button"
                            onClick={async () => {
                              try {
                                await openAuthenticatedFile(item.download_url || item.file_url, item.title);
                              } catch (err) {
                                showToast(err.response?.data?.error || 'Dosya açılamadı.', 'error');
                              }
                            }}
                            className="text-sm font-semibold text-indigo-600 hover:text-indigo-800 whitespace-nowrap"
                          >
                            İncele
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => handleDeleteArchiveItem(item)}
                          disabled={deletingArchiveId === item.id}
                          title="Kaydı Sil"
                          aria-label={`${item.title} kaydını sil`}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-rose-600 hover:bg-rose-50 border border-rose-200/80 rounded-lg transition-colors disabled:opacity-40"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          Sil
                        </button>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>

        </div>
      </main>
    </div>
  );
};

export default InstructorMaterials;
