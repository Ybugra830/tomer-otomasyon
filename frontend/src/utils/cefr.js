export const CEFR_LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];

export const VALID_CEFR_LEVELS = new Set(CEFR_LEVELS);

const CEFR_RANK = { A1: 1, A2: 2, B1: 3, B2: 4, C1: 5, C2: 6 };

export const normalizeLevel = (value) => {
  const normalized = String(value || '').trim().toUpperCase();
  return VALID_CEFR_LEVELS.has(normalized) ? normalized : '';
};

export const formatLevelLabel = (value, fallback = 'Tümü') => {
  const cleaned = String(value || '').trim();
  return cleaned ? cleaned.toUpperCase() : fallback;
};

export const cleanLevel = (lvl) => {
  if (!lvl) return '';
  return String(lvl).toLowerCase().replace('seviyesi', '').trim();
};

export const getDifficultyTier = (levelStr) => {
  const rank = CEFR_RANK[String(levelStr || '').trim().toUpperCase()] || 1;
  const filledBars = Math.ceil(rank / 2);
  const colorClass = rank <= 2 ? 'bg-green-500' : rank <= 4 ? 'bg-amber-500' : 'bg-red-500';
  return { rank, filledBars, colorClass };
};
