import { Info, UserPlus } from 'lucide-react';
import { DEPARTMENT_OPTIONS } from '../../../utils/language';

/* eslint-disable react/prop-types */
const InstructorCreateForm = ({ formData, loading, onChange, onSubmit }) => (
  <div className="p-8">
    <form onSubmit={onSubmit} className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div>
          <label className="block text-sm font-semibold text-slate-700 mb-2">Ad</label>
          <input
            type="text"
            name="ad"
            value={formData.ad}
            onChange={onChange}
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
            onChange={onChange}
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
            onChange={onChange}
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
            onChange={onChange}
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
            onChange={onChange}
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
            onChange={onChange}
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
);

export default InstructorCreateForm;
