import { ChevronLeft, ChevronRight } from 'lucide-react';

// eslint-disable-next-line react/prop-types
const Pagination = ({ page, hasPrevious, hasNext, onPageChange }) => {
  if (!hasPrevious && !hasNext) return null;

  return (
    <div className="px-6 py-4 border-t border-slate-100 bg-slate-50/50 flex items-center justify-between">
      <span className="text-xs font-semibold text-slate-500">Sayfa {page}</span>
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => onPageChange(Math.max(1, page - 1))}
          disabled={!hasPrevious}
          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-bold text-slate-700 hover:bg-slate-100 disabled:opacity-40"
        >
          <ChevronLeft className="w-4 h-4" />
          Önceki
        </button>
        <button
          type="button"
          onClick={() => onPageChange(page + 1)}
          disabled={!hasNext}
          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-bold text-slate-700 hover:bg-slate-100 disabled:opacity-40"
        >
          Sonraki
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};

export default Pagination;
