/* eslint-disable react-refresh/only-export-components */
import { FileText, Music, Pencil } from 'lucide-react';
import { formatLanguageLabel, getLanguageBadgeClass } from '../../../utils/language';
import { getDifficultyTier } from '../../../utils/cefr';

export const EXAM_TYPE_OPTIONS = [
  { value: 'PLACEMENT', label: 'Seviye Tespit Sınavı' },
  { value: 'GRAMMAR', label: 'Ana Test (Gramer)' },
  { value: 'LISTENING', label: 'Dinleme Sınavı' },
  { value: 'READING', label: 'Okuma Sınavı' },
  { value: 'WRITING', label: 'Yazma Sınavı' },
];

export const EXAM_TYPE_LABELS = Object.fromEntries(
  EXAM_TYPE_OPTIONS.map((opt) => [opt.value, opt.label]),
);

export const QUESTION_TYPE_OPTIONS = [
  { value: 'GRAMMAR', label: 'Gramer', icon: FileText, color: 'blue' },
  { value: 'READING', label: 'Okuma', icon: FileText, color: 'emerald' },
  { value: 'LISTENING', label: 'Dinleme', icon: Music, color: 'amber' },
  { value: 'WRITING', label: 'Yazma', icon: Pencil, color: 'rose' },
];

export const normalizeQuestionType = (value) => {
  const normalized = String(value || '')
    .trim()
    .toLocaleLowerCase('tr-TR')
    .replace(/ı/g, 'i');
  if (normalized.includes('placement') || normalized.includes('seviye tespit')) return '';
  if (normalized.includes('grammar') || normalized.includes('gramer')) return 'GRAMMAR';
  if (normalized.includes('reading') || normalized.includes('okuma')) return 'READING';
  if (normalized.includes('listening') || normalized.includes('dinleme')) return 'LISTENING';
  if (normalized.includes('writing') || normalized.includes('yazma')) return 'WRITING';
  return '';
};

export const getExamTypeBadgeClass = (type) => {
  const classes = {
    PLACEMENT: 'bg-violet-100 text-violet-700',
    GRAMMAR: 'bg-blue-100 text-blue-700',
    LISTENING: 'bg-amber-100 text-amber-700',
    READING: 'bg-emerald-100 text-emerald-700',
    WRITING: 'bg-rose-100 text-rose-700',
  };
  return classes[type] || 'bg-slate-100 text-slate-700';
};

// eslint-disable-next-line react/prop-types
export const QuestionTypeBadge = ({ type }) => {
  const classes = {
    GRAMMAR: 'bg-blue-100 text-blue-700',
    READING: 'bg-emerald-100 text-emerald-700',
    LISTENING: 'bg-amber-100 text-amber-700',
    WRITING: 'bg-rose-100 text-rose-700',
  };
  const labels = { GRAMMAR: 'Gramer', READING: 'Okuma', LISTENING: 'Dinleme', WRITING: 'Yazma' };
  return (
    <span className={`px-2.5 py-1 rounded-md text-xs font-bold ${classes[type] || 'bg-slate-100 text-slate-700'}`}>
      {labels[type] || type}
    </span>
  );
};

// eslint-disable-next-line react/prop-types
export const LanguageBadge = ({ language }) => (
  <span className={`px-2.5 py-1 rounded-md text-xs font-bold border ${getLanguageBadgeClass(language)}`}>
    {formatLanguageLabel(language)}
  </span>
);

// eslint-disable-next-line react/prop-types
export const DifficultyBars = ({ level }) => {
  const { filledBars, colorClass } = getDifficultyTier(level);
  return (
    <div className="flex gap-1">
      {[1, 2, 3].map((i) => (
        <span key={i} className={`w-2 h-4 rounded-sm ${i <= filledBars ? colorClass : 'bg-slate-200'}`}></span>
      ))}
    </div>
  );
};
