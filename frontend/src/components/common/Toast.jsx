import { AlertCircle, CheckCircle2, X } from 'lucide-react';

// eslint-disable-next-line react/prop-types
const Toast = ({ message, type = 'success', variant = 'floating', tone = 'soft', onClose }) => {
  if (!message) return null;

  const isError = type === 'error';
  const Icon = isError ? AlertCircle : CheckCircle2;

  if (variant === 'inline') {
    return (
      <div
        role="status"
        className={`mb-6 p-4 rounded-xl flex items-center justify-between gap-3 font-bold text-sm border ${
          isError
            ? 'bg-rose-50 text-rose-700 border-rose-200'
            : 'bg-emerald-50 text-emerald-700 border-emerald-200'
        }`}
      >
        <div className="flex items-center gap-3">
          <Icon className="w-5 h-5 shrink-0" />
          <span>{message}</span>
        </div>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Bildirimi kapat"
            className="p-1 rounded-lg opacity-70 hover:opacity-100"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>
    );
  }

  const floatingStyles =
    tone === 'solid'
      ? isError
        ? 'bg-rose-600 text-white shadow-xl'
        : 'bg-emerald-600 text-white shadow-xl'
      : isError
        ? 'border border-rose-200 bg-rose-50 text-rose-700 shadow-2xl'
        : 'border border-emerald-200 bg-emerald-50 text-emerald-700 shadow-2xl';

  return (
    <div role="status" className="fixed top-6 right-6 z-[110] max-w-md animate-in fade-in slide-in-from-top-4 duration-200">
      <div className={`px-5 py-3.5 rounded-xl flex items-center gap-3 font-bold text-sm ${floatingStyles}`}>
        <Icon className="w-5 h-5 shrink-0" />
        <span className="flex-1">{message}</span>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Bildirimi kapat"
            className="p-1 rounded-lg opacity-80 hover:opacity-100"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>
    </div>
  );
};

export default Toast;
