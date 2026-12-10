import { AlertCircle, FileBadge2, Loader2, UploadCloud, X } from 'lucide-react';

/* eslint-disable react/prop-types */
const AssignCertificateModal = ({
  student,
  confirmedLevel,
  eligibleLevels,
  certificateLevel,
  certificateFile,
  certificateSubmitting,
  certificateError,
  onLevelChange,
  onFileChange,
  onSubmit,
  onClose,
}) => {
  if (!student) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
      <div className="flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden rounded-2xl bg-white shadow-2xl animate-in zoom-in-95 duration-200">
        <div className="flex items-center justify-between border-b border-amber-100 bg-amber-50 p-6">
          <div>
            <h3 className="flex items-center gap-2 text-xl font-bold text-amber-800">
              <FileBadge2 className="h-5 w-5" /> Sertifika Ata
            </h3>
            <p className="mt-1 text-sm font-medium text-amber-700/80">
              {student.ad} {student.soyad} · Kesin seviye: {confirmedLevel}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={certificateSubmitting}
            className="rounded-lg p-2 text-amber-600/60 transition hover:bg-amber-100 hover:text-amber-800 disabled:opacity-50"
            aria-label="Sertifika penceresini kapat"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={onSubmit} className="space-y-5 overflow-y-auto p-6">
          <div>
            <label className="mb-2 block text-sm font-bold text-slate-700">Sertifika Seviyesi</label>
            <select
              value={certificateLevel}
              onChange={(event) => onLevelChange(event.target.value)}
              required
              className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-slate-800 outline-none focus:ring-2 focus:ring-amber-500"
            >
              {eligibleLevels.map((level) => (
                <option key={level} value={level}>
                  {level}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-2 block text-sm font-bold text-slate-700">Sertifika PDF Dosyası</label>
            <label className="group flex w-full cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 p-6 text-center transition hover:border-amber-400 hover:bg-amber-50">
              <UploadCloud className="mb-2 h-8 w-8 text-slate-400 transition group-hover:text-amber-500" />
              <span className="text-sm font-bold text-slate-600 group-hover:text-amber-700">
                {certificateFile ? certificateFile.name : 'PDF dosyası seçin'}
              </span>
              <span className="mt-1 text-xs text-slate-400">Yalnızca PDF · En fazla 10 MB</span>
              <input
                type="file"
                accept="application/pdf,.pdf"
                required
                onChange={onFileChange}
                className="sr-only"
              />
            </label>
          </div>

          {certificateError && (
            <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" /> {certificateError}
            </div>
          )}

          <div className="flex justify-end gap-3 border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={onClose}
              disabled={certificateSubmitting}
              className="rounded-xl border border-slate-300 bg-white px-6 py-3 font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              İptal
            </button>
            <button
              type="submit"
              disabled={certificateSubmitting}
              className="flex items-center gap-2 rounded-xl bg-amber-600 px-7 py-3 font-bold text-white shadow-md transition hover:bg-amber-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {certificateSubmitting ? (
                <Loader2 className="h-5 w-5 animate-spin" />
              ) : (
                <FileBadge2 className="h-5 w-5" />
              )}
              {certificateSubmitting ? 'Yükleniyor...' : 'Sertifikayı Yükle'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default AssignCertificateModal;
