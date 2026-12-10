import { CheckCircle, CheckSquare, X } from 'lucide-react';

/* eslint-disable react/prop-types */
const AssignExamModal = ({
  student,
  estimatedLevel,
  confirmedLevel,
  hasConfirmedLevel,
  eligibleExams,
  selectedExamIds,
  onToggleExam,
  onSubmit,
  onClose,
}) => {
  if (!student) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden animate-in zoom-in-95 duration-200 flex flex-col max-h-[90vh]">
        <div className="p-6 border-b border-slate-100 flex justify-between items-center bg-indigo-50">
          <div>
            <h3 className="text-xl font-bold text-indigo-800 flex items-center gap-2">
              <CheckSquare className="w-5 h-5" />
              Sınav Ataması Yap
            </h3>
            <p className="text-sm text-indigo-600/80 font-medium mt-1">
              Öğrenci: {student.ad} {student.soyad}
            </p>
            <p className="text-xs text-indigo-600/70 font-semibold mt-1">
              Tahmini: {estimatedLevel || 'Belirlenmedi'} · Kesinleşmiş: {confirmedLevel || 'Belirlenmedi'}
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-indigo-600/60 hover:text-indigo-800 hover:bg-indigo-100 rounded-lg transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={onSubmit} className="p-6 overflow-y-auto space-y-4">
          <div
            className={`rounded-xl border p-4 text-sm font-semibold ${
              hasConfirmedLevel
                ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                : 'border-amber-200 bg-amber-50 text-amber-800'
            }`}
          >
            {hasConfirmedLevel
              ? `Seviye kesinleşti. Yalnızca ${confirmedLevel} seviyesindeki okuma, yazma, dinleme ve gramer sınavları atanabilir.`
              : `Seviye henüz kesinleşmedi. ${
                  estimatedLevel ? `Yalnızca ${estimatedLevel} seviyesindeki ` : 'Yalnızca '
                }seviye tespit sınavları atanabilir.`}
          </div>

          <p className="text-sm font-bold text-slate-700 mb-2">
            Lütfen atanacak sınav veya modülleri seçin:
          </p>

          <div className="flex flex-col gap-3">
            {eligibleExams.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-500 italic">
                {hasConfirmedLevel
                  ? `${confirmedLevel} seviyesinde atanabilir modül sınavı bulunmuyor.`
                  : `${estimatedLevel || 'Uygun'} seviyede seviye tespit sınavı bulunmuyor.`}
              </div>
            ) : (
              eligibleExams.map((exam) => (
                <label
                  key={exam.id}
                  className={`flex items-center gap-3 p-4 border rounded-xl transition-all cursor-pointer ${
                    selectedExamIds.includes(exam.id)
                      ? 'bg-indigo-50 border-indigo-200'
                      : 'bg-white border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <input
                    type="checkbox"
                    className="w-5 h-5 text-indigo-600 rounded focus:ring-indigo-500 border-slate-300"
                    checked={selectedExamIds.includes(exam.id)}
                    onChange={(e) => onToggleExam(exam.id, e.target.checked)}
                  />
                  <div className="flex flex-col">
                    <span className="text-sm font-bold text-slate-800">{exam.title}</span>
                    <span className="text-xs text-slate-500">
                      {exam.exam_type_display} - {exam.level || 'Ortak'} Seviye
                    </span>
                  </div>
                </label>
              ))
            )}
          </div>

          <div className="pt-4 border-t border-slate-100 flex justify-end gap-3 mt-6">
            <button
              type="button"
              onClick={onClose}
              className="px-6 py-3 bg-white border border-slate-300 text-slate-700 font-bold rounded-xl hover:bg-slate-50 transition-colors"
            >
              İptal
            </button>
            <button
              type="submit"
              className="px-8 py-3 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-xl shadow-md hover:shadow-lg hover:-translate-y-0.5 transition-all flex items-center gap-2"
            >
              <CheckCircle className="w-5 h-5" />
              Atamayı Tamamla
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default AssignExamModal;
