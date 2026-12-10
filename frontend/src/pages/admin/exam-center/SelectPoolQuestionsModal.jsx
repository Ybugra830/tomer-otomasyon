import { Check, Database, X } from 'lucide-react';
import { formatLevelLabel } from '../../../utils/cefr';
import { formatLanguageLabel } from '../../../utils/language';
import {
  EXAM_TYPE_LABELS,
  LanguageBadge,
  QuestionTypeBadge,
} from './examCenterHelpers';

/* eslint-disable react/prop-types */
const SelectPoolQuestionsModal = ({
  isOpen,
  language,
  examType,
  isLoadingPool,
  poolQuestions,
  selectedQuestionIds,
  onToggleQuestion,
  onConfirm,
  onClose,
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-900/50 backdrop-blur-sm p-4">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl max-h-[85vh] flex flex-col overflow-hidden">
        <div className="flex justify-between items-center p-6 border-b border-slate-200 shrink-0 bg-white">
          <div>
            <h3 className="text-xl font-bold text-slate-800">Soru Havuzundan Seç</h3>
            <p className="text-sm text-slate-500 mt-1">
              {formatLanguageLabel(language)} · {EXAM_TYPE_LABELS[examType] || 'Tüm'} soruları listeleniyor ·{' '}
              <strong className="text-indigo-600">{selectedQuestionIds.length} seçili</strong>
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-slate-400 hover:text-slate-600 p-1.5 rounded-lg hover:bg-slate-100"
            aria-label="Kapat"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        <div className="flex-grow overflow-y-auto p-6">
          {isLoadingPool ? (
            <div className="text-center py-10 text-slate-500 animate-pulse">Sorular yükleniyor...</div>
          ) : poolQuestions.length === 0 ? (
            <div className="text-center py-10 text-slate-400">
              <Database className="w-10 h-10 mx-auto mb-2 opacity-50" />
              <p>Bu dil/türde soru bulunamadı. Önce soru havuzuna soru ekleyin.</p>
            </div>
          ) : (
            <div className="space-y-2">
              {poolQuestions.map((q) => {
                const isSelected = selectedQuestionIds.includes(q.id);
                return (
                  <label
                    key={q.id}
                    className={`flex items-start gap-3 p-4 rounded-xl border-2 cursor-pointer transition-all ${
                      isSelected ? 'border-indigo-400 bg-indigo-50' : 'border-slate-100 bg-white hover:border-slate-300'
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={isSelected}
                      onChange={() => onToggleQuestion(q.id)}
                      className="mt-1 w-5 h-5 text-indigo-600 rounded shrink-0"
                    />
                    <div className="flex-grow min-w-0">
                      <p className="text-sm text-slate-800 font-medium line-clamp-2">{q.text}</p>
                      <div className="flex items-center gap-2 mt-1.5">
                        <LanguageBadge language={q.language} />
                        <span className="text-xs font-bold text-slate-400">{formatLevelLabel(q.level_ad)}</span>
                        <QuestionTypeBadge type={q.question_type} />
                      </div>
                    </div>
                  </label>
                );
              })}
            </div>
          )}
        </div>

        <div className="p-6 border-t border-slate-200 bg-slate-50 flex justify-between items-center shrink-0">
          <span className="text-sm text-slate-500 font-medium">{selectedQuestionIds.length} soru seçildi</span>
          <div className="flex gap-3">
            <button
              type="button"
              onClick={onClose}
              className="px-5 py-2.5 text-slate-600 font-bold hover:bg-slate-200 rounded-lg"
            >
              İptal
            </button>
            <button
              type="button"
              onClick={onConfirm}
              className="px-6 py-2.5 bg-indigo-600 text-white font-bold rounded-lg hover:bg-indigo-700 shadow-sm flex items-center gap-2"
            >
              <Check className="w-4 h-4" /> Seçilenleri Ekle
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default SelectPoolQuestionsModal;
