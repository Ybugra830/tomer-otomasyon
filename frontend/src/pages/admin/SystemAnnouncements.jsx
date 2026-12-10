import { useState, useEffect, useCallback } from 'react';
import AdminSidebar from './AdminSidebar';
import {
  Megaphone,
  Send,
  Trash2,
  Loader2,
} from 'lucide-react';
import {
  createAdminAnnouncement,
  deleteAdminAnnouncement,
  getAdminAnnouncements,
} from '../../services/AdminApi';
import Toast from '../../components/common/Toast';
import Pagination from '../../components/common/Pagination';
import { extractPaginatedData } from '../../utils/pagination';

const TARGET_BADGE_MAP = {
  ALL: 'bg-slate-100 text-slate-700',
  STUDENT: 'bg-blue-100 text-blue-700',
  INSTRUCTOR: 'bg-indigo-100 text-indigo-700',
};

const INITIAL_FORM_STATE = {
  title: '',
  content: '',
  target_role: 'ALL',
};

const SystemAnnouncements = () => {
  const [formData, setFormData] = useState(INITIAL_FORM_STATE);
  const [announcements, setAnnouncements] = useState([]);
  const [page, setPage] = useState(1);
  const [pagination, setPagination] = useState({ count: 0, next: null, previous: null });
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [feedback, setFeedback] = useState({ text: '', type: '' });

  const showFeedback = (text, type = 'success') => {
    setFeedback({ text, type });
    window.setTimeout(() => setFeedback({ text: '', type: '' }), 4500);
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
        priority: 'normal',
        target_role: formData.target_role,
      });
      setFormData(INITIAL_FORM_STATE);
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

  const handleDelete = async (item) => {
    const confirmed = window.confirm(
      `"${item.title}" duyurusunu kalıcı olarak silmek istediğinize emin misiniz?`,
    );
    if (!confirmed) return;

    setDeletingId(item.id);
    try {
      await deleteAdminAnnouncement(item.id);
      showFeedback('Duyuru kalıcı olarak silindi.', 'success');
      if (announcements.length === 1 && page > 1) {
        setPage((prev) => prev - 1);
      } else {
        await fetchAnnouncements();
      }
    } catch (error) {
      showFeedback(error.response?.data?.error || 'Duyuru silinirken bir hata oluştu.', 'error');
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="w-full min-h-[85vh] flex flex-col md:flex-row rounded-2xl overflow-hidden shadow-2xl border border-slate-200 bg-slate-50 relative">
      <AdminSidebar />
      <main className="flex-1 min-w-0 bg-slate-50 px-6 py-8 md:px-10 md:py-10 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-8">
          <div className="bg-white rounded-2xl p-6 shadow-sm border border-slate-200/80 flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-blue-50 flex items-center justify-center shrink-0">
              <Megaphone className="w-6 h-6 text-blue-600" />
            </div>
            <div className="min-w-0">
              <h1 className="text-2xl md:text-3xl font-black text-slate-900 tracking-tight leading-tight">
                Sistem Duyuruları
              </h1>
              <p className="text-slate-500 mt-1 text-sm leading-relaxed">
                Sistem genelindeki duyuruları hedef kitleye göre yayınlayın ve geçmiş duyuruları yönetin.
              </p>
            </div>
          </div>

          <Toast
            message={feedback.text}
            type={feedback.type || 'success'}
            variant="inline"
            onClose={() => setFeedback({ text: '', type: '' })}
          />

          <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
            <div className="p-6 border-b border-slate-100 bg-slate-50/60 flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-blue-100 flex items-center justify-center shrink-0">
                <Megaphone className="w-5 h-5 text-blue-600" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-slate-800">Yeni Sistem Duyurusu Yayınla</h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Duyurunuz seçtiğiniz hedef kitlenin duyurular panelinde anında görünür.
                </p>
              </div>
            </div>

            <form onSubmit={handleSubmit} className="p-6 space-y-5">
              <div>
                <label htmlFor="announcement-title" className="block text-sm font-bold text-slate-700 mb-2">
                  Duyuru Başlığı
                </label>
                <input
                  id="announcement-title"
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
                <label htmlFor="announcement-content" className="block text-sm font-bold text-slate-700 mb-2">
                  Mesaj
                </label>
                <textarea
                  id="announcement-content"
                  rows="4"
                  name="content"
                  value={formData.content}
                  onChange={handleChange}
                  required
                  placeholder="Duyuru detaylarını buraya yazınız..."
                  className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none transition-all text-slate-800 resize-none"
                ></textarea>
              </div>

              <div>
                <label htmlFor="announcement-target" className="block text-sm font-bold text-slate-700 mb-2">
                  Hedef Kitle
                </label>
                <select
                  id="announcement-target"
                  name="target_role"
                  value={formData.target_role}
                  onChange={handleChange}
                  className="w-full md:max-w-md px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none transition-all text-slate-800 bg-white"
                >
                  <option value="ALL">Tüm Sistem</option>
                  <option value="STUDENT">Sadece Öğrenciler</option>
                  <option value="INSTRUCTOR">Sadece Eğitmenler</option>
                </select>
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

          <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
            <div className="p-6 border-b border-slate-100 bg-slate-50/60 flex items-center justify-between gap-4">
              <h2 className="text-lg font-bold text-slate-800">Yayınlanan Sistem Duyuruları</h2>
              <span className="text-xs font-bold text-slate-500 bg-white border border-slate-200 px-3 py-1 rounded-full">
                Toplam {pagination.count} duyuru
              </span>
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
                      <th className="px-6 py-4">Başlık &amp; İçerik</th>
                      <th className="px-6 py-4">Hedef Kitle</th>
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
                          <td className="px-6 py-4 whitespace-nowrap">
                            <span
                              className={`px-2.5 py-1 rounded-md text-xs font-bold ${
                                TARGET_BADGE_MAP[item.target_role] || 'bg-slate-100 text-slate-700'
                              }`}
                            >
                              {item.target_role_display || item.target_role}
                            </span>
                          </td>
                          <td className="px-6 py-4 text-right whitespace-nowrap">
                            <button
                              type="button"
                              onClick={() => handleDelete(item)}
                              disabled={deletingId === item.id}
                              title="Duyuruyu Sil"
                              aria-label={`${item.title} duyurusunu sil`}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-rose-600 hover:bg-rose-50 border border-rose-200/80 rounded-lg transition-colors disabled:opacity-40"
                            >
                              {deletingId === item.id ? (
                                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                              ) : (
                                <Trash2 className="w-3.5 h-3.5" />
                              )}
                              Sil
                            </button>
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan="4" className="px-6 py-12 text-center text-slate-500 font-medium">
                          Henüz yayınlanmış sistem duyurusu bulunmamaktadır.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              )}
            </div>

            <Pagination
              page={page}
              hasPrevious={Boolean(pagination.previous)}
              hasNext={Boolean(pagination.next)}
              onPageChange={setPage}
            />
          </div>
        </div>
      </main>
    </div>
  );
};

export default SystemAnnouncements;
