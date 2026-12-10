import { Loader2, X } from 'lucide-react';
import { DEPARTMENT_OPTIONS } from '../../../utils/language';

/* eslint-disable react/prop-types */
const InstructorEditModal = ({ instructor, editForm, editSaving, onChange, onSubmit, onClose }) => {
  if (!instructor) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-sm">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 bg-slate-50 flex items-center justify-between">
          <h2 className="text-lg font-black text-slate-800">Eğitmen Bilgilerini Düzenle</h2>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 text-slate-400 hover:text-slate-700 rounded-lg"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={onSubmit} className="p-6 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-600 mb-1.5">Ad</label>
              <input
                type="text"
                value={editForm.first_name}
                onChange={(e) => onChange((p) => ({ ...p, first_name: e.target.value }))}
                required
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-600 mb-1.5">Soyad</label>
              <input
                type="text"
                value={editForm.last_name}
                onChange={(e) => onChange((p) => ({ ...p, last_name: e.target.value }))}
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
              onChange={(e) => onChange((p) => ({ ...p, email: e.target.value }))}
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
                onChange={(e) => onChange((p) => ({ ...p, sicil_no: e.target.value }))}
                required
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-600 mb-1.5">Branş / Departman</label>
              <select
                value={editForm.department}
                onChange={(e) => onChange((p) => ({ ...p, department: e.target.value }))}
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
              onChange={(e) => onChange((p) => ({ ...p, is_active: e.target.checked }))}
              className="w-4 h-4 rounded text-blue-600"
            />
            <span className="text-sm font-semibold text-slate-700">Hesap Aktif</span>
          </label>

          <div className="pt-4 flex justify-end gap-3 border-t border-slate-100">
            <button
              type="button"
              onClick={onClose}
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
  );
};

export default InstructorEditModal;
