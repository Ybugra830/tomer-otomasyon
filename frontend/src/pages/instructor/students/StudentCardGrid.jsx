import { BarChart2, CheckSquare, FileBadge2, Paperclip } from 'lucide-react';
import { normalizeLevel } from '../../../utils/cefr';

/* eslint-disable react/prop-types */
const StudentCardGrid = ({
  students,
  onOpenAnalysis,
  onOpenExamAssign,
  onOpenTaskModal,
  onOpenCertificateModal,
}) => (
  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
    {students.length === 0 ? (
      <div className="lg:col-span-2 bg-yellow-50 text-yellow-800 p-8 rounded-2xl border border-yellow-200 text-center font-semibold">
        Bu branşa kayıtlı henüz bir öğrenci bulunmamaktadır.
      </div>
    ) : (
      students.map((student) => {
        const estimatedLevel = normalizeLevel(
          student.tahmini_seviye || student.estimated_level || student.level,
        );
        const confirmedLevel = normalizeLevel(student.kesinlesmis_seviye);

        return (
          <div
            key={student.id}
            className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6 flex flex-col justify-between hover:shadow-md transition-shadow"
          >
            <div className="flex items-start justify-between mb-6">
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-full bg-indigo-100 flex items-center justify-center text-indigo-700 font-bold text-xl uppercase">
                  {(student.ad?.charAt(0) || '') + (student.soyad?.charAt(0) || '')}
                </div>
                <div>
                  <h3 className="text-lg font-bold text-slate-800">
                    {student.ad} {student.soyad}
                  </h3>
                  <div className="mt-1 flex flex-wrap gap-2 text-xs font-bold">
                    <span className="rounded-md bg-slate-100 px-2.5 py-1 text-slate-600">
                      Tahmini: {estimatedLevel || 'Belirlenmedi'}
                    </span>
                    <span
                      className={`rounded-md px-2.5 py-1 ${
                        student.kesinlesmis_seviye
                          ? 'bg-emerald-100 text-emerald-700'
                          : 'bg-amber-100 text-amber-700'
                      }`}
                    >
                      Kesinleşmiş: {confirmedLevel || 'Belirlenmedi'}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 mt-auto">
              <button
                onClick={() => onOpenAnalysis(student)}
                className="flex-1 flex justify-center items-center gap-2 px-4 py-2.5 bg-blue-50 text-blue-700 hover:bg-blue-600 hover:text-white font-bold rounded-xl transition-colors text-sm"
              >
                <BarChart2 className="w-4 h-4" />
                Analiz
              </button>
              <button
                onClick={() => onOpenExamAssign(student)}
                className="flex-1 flex justify-center items-center gap-2 px-4 py-2.5 bg-indigo-50 text-indigo-700 hover:bg-indigo-600 hover:text-white font-bold rounded-xl transition-colors text-sm"
              >
                <CheckSquare className="w-4 h-4" />
                Sınav Ata
              </button>
              <button
                onClick={() => onOpenTaskModal(student)}
                className="flex-1 flex justify-center items-center gap-2 px-4 py-2.5 bg-emerald-50 text-emerald-700 hover:bg-emerald-600 hover:text-white font-bold rounded-xl transition-colors text-sm"
              >
                <Paperclip className="w-4 h-4" />
                Görev
              </button>
              <button
                type="button"
                onClick={() => onOpenCertificateModal(student)}
                disabled={!confirmedLevel}
                title={
                  confirmedLevel
                    ? 'Sertifika yükle'
                    : 'Önce öğrencinin seviyesi kesinleşmelidir'
                }
                className="flex justify-center items-center gap-2 px-4 py-2.5 bg-amber-50 text-amber-700 hover:bg-amber-600 hover:text-white font-bold rounded-xl transition-colors text-sm disabled:cursor-not-allowed disabled:opacity-45 disabled:hover:bg-amber-50 disabled:hover:text-amber-700"
              >
                <FileBadge2 className="w-4 h-4" />
                Sertifika Ata
              </button>
            </div>
          </div>
        );
      })
    )}
  </div>
);

export default StudentCardGrid;
