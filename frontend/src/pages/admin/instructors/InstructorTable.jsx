import { KeyRound, Loader2, Pencil, Power, Trash2 } from 'lucide-react';
import Pagination from '../../../components/common/Pagination';

/* eslint-disable react/prop-types */
const InstructorTable = ({
  instructors,
  listLoading,
  busyInstructorId,
  page,
  pagination,
  onPageChange,
  onOpenEdit,
  onResetPassword,
  onToggleActive,
  onDelete,
}) => (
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
                    <td className="px-6 py-4 font-medium text-slate-600 text-sm">{instructor.email}</td>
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
                          onClick={() => onOpenEdit(instructor)}
                          disabled={isBusy}
                          title="Eğitmeni Düzenle"
                          className="p-2 bg-blue-50 text-blue-600 hover:bg-blue-600 hover:text-white rounded-lg transition-colors shadow-sm disabled:opacity-40"
                        >
                          <Pencil className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onResetPassword(instructor)}
                          disabled={isBusy}
                          title="Geçici Şifre Sıfırla"
                          className="p-2 bg-indigo-50 text-indigo-600 hover:bg-indigo-600 hover:text-white rounded-lg transition-colors shadow-sm disabled:opacity-40"
                        >
                          <KeyRound className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onToggleActive(instructor)}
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
                          onClick={() => onDelete(instructor)}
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

    <Pagination
      page={page}
      hasPrevious={Boolean(pagination.previous)}
      hasNext={Boolean(pagination.next)}
      onPageChange={onPageChange}
    />
  </div>
);

export default InstructorTable;
