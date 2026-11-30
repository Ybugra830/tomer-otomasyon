import { useState, useEffect, useCallback } from 'react';
import AdminSidebar from './AdminSidebar';
import {
  Megaphone,
  Send,
  Trash2,
  Loader2,
  CheckCircle2,
  AlertCircle,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import {
  createAdminAnnouncement,
  deleteAdminAnnouncement,
  getAdminAnnouncements,
} from '../../services/AdminApi';
import { extractPaginatedData } from '../../utils/pagination';

const TARGET_BADGE_MAP = {
  ALL: 'bg-slate-100 text-slate-700',
  STUDENT: 'bg-blue-100 text-blue-700',
  INSTRUCTOR: 'bg-indigo-100 text-indigo-700',
};

const SystemAnnouncements = () => {
  const [formData, setFormData] = useState({
    title: '',
    content: '',
    priority: 'normal',
    target_role: 'ALL',
  });
  const [announcements, setAnnouncements] = useState([]);
  const [page, setPage] = useState(1);
  const [pagination, setPagination] = useState({ count: 0, next: null, previous: null });
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [feedback, setFeedback] = useState({ text: '', type: '' });

  const showFeedback = (text, type = 'success') => {
    setFeedback({ text, type });
    setTimeout(() => setFeedback({ text: '', type: '' }), 4500);
  };

  const fetchAnnouncements = useCallback(async () => {
    setLoading(true);
    try {
      const rawData = await getAdminAnnouncements({ page });
      const { items, count, next, previous } = extractPaginatedData(rawData);
      setAnnouncements(items);
      setPagination({ count, next, previous });
    } catch (error) {
      console.error('Sistem duyuruları yüklenemedi:', error);
      showFeedback('Duyurular yüklenirken bir hata oluştu.', 'error');
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    fetchAnnouncements();
  }, [fetchAnnouncements]);

  const handleChange = (event) => {
    const { name, value } = event.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!formData.title.trim() || !formData.content.trim()) {
      showFeedback('Lütfen duyuru başlığı ve mesaj alanlarını doldurun.', 'error');
      return;
    }

    setSubmitting(true);
    try {
      await createAdminAnnouncement({
        title: formData.title.trim(),
        content: formData.content.trim(),
        priority: formData.priority,
        target_role: formData.target_role,
      });
      setFormData({ title: '', content: '', priority: 'normal', target_role: 'ALL' });
      showFeedback('Sistem duyurusu başarıyla yayınlandı.', 'success');
      if (page !== 1) {
        setPage(1);
      } else {
        await fetchAnnouncements();
      }
    } catch (error) {
      const errMsg =
        error.response?.data?.error ||
        error.response?.data?.detail ||
        'Duyuru yayınlanırken bir hata oluştu.';
      showFeedback(errMsg, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (id) => {
    setDeletingId(id);
    try {
      await deleteAdminAnnouncement(id);
      showFeedback('Duyuru kalıcı olarak silindi.', 'success');
      await fetchAnnouncements();
    } catch (error) {
      showFeedback(error.response?.data?.error || 'Duyuru silinirken bir hata oluştu.', 'error');
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="w-full flex flex-col md:flex-row min-h-[85vh] rounded-2xl overflow-hidden shadow-2xl border border-slate-200 relative z-10">
      <AdminSidebar />
      <main className="flex-1 bg-slate-50 p-6 md:p-10 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-8">
          <div>
            <h1 className="text-3xl font-black text-slate-900 tracking-tight">Sistem Duyuruları</h1>
            <p className="text-slate-500 mt-2 text-sm">
              Sistem genelindeki duyuruları yayınlayın, hedef kitleyi belirleyin ve geçmiş duyuruları yönetin.
            </p>
          </div>

          {feedback.text && (
            <div
              className={`p-4 rounded-xl flex items-center gap-3 font-bold text-sm border ${
                feedback.type === 'success'
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-rose-50 text-rose-700 border-rose-200'
              }`}
            >
              {feedback.type === 'success' ? (
                <CheckCircle2 className="w-5 h-5 shrink-0" />
              ) : (
                <AlertCircle className="w-5 h-5 shrink-0" />
              )}
              {feedback.text}
            </div>
          )}

          <div className="bg-white rounded-xl shadow-sm border border-slate-200 overflow-hidden">
            <div className="p-6 border-b border-slate-100 bg-slate-50/50 flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-blue-100 flex items-center justify-center">
                <Megaphone className="w-5 h-5 text-blue-600" />
              </div>
              <h2 className="text-lg font-bold text-slate-800">Yeni Sistem Duyurusu Yayınla</h2>
            </div>

            <form onSubmit={handleSubmit} className="p-6 space-y-5">
              <div>
                <label className="block text-sm font-bold text-slate-700 mb-2">Duyuru Başlığı</label>
                <input
                  type="text"
                  name="title"
                  value={formData.title}
                  onChange={handleChange}
                  required
                  placeholder="Duyuru başlığını giriniz..."
                  className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none transition-all text-slate-800"
                />
              </div>

              <div>
                <label className="block text-sm font-bold text-slate-700 mb-2">Mesaj</label>
                <textarea
                  rows="4"
                  name="content"
                  value={formData.content}
                  onChange={handleChange}
                  required
                  placeholder="Duyuru detaylarını buraya yazınız..."
                  className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none transition-all text-slate-800 resize-none"
                ></textarea>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div>
                  <label className="block text-sm font-bold text-slate-700 mb-2">Öncelik</label>
                  <select
                    name="priority"
                    value={formData.priority}
                    onChange={handleChange}
                    className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none transition-all text-slate-800 bg-white"
                  >
                    <option value="normal">Normal</option>
                    <option value="urgent">Acil / Kırmızı</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-bold text-slate-700 mb-2">Hedef Kitle</label>
                  <select
                    name="target_role"
                    value={formData.target_role}
                    onChange={handleChange}
                    className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none transition-all text-slate-800 bg-white"
                  >
                    <option value="ALL">Tüm Sistem</option>
                    <option value="STUDENT">Sadece Öğrenciler</option>
                    <option value="INSTRUCTOR">Sadece Eğitmenler</option>
                  </select>
                </div>
              </div>

              <div className="pt-4 flex justify-end">
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-6 py-3 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-bold rounded-xl shadow-[0_4px_14px_0_rgba(37,99,235,0.39)] hover:shadow-[0_6px_20px_rgba(37,99,235,0.23)] hover:-translate-y-0.5 transition-all flex items-center gap-2"
                >
                  {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                  {submitting ? 'Yayınlanıyor...' : 'Yayınla'}
                </button>
              </div>
            </form>
          </div>

          <div className="bg-white rounded-xl shadow-sm border border-slate-200 overflow-hidden">
            <div className="p-6 border-b border-slate-100 bg-slate-50/50 flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-800">Yayınlanan Sistem Duyuruları</h2>
              <span className="text-xs font-semibold text-slate-500">Toplam {pagination.count} duyuru</span>
            </div>
            <div className="overflow-x-auto">
              {loading ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="w-6 h-6 text-blue-600 animate-spin" />
                  <span className="ml-2 text-slate-500 text-sm font-medium">Duyurular yükleniyor...</span>
                </div>
              ) : (
                <table className="w-full text-left text-sm">
                  <thead className="bg-white text-slate-500 font-semibold border-b border-slate-200">
                    <tr>
                      <th className="px-6 py-4">Tarih</th>
                      <th className="px-6 py-4">Başlık & İçerik</th>
                      <th className="px-6 py-4">Öncelik</th>
                      <th className="px-6 py-4">Hedef</th>
                      <th className="px-6 py-4 text-right">İşlem</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {announcements.length > 0 ? (
                      announcements.map((item) => (
                        <tr key={item.id} className="hover:bg-slate-50 transition-colors">
                          <td className="px-6 py-4 text-slate-600 whitespace-nowrap">
                            {item.created_at_formatted || item.created_at}
                          </td>
                          <td className="px-6 py-4">
                            <div className="font-semibold text-slate-800">{item.title}</div>
                            <p className="text-xs text-slate-500 mt-1 line-clamp-2">{item.content}</p>
                          </td>
                          <td className="px-6 py-4">
                            <span
                              className={`px-2.5 py-1 rounded-md text-xs font-bold ${
                                item.priority === 'urgent'
                                  ? 'bg-rose-100 text-rose-700'
                                  : 'bg-slate-100 text-slate-600'
                              }`}
                            >
                              {item.priority_display || (item.priority === 'urgent' ? 'Acil' : 'Normal')}
                            </span>
                          </td>
                          <td className="px-6 py-4">
                            <span
                              className={`px-2.5 py-1 rounded-md text-xs font-bold ${
                                TARGET_BADGE_MAP[item.target_role] || 'bg-slate-100 text-slate-700'
                              }`}
                            >
                              {item.target_role_display || item.target_role}
                            </span>
                          </td>
                          <td className="px-6 py-4 text-right">
                            <button
                              type="button"
                              onClick={() => handleDelete(item.id)}
                              disabled={deletingId === item.id}
                              title="Duyuruyu Sil"
                              className="p-2 text-rose-500 hover:bg-rose-50 rounded-lg transition-colors disabled:opacity-40"
                            >
                              {deletingId === item.id ? (
                                <Loader2 className="w-4 h-4 animate-spin" />
                              ) : (
                                <Trash2 className="w-4 h-4" />
                              )}
                            </button>
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan="5" className="px-6 py-12 text-center text-slate-500 font-medium">
                          Henüz yayınlanmış sistem duyurusu bulunmamaktadır.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              )}
            </div>

            {(pagination.previous || pagination.next) && (
              <div className="px-6 py-4 border-t border-slate-100 bg-slate-50/50 flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500">Sayfa {page}</span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    disabled={!pagination.previous}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-bold text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                  >
                    <ChevronLeft className="w-4 h-4" />
                    Önceki
                  </button>
                  <button
                    type="button"
                    onClick={() => setPage((p) => p + 1)}
                    disabled={!pagination.next}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-bold text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                  >
                    Sonraki
                    <ChevronRight className="w-4 h-4" />
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
};

export default SystemAnnouncements;
