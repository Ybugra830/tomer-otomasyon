import { useState, useEffect } from 'react';
import InstructorSidebar from './InstructorSidebar';
import Toast from '../../components/common/Toast';
import { Megaphone, Clock, PlusCircle, Trash2 } from 'lucide-react';
import { api } from '../../services/api';

const InstructorAnnouncements = () => {
  const [announcements, setAnnouncements] = useState([]);
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [deletingId, setDeletingId] = useState(null);
  const [statusMessage, setStatusMessage] = useState({ text: '', type: '' });

  const fetchAnnouncements = async () => {
    try {
      const res = await api.get('communications/instructor/announcements/');
      setAnnouncements(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    fetchAnnouncements();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!title || !content) {
      setStatusMessage({ text: 'Lütfen başlık ve içerik alanlarını doldurun.', type: 'error' });
      return;
    }

    try {
      await api.post('communications/instructor/announcements/', { title, content });

      setStatusMessage({ text: 'Duyuru başarıyla oluşturuldu!', type: 'success' });
      setTitle('');
      setContent('');
      fetchAnnouncements(); // Optimistic/fetch update

      setTimeout(() => setStatusMessage({ text: '', type: '' }), 5000);
    } catch (err) {
      setStatusMessage({ text: 'Duyuru oluşturulurken bir hata oluştu.', type: 'error' });
      console.error(err);
    }
  };

  const handleDeleteAnnouncement = async (ann) => {
    const confirmed = window.confirm(`"${ann.title}" duyurusunu silmek istediğinize emin misiniz?`);
    if (!confirmed) return;

    setDeletingId(ann.id);
    try {
      await api.delete(`communications/instructor/announcements/${ann.id}/`);
      setStatusMessage({ text: 'Duyuru başarıyla silindi.', type: 'success' });
      fetchAnnouncements();
      setTimeout(() => setStatusMessage({ text: '', type: '' }), 4000);
    } catch (err) {
      setStatusMessage({
        text: err.response?.data?.error || 'Duyuru silinirken bir hata oluştu.',
        type: 'error',
      });
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="flex min-h-[85vh] bg-slate-50 w-full relative z-10">
      <InstructorSidebar />
      <main className="flex-1 p-8 lg:p-12 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-10">

          <div className="mb-4">
            <h1 className="text-3xl font-black text-slate-900 tracking-tight flex items-center gap-3">
              <Megaphone className="w-8 h-8 text-indigo-600" />
              Duyuru Yönetimi
            </h1>
            <p className="text-slate-500 mt-2 text-sm">Öğrencilerinize anında iletmek istediğiniz bildirimleri buradan ekleyebilir ve geçmiş duyurularınızı görüntüleyebilirsiniz.</p>
          </div>

          <Toast
            message={statusMessage.text}
            type={statusMessage.type || 'success'}
            variant="inline"
            onClose={() => setStatusMessage({ text: '', type: '' })}
          />

          {/* Duyuru Ekleme Formu */}
          <div className="bg-white rounded-3xl shadow-sm border border-slate-200 p-8">
            <div className="flex items-center gap-3 mb-6">
              <div className="w-10 h-10 bg-indigo-50 text-indigo-600 rounded-xl flex items-center justify-center">
                <PlusCircle className="w-5 h-5" />
              </div>
              <h2 className="text-xl font-bold text-slate-800">Yeni Duyuru Ekle</h2>
            </div>

            <form onSubmit={handleSubmit} className="space-y-5">
              <div>
                <label className="block text-sm font-bold text-slate-700 mb-2">Başlık</label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Duyuru Başlığı..."
                  className="w-full bg-slate-50 border-2 border-slate-200 rounded-xl px-4 py-3 outline-none focus:border-indigo-500 focus:bg-white transition-all font-medium text-slate-800"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-bold text-slate-700 mb-2">Duyuru Mesajı</label>
                <textarea
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  placeholder="Öğrencilerinizle paylaşmak istediğiniz mesajı buraya yazın..."
                  className="w-full bg-slate-50 border-2 border-slate-200 rounded-xl px-4 py-3 outline-none focus:border-indigo-500 focus:bg-white transition-all font-medium text-slate-800 min-h-[120px] resize-y"
                  required
                />
              </div>

              <div className="flex justify-end pt-2">
                <button
                  type="submit"
                  className="bg-indigo-600 hover:bg-indigo-700 text-white font-bold py-3.5 px-8 rounded-xl flex items-center gap-2 transition-all shadow-md hover:shadow-lg"
                >
                  <Megaphone className="w-5 h-5" />
                  Öğrencilere Gönder
                </button>
              </div>
            </form>
          </div>

          <div className="pt-4 space-y-6">
            <h2 className="text-2xl font-black text-slate-800 mb-6 border-b-2 border-slate-100 pb-4">Bütün Duyurularım</h2>

            {announcements.length === 0 ? (
              <div className="text-center py-10 bg-white rounded-2xl border-2 border-dashed border-slate-200 text-slate-500 font-medium tracking-wide">
                Henüz hiç duyuru paylaşmadınız.
              </div>
            ) : (
              announcements.map((ann) => (
                <div key={ann.id} className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6 hover:shadow-md transition-all relative overflow-hidden">
                  <div className="absolute top-0 left-0 w-1.5 h-full bg-indigo-500"></div>

                  <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-xl font-bold text-slate-800">{ann.title}</h3>
                      {ann.is_system_wide && (
                        <span className="px-2.5 py-1 bg-blue-50 text-blue-700 border border-blue-200 text-xs font-bold rounded-md">
                          Sistem Duyurusu
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="flex items-center gap-1.5 text-xs font-semibold text-slate-400 bg-slate-50 px-3 py-1.5 rounded-lg border border-slate-100">
                        <Clock className="w-4 h-4" />
                        {ann.created_at}
                      </span>
                      {!ann.is_system_wide && (
                        <button
                          type="button"
                          onClick={() => handleDeleteAnnouncement(ann)}
                          disabled={deletingId === ann.id}
                          title="Duyuruyu Sil"
                          className="p-2 text-rose-500 hover:bg-rose-50 rounded-lg transition-colors disabled:opacity-40"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      )}
                    </div>
                  </div>

                  <p className="text-slate-600 text-sm leading-relaxed whitespace-pre-wrap">
                    {ann.content}
                  </p>
                </div>
              ))
            )}
          </div>

        </div>
      </main>
    </div>
  );
};

export default InstructorAnnouncements;
