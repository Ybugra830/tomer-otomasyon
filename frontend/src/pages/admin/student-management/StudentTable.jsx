import { Ban, Clock, Eye, Filter, Loader2, ShieldCheck, Trash2 } from 'lucide-react';
import Pagination from '../../../components/common/Pagination';

// eslint-disable-next-line react/prop-types
export const StudentStatusBadge = ({ durumCode, durumLabel }) => {
  if (durumCode === 'ONAYLANDI') {
    return (
      <span className="px-3 py-1 rounded-full text-xs font-bold flex items-center gap-1.5 w-max bg-emerald-50 text-emerald-700 border border-emerald-100">
        <ShieldCheck className="w-3 h-3" />
        {durumLabel || 'Onaylandı'}
      </span>
    );
  }
  if (durumCode === 'REDDEDILDI') {
    return (
      <span className="px-3 py-1 rounded-full text-xs font-bold flex items-center gap-1.5 w-max bg-rose-50 text-rose-700 border border-rose-100">
        <Ban className="w-3 h-3" />
        {durumLabel || 'Reddedildi'}
      </span>
    );
  }
  return (
    <span className="px-3 py-1 rounded-full text-xs font-bold flex items-center gap-1.5 w-max bg-amber-50 text-amber-700 border border-amber-100">
      <Clock className="w-3 h-3" />
      {durumLabel || 'Bekliyor'}
    </span>
  );
};

/* eslint-disable react/prop-types */
const StudentTable = ({
  title,
  students,
  loading,
  actionLoading,
  page,
  pagination,
  onPageChange,
  onViewDetail,
  onDeleteStudent,
}) => (
  <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
    <div className="p-4 border-b border-slate-100 flex justify-between items-center bg-slate-50/50">
      <h2 className="text-sm font-bold text-slate-600 uppercase tracking-wider flex items-center gap-2">
        <Filter className="w-4 h-4" />
        {title}
      </h2>
      <span className="text-xs font-semibold text-slate-500">Toplam {pagination.count} kayıt</span>
    </div>

    <div className="overflow-x-auto">
      {loading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 text-blue-600 animate-spin" />
          <span className="ml-3 text-slate-500 font-medium">Yükleniyor...</span>
        </div>
      ) : (
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-white text-slate-500 text-xs uppercase tracking-wider font-bold border-b border-slate-100">
              <th className="px-6 py-4">Ad Soyad</th>
              <th className="px-6 py-4">Kimlik No</th>
              <th className="px-6 py-4">Dil / Seviye</th>
              <th className="px-6 py-4">Başvuru Türü</th>
              <th className="px-6 py-4">Durum</th>
              <th className="px-6 py-4 text-right">İşlemler</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {students.length > 0 ? (
              students.map((student) => (
                <tr key={student.id} className="hover:bg-slate-50 transition-colors group">
                  <td className="px-6 py-4">
                    <div className="flex items-center gap-3">
                      <div className="w-9 h-9 rounded-full bg-blue-100 text-blue-700 flex items-center justify-center font-bold text-sm shrink-0">
                        {student.adSoyad.charAt(0)}
                      </div>
                      <div className="font-bold text-slate-800">{student.adSoyad}</div>
                    </div>
                  </td>
                  <td className="px-6 py-4 font-medium text-slate-600 font-mono text-sm">{student.kimlikNo}</td>
                  <td className="px-6 py-4 text-sm font-medium text-slate-600">
                    {student.dil} ({student.seviye})
                  </td>
                  <td className="px-6 py-4 text-sm font-medium text-slate-600">{student.basvuruTuru}</td>
                  <td className="px-6 py-4">
                    <StudentStatusBadge durumCode={student.durumCode} durumLabel={student.durum} />
                  </td>
                  <td className="px-6 py-4 text-right">
                    <div className="inline-flex items-center gap-2">
                      <button
                        onClick={() => onViewDetail(student)}
                        className="inline-flex items-center gap-1.5 px-4 py-2 bg-slate-900 hover:bg-blue-600 text-white rounded-lg transition-all text-sm font-bold shadow-sm"
                      >
                        <Eye className="w-4 h-4" />
                        Detay İncele
                      </button>
                      <button
                        type="button"
                        onClick={() => onDeleteStudent(student.id, student.adSoyad)}
                        disabled={actionLoading}
                        title="Öğrenciyi Kalıcı Sil"
                        className="p-2 bg-rose-50 text-rose-600 hover:bg-rose-600 hover:text-white rounded-lg transition-colors shadow-sm disabled:opacity-40"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan="6" className="px-6 py-12 text-center text-slate-500 font-medium">
                  Bu listede öğrenci bulunmamaktadır.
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

export default StudentTable;
