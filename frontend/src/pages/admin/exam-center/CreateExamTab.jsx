import { Check, CheckCircle, Database, Search } from 'lucide-react';
import { CEFR_LEVELS } from '../../../utils/cefr';
import { LANGUAGE_OPTIONS } from '../../../utils/language';
import { EXAM_TYPE_LABELS, EXAM_TYPE_OPTIONS } from './examCenterHelpers';

/* eslint-disable react/prop-types */
const CreateExamTab = ({
  newExam,
  onChangeNewExam,
  isInstructor,
  dbLangValue,
  instructorLanguageLabel,
  selectedQuestionIds,
  onClearSelectedQuestions,
  onOpenQuestionSelector,
  onSubmit,
}) => (
  <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-8 max-w-4xl">
    <h3 className="text-xl font-bold text-slate-800 mb-6 border-b border-slate-100 pb-4">
      Yeni Sınav Oluştur
    </h3>

    <form onSubmit={onSubmit} className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="space-y-2">
          <label className="text-sm font-bold text-slate-700">Sınav Adı</label>
          <input
            type="text"
            required
            value={newExam.title}
            onChange={(e) => onChangeNewExam({ ...newExam, title: e.target.value })}
            placeholder="Örn: B1 Gramer Sınavı"
            className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-indigo-500 outline-none text-slate-800"
          />
        </div>

        <div className="space-y-2">
          <label className="text-sm font-bold text-slate-700">Sınav Türü</label>
          <select
            required
            value={newExam.exam_type}
            onChange={(e) => {
              onChangeNewExam({ ...newExam, exam_type: e.target.value });
              onClearSelectedQuestions();
            }}
            className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-indigo-500 outline-none text-slate-800 bg-white"
          >
            {EXAM_TYPE_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-2">
          <label className="text-sm font-bold text-slate-700">Hedef Seviye</label>
          <select
            value={newExam.level}
            onChange={(e) => onChangeNewExam({ ...newExam, level: e.target.value })}
            className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-indigo-500 outline-none text-slate-800 bg-white"
          >
            <option value="">Seviye Seçiniz</option>
            {CEFR_LEVELS.map((l) => (
              <option key={l} value={l}>
                {l} Seviyesi
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-2">
          <label className="text-sm font-bold text-slate-700 block">
            Sınav Dili{' '}
            {isInstructor && <span className="text-slate-400 text-xs">(Branşınız Sebebiyle Sabitlendi)</span>}
          </label>
          <select
            required={!isInstructor}
            value={newExam.language}
            disabled={isInstructor}
            onChange={(e) => {
              onChangeNewExam({ ...newExam, language: e.target.value });
              onClearSelectedQuestions();
            }}
            className={`w-full px-4 py-3 border border-slate-300 rounded-xl outline-none ${
              isInstructor
                ? 'bg-slate-100 cursor-not-allowed text-slate-700 font-medium'
                : 'bg-white text-slate-800 focus:ring-2 focus:ring-indigo-500'
            }`}
          >
            {isInstructor ? (
              <option value={dbLangValue}>
                {instructorLanguageLabel} (Branşınız Sebebiyle Sabitlendi)
              </option>
            ) : (
              <>
                <option value="">Sınav Dilini Seçiniz</option>
                {LANGUAGE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </>
            )}
          </select>
        </div>

        <div className="space-y-2">
          <label className="text-sm font-bold text-slate-700">Geçme Notu</label>
          <input
            type="number"
            required
            min="0"
            max="100"
            value={newExam.passing_score || ''}
            onChange={(e) => onChangeNewExam({ ...newExam, passing_score: parseInt(e.target.value, 10) || '' })}
            className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-indigo-500 outline-none text-slate-800"
          />
        </div>

        <div className="space-y-2">
          <label className="text-sm font-bold text-slate-700">Süre (Dakika)</label>
          <input
            type="number"
            required
            min="1"
            value={newExam.duration || ''}
            onChange={(e) => onChangeNewExam({ ...newExam, duration: parseInt(e.target.value, 10) || '' })}
            className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:ring-2 focus:ring-indigo-500 outline-none text-slate-800"
          />
        </div>
      </div>

      <div className="mt-8 pt-6 border-t border-slate-100">
        <label className="block text-sm font-bold text-slate-700 mb-3">Sınav Soruları</label>

        {selectedQuestionIds.length > 0 && (
          <div className="mb-4 px-4 py-3 bg-indigo-50 border border-indigo-100 rounded-xl flex items-center justify-between">
            <span className="text-sm font-bold text-indigo-700">
              <Check className="w-4 h-4 inline mr-1" /> {selectedQuestionIds.length} soru seçildi
            </span>
            <button
              type="button"
              onClick={onClearSelectedQuestions}
              className="text-xs text-indigo-500 hover:text-indigo-700 font-bold"
            >
              Temizle
            </button>
          </div>
        )}

        <div className="w-full border-2 border-dashed border-slate-300 rounded-xl p-10 flex flex-col items-center justify-center text-center hover:bg-slate-50 transition-all group">
          <div className="w-14 h-14 bg-indigo-50 rounded-full flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
            <Database className="w-6 h-6 text-indigo-600" />
          </div>
          <h4 className="text-lg font-bold text-slate-800 mb-1">Havuzdan Soru Seç</h4>
          <p className="text-sm text-slate-500 max-w-sm">
            Soru havuzundan bu sınava eklemek istediğiniz soruları manuel olarak seçin.
            {newExam.exam_type !== 'PLACEMENT' && (
              <>
                <br />
                Sadece <strong>{EXAM_TYPE_LABELS[newExam.exam_type]}</strong> türündeki sorular listelenecektir.
              </>
            )}
          </p>
          <div className="mt-6">
            <button
              type="button"
              onClick={onOpenQuestionSelector}
              disabled={isInstructor && !dbLangValue}
              className="px-6 py-3 bg-indigo-600 text-white font-bold rounded-lg hover:bg-indigo-700 disabled:bg-slate-300 disabled:cursor-not-allowed transition-colors shadow-md flex items-center gap-2"
            >
              <Search className="w-4 h-4" /> Havuzdan Soru Seç
            </button>
          </div>
        </div>
      </div>

      <div className="pt-6 flex justify-end">
        <button
          type="submit"
          className="px-8 py-3.5 bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded-xl shadow-[0_4px_14px_0_rgba(5,150,105,0.39)] hover:-translate-y-0.5 transition-all flex items-center gap-2"
        >
          <CheckCircle className="w-5 h-5" /> Sınavı Oluştur
        </button>
      </div>
    </form>
  </div>
);

export default CreateExamTab;
