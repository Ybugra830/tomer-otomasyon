import { Music, Pencil, PlusCircle, Search, Trash2 } from 'lucide-react';
import AuthenticatedAudioPlayer from '../../../components/AuthenticatedAudioPlayer';
import { CEFR_LEVELS, formatLevelLabel } from '../../../utils/cefr';
import { LANGUAGE_OPTIONS } from '../../../utils/language';
import {
  DifficultyBars,
  LanguageBadge,
  QUESTION_TYPE_OPTIONS,
  QuestionTypeBadge,
} from './examCenterHelpers';

/* eslint-disable react/prop-types */
const QuestionPoolTab = ({
  questions,
  isInstructor,
  filterLanguage,
  onFilterLanguageChange,
  filterLevel,
  onFilterLevelChange,
  filterType,
  onFilterTypeChange,
  questionSearch,
  onQuestionSearchChange,
  isLoadingQuestions,
  deletingQuestionId,
  onOpenAddModal,
  onOpenEditModal,
  onDeleteQuestion,
}) => (
  <div className="bg-white rounded-xl shadow-sm border border-slate-200 overflow-hidden">
    <div className="p-6 border-b border-slate-200 bg-slate-50 flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4">
      <div className="flex items-center gap-3 flex-wrap w-full lg:w-auto">
        {!isInstructor && (
          <select
            aria-label="Soru Dili Filtresi"
            value={filterLanguage}
            onChange={(e) => onFilterLanguageChange(e.target.value)}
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
        <select
          aria-label="Seviye Filtresi"
          value={filterLevel}
          onChange={(e) => onFilterLevelChange(e.target.value)}
          className="px-3.5 py-2 border border-slate-300 rounded-lg text-sm font-medium text-slate-700 bg-white focus:ring-2 focus:ring-blue-500 outline-none"
        >
          <option value="">Tüm Seviyeler</option>
          {CEFR_LEVELS.map((l) => (
            <option key={l} value={l}>
              {l}
            </option>
          ))}
        </select>
        <select
          aria-label="Soru Tipi Filtresi"
          value={filterType}
          onChange={(e) => onFilterTypeChange(e.target.value)}
          className="px-3.5 py-2 border border-slate-300 rounded-lg text-sm font-medium text-slate-700 bg-white focus:ring-2 focus:ring-blue-500 outline-none"
        >
          <option value="">Tüm Tipler</option>
          {QUESTION_TYPE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
        <div className="relative flex-grow sm:flex-grow-0 sm:w-56">
          <input
            type="text"
            placeholder="Soru metni ara..."
            value={questionSearch}
            onChange={(e) => onQuestionSearchChange(e.target.value)}
            className="w-full pl-9 pr-3.5 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-blue-500 outline-none"
          />
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
        </div>
        <span className="px-2.5 py-1 rounded-full bg-slate-200/80 text-slate-700 text-xs font-bold">
          {questions.length} soru
        </span>
      </div>
      <button
        type="button"
        onClick={onOpenAddModal}
        className="flex items-center gap-2 bg-slate-900 hover:bg-slate-800 text-white px-5 py-2.5 rounded-lg text-sm font-bold transition-all shadow-md hover:shadow-lg shrink-0"
      >
        <PlusCircle className="w-4 h-4" /> Soru Ekle
      </button>
    </div>

    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="bg-white text-slate-500 font-semibold border-b border-slate-200">
          <tr>
            <th className="px-5 py-4">Soru Metni</th>
            <th className="px-4 py-4 w-28">Dil</th>
            <th className="px-4 py-4 w-28">Tip</th>
            <th className="px-4 py-4 w-24">Seviye</th>
            <th className="px-4 py-4 w-24">Zorluk</th>
            <th className="px-5 py-4 w-28 text-right">İşlem</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {isLoadingQuestions ? (
            <tr>
              <td colSpan="6" className="text-center py-8 text-slate-500">
                Yükleniyor...
              </td>
            </tr>
          ) : questions.length === 0 ? (
            <tr>
              <td colSpan="6" className="text-center py-8 text-slate-500">
                Soru bulunamadı.
              </td>
            </tr>
          ) : (
            questions.map((q) => (
              <tr key={q.id} className="hover:bg-slate-50 transition-colors">
                <td className="px-5 py-4 text-slate-800">
                  <div className="line-clamp-2 font-medium" title={q.text}>
                    {q.text}
                  </div>
                  {q.question_type === 'LISTENING' && q.audio_file && (
                    <div className="mt-2 flex items-center gap-2 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5 max-w-md">
                      <Music className="w-4 h-4 text-amber-600 shrink-0" />
                      <AuthenticatedAudioPlayer src={q.audio_file} preload="none" className="w-full h-8" />
                    </div>
                  )}
                </td>
                <td className="px-4 py-4 whitespace-nowrap">
                  <LanguageBadge language={q.language} />
                </td>
                <td className="px-4 py-4 whitespace-nowrap">
                  <QuestionTypeBadge type={q.question_type} />
                </td>
                <td className="px-4 py-4 font-bold text-slate-600 whitespace-nowrap">
                  {formatLevelLabel(q.level_ad || q.level)}
                </td>
                <td className="px-4 py-4">
                  <DifficultyBars level={q.level_ad || 'A1'} />
                </td>
                <td className="px-5 py-4 text-right whitespace-nowrap">
                  <div className="inline-flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => onOpenEditModal(q)}
                      className="p-2 text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
                      title="Soruyu Düzenle"
                    >
                      <Pencil className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => onDeleteQuestion(q)}
                      disabled={deletingQuestionId === q.id}
                      className="p-2 text-rose-600 hover:bg-rose-50 rounded-lg transition-colors disabled:opacity-40"
                      title="Soruyu Sil"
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

export default QuestionPoolTab;
