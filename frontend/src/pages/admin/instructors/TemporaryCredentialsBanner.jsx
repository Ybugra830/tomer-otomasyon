import { Check, Copy, KeyRound, X } from 'lucide-react';

/* eslint-disable react/prop-types */
const TemporaryCredentialsBanner = ({ credentials, copied, onCopy, onDismiss }) => {
  if (!credentials) return null;

  const isReset = credentials.mode === 'reset';

  return (
    <div className="mb-6 bg-amber-50 border-2 border-amber-300 rounded-2xl p-5 shadow-sm">
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="p-2.5 bg-amber-100 rounded-xl text-amber-700 shrink-0">
            <KeyRound className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base font-black text-amber-900">
              {isReset
                ? `Yeni Geçici Şifre Oluşturuldu — ${credentials.fullName}`
                : `Tek Seferlik Geçici Şifre Oluşturuldu — ${credentials.fullName}`}
            </h3>
            <p className="text-xs font-medium text-amber-800 mt-1">
              Bu şifre güvenlik gereği yalnızca bir kez gösterilir ve tekrar görüntülenemez. Eğitmen{' '}
              {isReset ? 'sonraki' : 'ilk'} girişte şifresini değiştirmek zorundadır.
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <span className="text-xs font-bold text-amber-900">
                Kullanıcı / E-Posta:{' '}
                <code className="bg-white px-2 py-1 rounded border border-amber-200 font-mono">
                  {credentials.email}
                </code>
              </span>
              <span className="text-xs font-bold text-amber-900">
                Geçici Şifre:{' '}
                <code className="bg-white px-3 py-1 rounded border border-amber-300 font-mono text-sm font-black text-slate-900 select-all">
                  {credentials.temporaryPassword}
                </code>
              </span>
              <button
                type="button"
                onClick={onCopy}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold transition-colors"
              >
                {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? 'Kopyalandı' : 'Şifreyi Kopyala'}
              </button>
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          className="p-1.5 text-amber-700 hover:bg-amber-100 rounded-lg"
          title="Kapat"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};

export default TemporaryCredentialsBanner;
