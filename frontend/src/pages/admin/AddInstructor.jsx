import { useState, useEffect, useCallback } from 'react';
import {
  Info,
  UserPlus,
  Trash2,
  Users,
  PlusCircle,
  Pencil,
  Power,
  Copy,
  Check,
  X,
  KeyRound,
  Loader2,
  ChevronLeft,
  ChevronRight,
  AlertCircle,
  CheckCircle2,
} from 'lucide-react';
import AdminSidebar from './AdminSidebar';
import {
  createInstructor,
  deleteInstructor,
  getAdminInstructors,
  updateInstructor,
} from '../../services/AdminApi';
import { extractPaginatedData } from '../../utils/pagination';

const DEPARTMENT_OPTIONS = [
  { value: 'turkce', label: 'Türkçe Öğretimi (TÖMER)' },
  { value: 'ingilizce', label: 'İngilizce Hazırlık Koordinatörlüğü' },
  { value: 'almanca', label: 'Almanca Hazırlık Koordinatörlüğü' },
  { value: 'diger', label: 'Diğer' },
];

const AddInstructor = () => {
  const [activeTab, setActiveTab] = useState('list');
  const [instructors, setInstructors] = useState([]);
  const [page, setPage] = useState(1);
  const [pagination, setPagination] = useState({ count: 0, next: null, previous: null });
  const [listLoading, setListLoading] = useState(true);
  const [loading, setLoading] = useState(false);

  // Tek seferlik geçici şifre bilgisi
  const [createdCredentials, setCreatedCredentials] = useState(null);
  const [copiedPassword, setCopiedPassword] = useState(false);

  // Düzenleme modalı state
  const [editingInstructor, setEditingInstructor] = useState(null);
  const [editForm, setEditForm] = useState({
    first_name: '',
    last_name: '',
    email: '',
    sicil_no: '',
    department: 'turkce',
    is_active: true,
  });
  const [editSaving, setEditSaving] = useState(false);

  const [busyInstructorId, setBusyInstructorId] = useState(null);
  const [feedback, setFeedback] = useState({ text: '', type: '' });

  const [formData, setFormData] = useState({
    ad: '',
    soyad: '',
    tc: '',
    email: '',
    sicil: '',
    brans: '',
  });

  const showFeedback = (text, type = 'success') => {
    setFeedback({ text, type });
    setTimeout(() => setFeedback({ text: '', type: '' }), 5000);
  };

  const fetchInstructors = useCallback(async () => {
    setListLoading(true);
    try {
      const rawData = await getAdminInstructors({ page });
      const { items, count, next, previous } = extractPaginatedData(rawData);
      setInstructors(items);
      setPagination({ count, next, previous });
    } catch (error) {
      console.error('Eğitmenler listelenirken hata oluştu:', error);
      showFeedback('Eğitmen listesi yüklenemedi.', 'error');
    } finally {
      setListLoading(false);
    }
  }, [page]);

  useEffect(() => {
    fetchInstructors();
  }, [fetchInstructors]);

  const handleChange = (event) => {
    setFormData((prev) => ({ ...prev, [event.target.name]: event.target.value }));
  };

  const handleCopyTempPassword = async () => {
    if (!createdCredentials?.temporaryPassword) return;
    try {
      await navigator.clipboard.writeText(createdCredentials.temporaryPassword);
      setCopiedPassword(true);
      setTimeout(() => setCopiedPassword(false), 2500);
    } catch {
      showFeedback('Panoya kopyalanamadı; şifreyi manuel kopyalayabilirsiniz.', 'error');
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setLoading(true);
    try {
      const payload = {
        first_name: formData.ad.trim(),
        last_name: formData.soyad.trim(),
        username: formData.tc.trim(),
        email: formData.email.trim(),
        sicil_no: formData.sicil.trim(),
        department: formData.brans,
      };

      const data = await createInstructor(payload);
      setCreatedCredentials({
        fullName: `${payload.first_name} ${payload.last_name}`,
        username: payload.username,
        email: payload.email,
        temporaryPassword: data.temporary_password,
      });
      setCopiedPassword(false);
      setFormData({ ad: '', soyad: '', tc: '', email: '', sicil: '', brans: '' });
      setActiveTab('list');
      showFeedback('Eğitmen başarıyla eklendi. Tek seferlik geçici şifreyi kopyalamayı unutmayın.', 'success');
      if (page !== 1) {
        setPage(1);
      } else {
        await fetchInstructors();
      }
    } catch (error) {
      const errorData = error.response?.data;
      const errMsg =
        errorData?.error ||
        errorData?.detail ||
        (typeof errorData === 'object' ? Object.values(errorData).flat().join(' ') : '') ||
        'Eğitmen eklenirken bir hata oluştu.';
      showFeedback(errMsg, 'error');
    } finally {
      setLoading(false);
    }
  };

  const openEditModal = (instructor) => {
    setEditingInstructor(instructor);
    setEditForm({
      first_name: instructor.first_name || '',
      last_name: instructor.last_name || '',
      email: instructor.email || '',
      sicil_no: instructor.sicil_no || '',
      department: instructor.department || 'turkce',
      is_active: Boolean(instructor.is_active),
    });
  };

  const handleEditSubmit = async (event) => {
    event.preventDefault();
    if (!editingInstructor) return;
    setEditSaving(true);
    try {
      await updateInstructor(editingInstructor.id, {
        first_name: editForm.first_name.trim(),
        last_name: editForm.last_name.trim(),
        email: editForm.email.trim(),
        sicil_no: editForm.sicil_no.trim(),
        department: editForm.department,
        is_active: editForm.is_active,
      });
      showFeedback('Eğitmen bilgileri güncellendi.', 'success');
      setEditingInstructor(null);
      await fetchInstructors();
    } catch (error) {
      const errMsg =
        error.response?.data?.error ||
        error.response?.data?.detail ||
        'Eğitmen güncellenirken bir hata oluştu.';
      showFeedback(errMsg, 'error');
    } finally {
      setEditSaving(false);
    }
  };

  const handleToggleActive = async (instructor) => {
    setBusyInstructorId(instructor.id);
    try {
      if (instructor.is_active) {
        const res = await deleteInstructor(instructor.id, { hard: false });
        showFeedback(res?.message || 'Eğitmen pasife alındı.', 'success');
      } else {
        await updateInstructor(instructor.id, { is_active: true });
        showFeedback('Eğitmen tekrar aktifleştirildi.', 'success');
      }
      await fetchInstructors();
    } catch (error) {
      showFeedback(error.response?.data?.error || 'Durum değiştirilemedi.', 'error');
    } finally {
      setBusyInstructorId(null);
    }
  };

  const handleDelete = async (instructor) => {
    const confirmed = window.confirm(
      `${instructor.full_name} kaydını silmek istediğinize emin misiniz? İlişkili akademik kayıt varsa eğitmen güvenli şekilde pasife alınacaktır.`,
    );
    if (!confirmed) return;

    setBusyInstructorId(instructor.id);
    try {
      const res = await deleteInstructor(instructor.id, { hard: true });
      if (res?.deactivated) {
        showFeedback(res.message || 'İlişkili kayıtlar nedeniyle eğitmen pasife alındı.', 'success');
      } else {
        showFeedback('Eğitmen sistemden kalıcı olarak silindi.', 'success');
      }
      await fetchInstructors();
    } catch (error) {
      showFeedback(error.response?.data?.error || 'Eğitmen silinirken bir hata oluştu.', 'error');
    } finally {
      setBusyInstructorId(null);
    }
  };

  return (
    <div className="w-full flex flex-col md:flex-row min-h-[85vh] rounded-2xl overflow-hidden shadow-2xl border border-slate-200">
      <AdminSidebar />

      <main className="flex-grow bg-slate-50 p-6 md:p-10 overflow-auto">
        <div className="max-w-5xl mx-auto">
          <h1 className="text-3xl font-black text-slate-800 tracking-tight mb-2">Eğitmen Yönetimi</h1>
          <p className="text-slate-500 font-medium mb-6">
            Sistemde yer alan akademisyenleri görüntüleyin, düzenleyin, pasife alın veya yeni eğitmen atayın.
          </p>

          {feedback.text && (
            <div
              className={`mb-6 p-4 rounded-xl flex items-center gap-3 font-bold text-sm border ${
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

          {/* Tek Seferlik Geçici Şifre Bilgi Kutusu */}
          {createdCredentials && (
            <div className="mb-6 bg-amber-50 border-2 border-amber-300 rounded-2xl p-5 shadow-sm">
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-start gap-3">
                  <div className="p-2.5 bg-amber-100 rounded-xl text-amber-700 shrink-0">
                    <KeyRound className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-black text-amber-900">
                      Tek Seferlik Geçici Şifre Oluşturuldu — {createdCredentials.fullName}
                    </h3>
                    <p className="text-xs font-medium text-amber-800 mt-1">
                      Bu şifre güvenlik gereği yalnızca bir kez gösterilir ve tekrar görüntülenemez. Eğitmen ilk
                      girişte şifresini değiştirmek zorundadır.
                    </p>
                    <div className="mt-3 flex flex-wrap items-center gap-3">
                      <span className="text-xs font-bold text-amber-900">
                        Kullanıcı / E-Posta:{' '}
                        <code className="bg-white px-2 py-1 rounded border border-amber-200 font-mono">
                          {createdCredentials.email}
                        </code>
                      </span>
                      <span className="text-xs font-bold text-amber-900">
                        Geçici Şifre:{' '}
                        <code className="bg-white px-3 py-1 rounded border border-amber-300 font-mono text-sm font-black text-slate-900 select-all">
                          {createdCredentials.temporaryPassword}
                        </code>
                      </span>
                      <button
                        type="button"
                        onClick={handleCopyTempPassword}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold transition-colors"
                      >
                        {copiedPassword ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                        {copiedPassword ? 'Kopyalandı' : 'Şifreyi Kopyala'}
                      </button>
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setCreatedCredentials(null)}
                  className="p-1.5 text-amber-700 hover:bg-amber-100 rounded-lg"
                  title="Kapat"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

          {/* Tab Menüsü */}
          <div className="flex gap-2 bg-slate-200/50 p-1 rounded-xl w-max mb-8">
            <button
              type="button"
              onClick={() => setActiveTab('list')}
              className={`flex items-center gap-2 px-6 py-2.5 rounded-lg text-sm font-bold transition-all ${
                activeTab === 'list'
                  ? 'bg-white text-blue-700 shadow-sm'
                  : 'text-slate-500 hover:text-slate-700 hover:bg-slate-200/50'
              }`}
            >
              <Users className="w-4 h-4" />
              Sistemdeki Eğitmenler ({pagination.count})
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('add')}
              className={`flex items-center gap-2 px-6 py-2.5 rounded-lg text-sm font-bold transition-all ${
                activeTab === 'add'
                  ? 'bg-blue-600 text-white shadow-sm'
                  : 'text-slate-500 hover:text-slate-700 hover:bg-slate-200/50'
              }`}
            >
              <PlusCircle className="w-4 h-4" />
              Yeni Eğitmen Ekle
            </button>
          </div>

          <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
            {activeTab === 'list' ? (
              <div>
                <div className="overflow-x-auto">
                  {listLoading ? (
                    <div className="flex items-center justify-center py-14">
                      <Loader2 className="w-6 h-6 text-blue-600 animate-spin" />
                      <span className="ml-2 text-slate-500 text-sm font-medium">Eğitmenler yükleniyor...</span>
                    </div>
                  ) : (
                    <table className="w-full text-left border-collapse">
                      <thead>
                        <tr className="bg-slate-50 text-slate-500 text-xs uppercase tracking-wider font-bold border-b border-slate-100">
                          <th className="px-6 py-4">Ad Soyad</th>
                          <th className="px-6 py-4">E-Posta</th>
                          <th className="px-6 py-4">Departman</th>
                          <th className="px-6 py-4 text-center">Durum</th>
                          <th className="px-6 py-4 text-right">İşlemler</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {instructors.length > 0 ? (
                          instructors.map((instructor) => {
                            const isBusy = busyInstructorId === instructor.id;
                            return (
                              <tr key={instructor.id} className="hover:bg-slate-50 transition-colors group">
                                <td className="px-6 py-4">
                                  <div className="font-bold text-slate-800">{instructor.full_name}</div>
                                  <div className="text-[10px] font-bold text-slate-400 font-mono tracking-wider">
                                    {instructor.sicil_no}
                                  </div>
                                </td>
                                <td className="px-6 py-4 font-medium text-slate-600 text-sm">
                                  {instructor.email}
                                </td>
                                <td className="px-6 py-4">
                                  <span className="bg-slate-100 text-slate-700 px-3 py-1 rounded-md text-xs font-bold border border-slate-200">
                                    {instructor.department_display}
                                  </span>
                                </td>
                                <td className="px-6 py-4 text-center">
                                  <span
                                    className={`px-3 py-1 rounded-full text-xs font-bold inline-block w-max ${
                                      instructor.is_active
                                        ? 'bg-emerald-50 text-emerald-700 border border-emerald-100'
                                        : 'bg-slate-100 text-slate-500 border border-slate-200'
                                    }`}
                                  >
                                    {instructor.is_active ? 'Aktif' : 'Pasif'}
                                  </span>
                                </td>
                                <td className="px-6 py-4 text-right">
                                  <div className="inline-flex items-center gap-2">
                                    <button
                                      type="button"
                                      onClick={() => openEditModal(instructor)}
                                      disabled={isBusy}
                                      title="Eğitmeni Düzenle"
                                      className="p-2 bg-blue-50 text-blue-600 hover:bg-blue-600 hover:text-white rounded-lg transition-colors shadow-sm disabled:opacity-40"
                                    >
                                      <Pencil className="w-4 h-4" />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => handleToggleActive(instructor)}
                                      disabled={isBusy}
                                      title={instructor.is_active ? 'Pasife Al' : 'Aktifleştir'}
                                      className={`p-2 rounded-lg transition-colors shadow-sm disabled:opacity-40 ${
                                        instructor.is_active
                                          ? 'bg-amber-50 text-amber-600 hover:bg-amber-500 hover:text-white'
                                          : 'bg-emerald-50 text-emerald-600 hover:bg-emerald-600 hover:text-white'
                                      }`}
                                    >
                                      <Power className="w-4 h-4" />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => handleDelete(instructor)}
                                      disabled={isBusy}
                                      title="Eğitmeni Sil"
                                      className="p-2 bg-rose-50 text-rose-600 hover:bg-rose-500 hover:text-white rounded-lg transition-colors shadow-sm disabled:opacity-40"
                                    >
                                      <Trash2 className="w-4 h-4" />
                                    </button>
                                  </div>
                                </td>
                              </tr>
                            );
                          })
                        ) : (
                          <tr>
                            <td colSpan="5" className="px-6 py-12 text-center text-slate-500 font-medium">
                              Sistemde kayıtlı eğitmen bulunmamaktadır.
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
            ) : (
              <div className="p-8">
                <form onSubmit={handleSubmit} className="space-y-6">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <div>
                      <label className="block text-sm font-semibold text-slate-700 mb-2">Ad</label>
                      <input
                        type="text"
                        name="ad"
                        value={formData.ad}
                        onChange={handleChange}
                        required
                        className="w-full px-4 py-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent transition-all bg-slate-50"
                        placeholder="Eğitmen Adı"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-semibold text-slate-700 mb-2">Soyad</label>
                      <input
                        type="text"
                        name="soyad"
                        value={formData.soyad}
                        onChange={handleChange}
                        required
                        className="w-full px-4 py-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent transition-all bg-slate-50"
                        placeholder="Eğitmen Soyadı"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-semibold text-slate-700 mb-2">TC Kimlik No</label>
                      <input
                        type="text"
                        name="tc"
                        value={formData.tc}
                        onChange={handleChange}
                        required
                        maxLength={11}
                        className="w-full px-4 py-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent transition-all bg-slate-50"
                        placeholder="11 Haneli TC Kimlik Numarası"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-semibold text-slate-700 mb-2">Kurumsal E-Posta</label>
                      <input
                        type="email"
                        name="email"
                        value={formData.email}
                        onChange={handleChange}
                        required
                        className="w-full px-4 py-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent transition-all bg-slate-50"
                        placeholder="ornek@kurum.edu.tr"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-semibold text-slate-700 mb-2">Sicil Numarası</label>
                      <input
                        type="text"
                        name="sicil"
                        value={formData.sicil}
                        onChange={handleChange}
                        required
                        className="w-full px-4 py-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent transition-all bg-slate-50"
                        placeholder="Kurum Sicil No"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-semibold text-slate-700 mb-2">Branş / Departman</label>
                      <select
                        name="brans"
                        value={formData.brans}
                        onChange={handleChange}
                        required
                        className="w-full px-4 py-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:border-transparent transition-all bg-slate-50 text-slate-700"
                      >
                        <option value="" disabled>
                          Departman Seçiniz
                        </option>
                        {DEPARTMENT_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div className="bg-blue-50 border border-blue-100 rounded-xl p-4 flex gap-4 mt-6">
                    <Info className="w-6 h-6 text-blue-600 shrink-0" />
                    <p className="text-sm text-blue-800 font-medium leading-relaxed">
                      <strong className="font-bold">Güvenlik Politikası:</strong> Sisteme eklenen her eğitmen için
                      sunucu tarafında kriptografik olarak güvenli rastgele tek seferlik geçici şifre üretilir. Eğitmen
                      sisteme ilk giriş yaptığında şifresini değiştirmek zorundadır.
                    </p>
                  </div>

                  <div className="pt-4 flex justify-end">
                    <button
                      type="submit"
                      disabled={loading}
                      className="bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white font-bold py-3.5 px-8 rounded-xl shadow-md hover:shadow-lg transition-all flex items-center gap-2"
                    >
                      <UserPlus className="w-5 h-5" />
                      {loading ? 'Kaydediliyor...' : 'Eğitmeni Kaydet'}
                    </button>
                  </div>
                </form>
              </div>
            )}
          </div>
        </div>
      </main>

      {/* Eğitmen Düzenleme Modalı */}
      {editingInstructor && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-sm">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-100 bg-slate-50 flex items-center justify-between">
              <h2 className="text-lg font-black text-slate-800">Eğitmen Bilgilerini Düzenle</h2>
              <button
                type="button"
                onClick={() => setEditingInstructor(null)}
                className="p-1.5 text-slate-400 hover:text-slate-700 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleEditSubmit} className="p-6 space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold text-slate-600 mb-1.5">Ad</label>
                  <input
                    type="text"
                    value={editForm.first_name}
                    onChange={(e) => setEditForm((p) => ({ ...p, first_name: e.target.value }))}
                    required
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-600 mb-1.5">Soyad</label>
                  <input
                    type="text"
                    value={editForm.last_name}
                    onChange={(e) => setEditForm((p) => ({ ...p, last_name: e.target.value }))}
                    required
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-bold text-slate-600 mb-1.5">Kurumsal E-Posta</label>
                <input
                  type="email"
                  value={editForm.email}
                  onChange={(e) => setEditForm((p) => ({ ...p, email: e.target.value }))}
                  required
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm"
                />
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold text-slate-600 mb-1.5">Sicil No</label>
                  <input
                    type="text"
                    value={editForm.sicil_no}
                    onChange={(e) => setEditForm((p) => ({ ...p, sicil_no: e.target.value }))}
                    required
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-600 mb-1.5">Branş / Departman</label>
                  <select
                    value={editForm.department}
                    onChange={(e) => setEditForm((p) => ({ ...p, department: e.target.value }))}
                    required
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white"
                  >
                    {DEPARTMENT_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <label className="flex items-center gap-2 pt-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={editForm.is_active}
                  onChange={(e) => setEditForm((p) => ({ ...p, is_active: e.target.checked }))}
                  className="w-4 h-4 rounded text-blue-600"
                />
                <span className="text-sm font-semibold text-slate-700">Hesap Aktif</span>
              </label>

              <div className="pt-4 flex justify-end gap-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setEditingInstructor(null)}
                  className="px-4 py-2 rounded-xl text-sm font-bold text-slate-600 hover:bg-slate-100"
                >
                  İptal
                </button>
                <button
                  type="submit"
                  disabled={editSaving}
                  className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-bold flex items-center gap-2"
                >
                  {editSaving && <Loader2 className="w-4 h-4 animate-spin" />}
                  Değişiklikleri Kaydet
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default AddInstructor;
