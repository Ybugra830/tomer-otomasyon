import { Clock, Eye, Pencil, Search, Trash2 } from 'lucide-react';
import { formatLevelLabel } from '../../../utils/cefr';
import { LANGUAGE_OPTIONS } from '../../../utils/language';
import {
  EXAM_TYPE_LABELS,
  LanguageBadge,
  getExamTypeBadgeClass,
} from './examCenterHelpers';

/* eslint-disable react/prop-types */
const ActiveExamsTab = ({
  exams,
  isInstructor,
  examLanguageFilter,
  onExamLanguageFilterChange,
  examSearch,
  onExamSearchChange,
  isLoadingExams,
  deletingExamId,
  onToggleStatus,
  onOpenDetail,
  onOpenEdit,
  onDeleteExam,
}) => (
  <div className="bg-white rounded-xl shadow-sm border border-slate-200 overflow-hidden">
    <div className="p-6 border-b border-slate-200 flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4 bg-slate-50">
      <div className="flex items-center gap-3">
        <h3 className="text-lg font-bold text-slate-800">Aktif Sınavlar</h3>
        <span className="px-2.5 py-1 rounded-full bg-slate-200/80 text-slate-700 text-xs font-bold">
          Toplam {exams.length} sınav
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-3 w-full lg:w-auto">
        {!isInstructor && (
          <select
            aria-label="Sınav Dili Filtresi"
            value={examLanguageFilter}
            onChange={(e) => onExamLanguageFilterChange(e.target.value)}
            className="px-3.5 py-2 border border-slate-300 rounded-lg text-sm font-medium text-slate-700 bg-white focus:ring-2 focus:ring-blue-500 outline-none"
          >
            <option value="">Tüm Diller</option>
            {LANGUAGE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        )}
        <div className="relative flex-grow sm:flex-grow-0 sm:w-64">
          <input
            type="text"
            placeholder="Sınav adı ara..."
            value={examSearch}
            onChange={(e) => onExamSearchChange(e.target.value)}
            className="w-full pl-9 pr-3.5 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-blue-500 outline-none"
          />
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
        </div>
      </div>
    </div>
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
          <tr>
            <th className="px-5 py-4">Sınav Adı</th>
            <th className="px-4 py-4">Dil</th>
            <th className="px-4 py-4">Tür</th>
            <th className="px-4 py-4">Seviye</th>
            <th className="px-4 py-4">Soru</th>
            <th className="px-4 py-4">Süre</th>
            <th className="px-4 py-4">Durum</th>
            <th className="px-5 py-4 text-right">İşlemler</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {isLoadingExams ? (
            <tr>
              <td colSpan="8" className="text-center py-8 text-slate-500">
                Yükleniyor...
              </td>
            </tr>
          ) : exams.length === 0 ? (
            <tr>
              <td colSpan="8" className="text-center py-8 text-slate-500">
                Eşleşen sınav bulunmuyor.
              </td>
            </tr>
          ) : (
            exams.map((exam) => (
              <tr key={exam.id} className="hover:bg-slate-50 transition-colors">
                <td className="px-5 py-4 font-medium text-slate-800">{exam.title}</td>
                <td className="px-4 py-4 whitespace-nowrap">
                  <LanguageBadge language={exam.language} />
                </td>
                <td className="px-4 py-4 whitespace-nowrap">
                  <span className={`px-2.5 py-1 rounded-md text-xs font-bold ${getExamTypeBadgeClass(exam.exam_type)}`}>
                    {EXAM_TYPE_LABELS[exam.exam_type] || exam.exam_type_display || exam.exam_type}
                  </span>
                </td>
                <td className="px-4 py-4 whitespace-nowrap">
                  <span className="px-2.5 py-1 bg-blue-100 text-blue-700 rounded-md text-xs font-bold">
                    {formatLevelLabel(exam.level)}
                  </span>
                </td>
                <td className="px-4 py-4">{exam.total_questions}</td>
                <td className="px-4 py-4 whitespace-nowrap">
                  <div className="flex items-center gap-1">
                    <Clock className="w-3.5 h-3.5 text-slate-400" />
                    {exam.duration}dk
                  </div>
                </td>
                <td className="px-4 py-4 whitespace-nowrap">
                  <button
                    type="button"
                    onClick={() => onToggleStatus(exam.id)}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold cursor-pointer transition-all hover:scale-105 ${
                      exam.is_published
                        ? 'bg-emerald-100 text-emerald-700 hover:bg-emerald-200'
                        : 'bg-slate-100 text-slate-500 hover:bg-slate-200'
                    }`}
                    title={exam.is_published ? 'Tıklayın: Taslağa çek' : 'Tıklayın: Yayına al'}
                  >
                    <span
                      className={`w-1.5 h-1.5 rounded-full ${exam.is_published ? 'bg-emerald-500' : 'bg-slate-400'}`}
                    ></span>
                    {exam.is_published ? 'Yayında' : 'Taslak'}
                  </button>
                </td>
                <td className="px-5 py-4 text-right whitespace-nowrap">
                  <div className="inline-flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => onOpenDetail(exam.id)}
                      className="p-2 text-indigo-600 hover:bg-indigo-50 rounded-lg transition-colors"
                      title="İçeriği Gör"
                    >
                      <Eye className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => onOpenEdit(exam)}
                      className="p-2 text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
                      title="Sınavı Düzenle"
                    >
                      <Pencil className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => onDeleteExam(exam)}
                      disabled={deletingExamId === exam.id}
                      className="p-2 text-rose-600 hover:bg-rose-50 rounded-lg transition-colors disabled:opacity-40"
                      title="Sınavı Sil"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  </div>
);

export default ActiveExamsTab;
