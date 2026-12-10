export const LANGUAGE_OPTIONS = [
  { value: 'turkce', label: 'Türkçe' },
  { value: 'ingilizce', label: 'İngilizce' },
  { value: 'almanca', label: 'Almanca' },
];

export const LANGUAGE_FILTER_OPTIONS = [
  { value: '', label: 'Tüm Diller' },
  ...LANGUAGE_OPTIONS,
];

export const LANGUAGE_LABELS = {
  turkce: 'Türkçe',
  ingilizce: 'İngilizce',
  almanca: 'Almanca',
};

export const DEPARTMENT_OPTIONS = [
  { value: 'turkce', label: 'Türkçe Öğretimi (TÖMER)' },
  { value: 'ingilizce', label: 'İngilizce Hazırlık Koordinatörlüğü' },
  { value: 'almanca', label: 'Almanca Hazırlık Koordinatörlüğü' },
  { value: 'diger', label: 'Diğer' },
];

export const normalizeLanguage = (value) => {
  const normalized = String(value || '')
    .trim()
    .toLocaleLowerCase('tr-TR')
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/ı/g, 'i');

  return normalized.split(/\s+/)[0]?.replace(/[^a-z0-9_-]/g, '') || '';
};

export const formatBranchLabel = (value) => {
  const label = String(value || '').trim().replace(/[_-]+/g, ' ');
  if (!label) return 'Branş yükleniyor...';
  return label.replace(/(^|\s)(\p{L})/gu, (match) => match.toLocaleUpperCase('tr-TR'));
};

export const formatLanguageLabel = (value) => {
  const key = normalizeLanguage(value);
  return LANGUAGE_LABELS[key] || formatBranchLabel(value) || '-';
};

export const getLanguageBadgeClass = (value) => {
  const key = normalizeLanguage(value);
  const styles = {
    turkce: 'bg-red-50 text-red-700 border-red-200',
    ingilizce: 'bg-sky-50 text-sky-700 border-sky-200',
    almanca: 'bg-amber-50 text-amber-800 border-amber-200',
  };
  return styles[key] || 'bg-slate-100 text-slate-700 border-slate-200';
};
