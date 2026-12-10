import { useState, useEffect, useCallback } from 'react';
import { PlusCircle, Users } from 'lucide-react';
import AdminSidebar from './AdminSidebar';
import Toast from '../../components/common/Toast';
import {
  createInstructor,
  deleteInstructor,
  getAdminInstructors,
  resetInstructorPassword,
  updateInstructor,
} from '../../services/AdminApi';
import { extractPaginatedData } from '../../utils/pagination';
import TemporaryCredentialsBanner from './instructors/TemporaryCredentialsBanner';
import InstructorTable from './instructors/InstructorTable';
import InstructorCreateForm from './instructors/InstructorCreateForm';
import InstructorEditModal from './instructors/InstructorEditModal';

const EMPTY_CREATE_FORM = {
  ad: '',
  soyad: '',
  tc: '',
  email: '',
  sicil: '',
  brans: '',
};

const AddInstructor = () => {
  const [activeTab, setActiveTab] = useState('list');
  const [instructors, setInstructors] = useState([]);
  const [page, setPage] = useState(1);
  const [pagination, setPagination] = useState({ count: 0, next: null, previous: null });
  const [listLoading, setListLoading] = useState(true);
  const [loading, setLoading] = useState(false);

  const [createdCredentials, setCreatedCredentials] = useState(null);
  const [copiedPassword, setCopiedPassword] = useState(false);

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
  const [formData, setFormData] = useState(EMPTY_CREATE_FORM);

  const showFeedback = useCallback((text, type = 'success') => {
    setFeedback({ text, type });
    window.setTimeout(() => setFeedback({ text: '', type: '' }), 5000);
  }, []);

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
  }, [page, showFeedback]);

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
      window.setTimeout(() => setCopiedPassword(false), 2500);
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
        mode: 'create',
        fullName: `${payload.first_name} ${payload.last_name}`,
        username: payload.username,
        email: payload.email,
        temporaryPassword: data.temporary_password,
      });
      setCopiedPassword(false);
      setFormData(EMPTY_CREATE_FORM);
      setActiveTab('list');
      showFeedback('Eğitmen başarıyla eklendi. Tek seferlik geçici şifreyi kopyalamayı unutmayın.', 'success');
      if (page !== 1) setPage(1);
      else await fetchInstructors();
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

  const handleResetPassword = async (instructor) => {
    const confirmed = window.confirm(
      `${instructor.full_name} için yeni tek seferlik geçici şifre üretilsin mi? Mevcut şifre geçersiz kalacak ve eğitmen sonraki girişte şifresini değiştirmek zorunda kalacaktır.`,
    );
    if (!confirmed) return;

    setBusyInstructorId(instructor.id);
    try {
      const data = await resetInstructorPassword(instructor.id);
      setCreatedCredentials({
        mode: 'reset',
        fullName: instructor.full_name,
        username: instructor.username,
        email: instructor.email,
        temporaryPassword: data.temporary_password,
      });
      setCopiedPassword(false);
      showFeedback(data.message || 'Yeni tek seferlik geçici şifre oluşturuldu.', 'success');
    } catch (error) {
      showFeedback(error.response?.data?.error || 'Şifre sıfırlanırken bir hata oluştu.', 'error');
    } finally {
      setBusyInstructorId(null);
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
      `${instructor.full_name} kaydını ve bu eğitmene bağlı tüm kayıtları (değerlendirmeler, görevler, sertifikalar, duyurular, canlı dersler ve yüklenen dosyalar) veritabanından KALICI olarak silmek istediğinize emin misiniz?`,
    );
    if (!confirmed) return;

    setBusyInstructorId(instructor.id);
    try {
      await deleteInstructor(instructor.id, { hard: true });
      showFeedback('Eğitmen ve tüm ilişkili kayıtları veritabanından kalıcı olarak silindi.', 'success');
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

      <main className="flex-grow min-w-0 bg-slate-50 p-6 md:p-10 overflow-auto">
        <div className="max-w-5xl mx-auto">
          <h1 className="text-3xl font-black text-slate-800 tracking-tight mb-2">Eğitmen Yönetimi</h1>
          <p className="text-slate-500 font-medium mb-6">
            Sistemde yer alan akademisyenleri görüntüleyin, düzenleyin, geçici şifre sıfırlayın veya yeni eğitmen atayın.
          </p>

          <Toast
            message={feedback.text}
            type={feedback.type || 'success'}
            variant="inline"
            onClose={() => setFeedback({ text: '', type: '' })}
          />

          <TemporaryCredentialsBanner
            credentials={createdCredentials}
            copied={copiedPassword}
            onCopy={handleCopyTempPassword}
            onDismiss={() => setCreatedCredentials(null)}
          />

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
              <InstructorTable
                instructors={instructors}
                listLoading={listLoading}
                busyInstructorId={busyInstructorId}
                page={page}
                pagination={pagination}
                onPageChange={setPage}
                onOpenEdit={openEditModal}
                onResetPassword={handleResetPassword}
                onToggleActive={handleToggleActive}
                onDelete={handleDelete}
              />
            ) : (
              <InstructorCreateForm
                formData={formData}
                loading={loading}
                onChange={handleChange}
                onSubmit={handleSubmit}
              />
            )}
          </div>
        </div>
      </main>

      <InstructorEditModal
        instructor={editingInstructor}
        editForm={editForm}
        editSaving={editSaving}
        onChange={setEditForm}
        onSubmit={handleEditSubmit}
        onClose={() => setEditingInstructor(null)}
      />
    </div>
  );
};

export default AddInstructor;
