import { AlertCircle, CheckCircle, Loader2, Paperclip, UploadCloud, X } from 'lucide-react';

/* eslint-disable react/prop-types */
const AssignTaskModal = ({
  student,
  taskForm,
  taskSubmitting,
  taskError,
  onFieldChange,
  onSubmit,
  onClose,
}) => {
  if (!student) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden animate-in zoom-in-95 duration-200 flex flex-col max-h-[90vh]">
        <div className="p-6 border-b border-slate-100 flex justify-between items-center bg-emerald-50">
          <div>
            <h3 className="text-xl font-bold text-emerald-800 flex items-center gap-2">
              <Paperclip className="w-5 h-5" />
              Özel Görev Ata
            </h3>
            <p className="text-sm text-emerald-600/80 font-medium mt-1">
              Hedef Öğrenci: {student.ad} {student.soyad}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={taskSubmitting}
            className="p-2 text-emerald-600/60 hover:text-emerald-800 hover:bg-emerald-100 rounded-lg transition-colors disabled:opacity-50"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={onSubmit} className="p-6 overflow-y-auto space-y-5">
          <div>
            <label className="block text-sm font-bold text-slate-700 mb-2">Görev Başlığı</label>
            <input
              type="text"
              name="title"
              value={taskForm.title}
              onChange={onFieldChange}
              required
              placeholder="Örn: Dinleme Pratiği Ek Çalışması"
              className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-emerald-500 outline-none transition-all text-slate-800"
            />
          </div>

          <div>
            <label className="block text-sm font-bold text-slate-700 mb-2">Materyal Türü</label>
            <select
              name="taskType"
              value={taskForm.taskType}
              onChange={onFieldChange}
              className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-emerald-500 outline-none transition-all text-slate-800 bg-white"
            >
              <option value="dinleme">Dinleme Egzersizi</option>
              <option value="okuma">Okuma Parçası</option>
              <option value="gramer">Gramer Testi</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-bold text-slate-700 mb-2">Eğitmen Notu</label>
            <textarea
              name="message"
              value={taskForm.message}
              onChange={onFieldChange}
              rows="3"
              required
              placeholder='Örn: "Dinleme becerin için bu kaydı incele ve soruları yanıtla..."'
              className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-emerald-500 outline-none transition-all text-slate-800 resize-none"
            ></textarea>
          </div>

          <div>
            <label className="block text-sm font-bold text-slate-700 mb-2">Dosya Yükle</label>
            <label className="w-full border-2 border-dashed border-slate-300 rounded-xl p-6 flex flex-col items-center justify-center text-center hover:bg-emerald-50 hover:border-emerald-400 transition-all cursor-pointer group">
              <UploadCloud className="w-8 h-8 text-slate-400 group-hover:text-emerald-500 mb-2 transition-colors" />
              <span className="text-sm font-bold text-slate-600 group-hover:text-emerald-700">
                {taskForm.file ? taskForm.file.name : 'Dosya seçin'}
              </span>
              <span className="mt-1 text-xs text-slate-400">
                PDF, ses, video, Word veya görsel · En fazla 50 MB
              </span>
              <input
                type="file"
                name="file"
                accept=".pdf,.mp3,.wav,.ogg,.m4a,.mp4,.webm,.doc,.docx,.jpg,.jpeg,.png,.gif,.webp"
                onChange={onFieldChange}
                className="sr-only"
              />
            </label>
          </div>

          {taskError && (
            <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              {taskError}
            </div>
          )}

          <div className="pt-4 border-t border-slate-100 flex justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              disabled={taskSubmitting}
              className="px-6 py-3 bg-white border border-slate-300 text-slate-700 font-bold rounded-xl hover:bg-slate-50 transition-colors disabled:opacity-50"
            >
              İptal
            </button>
            <button
              type="submit"
              disabled={taskSubmitting}
              className="px-8 py-3 bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded-xl shadow-[0_4px_14px_0_rgba(5,150,105,0.39)] hover:shadow-[0_6px_20px_rgba(5,150,105,0.23)] hover:-translate-y-0.5 transition-all flex items-center gap-2 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {taskSubmitting ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <CheckCircle className="w-5 h-5" />
              )}
              {taskSubmitting ? 'Gönderiliyor...' : 'Gönder'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default AssignTaskModal;
