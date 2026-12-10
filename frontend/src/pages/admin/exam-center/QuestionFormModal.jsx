import { AlertCircle, Loader2, Upload, X } from 'lucide-react';
import { CEFR_LEVELS } from '../../../utils/cefr';
import { LANGUAGE_OPTIONS } from '../../../utils/language';
import { QUESTION_TYPE_OPTIONS } from './examCenterHelpers';

/* eslint-disable react/prop-types */
const QuestionFormModal = ({
  isOpen,
  isEditing,
  formData,
  onChange,
  audioFile,
  onAudioFileChange,
  isInstructor,
  dbLangValue,
  instructorLanguageLabel,
  saving,
  onSubmit,
  onClose,
}) => {
  if (!isOpen) return null;

  const needsOptions = !['WRITING', 'SPEAKING'].includes(formData.question_type);

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-900/50 backdrop-blur-sm p-4">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl max-h-[85vh] overflow-y-auto">
        <div className="flex justify-between items-center p-6 border-b border-slate-200 sticky top-0 bg-white z-10">
          <h3 className="text-xl font-bold text-slate-800">
            {isEditing ? 'Soruyu Düzenle' : 'Yeni Soru Ekle'}
          </h3>
          <button
            type="button"
            onClick={onClose}
            disabled={saving}
            className="text-slate-400 hover:text-slate-600"
            aria-label="Kapat"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        <form onSubmit={onSubmit} className="p-6 space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">
                Soru Dili{' '}
                {isInstructor && <span className="text-slate-400 text-xs">(Branşınız Sebebiyle Sabitlendi)</span>}
              </label>
              <select
                required={!isInstructor}
                value={formData.language}
                disabled={isInstructor}
                onChange={(e) => onChange({ ...formData, language: e.target.value })}
                className={`w-full px-4 py-2.5 border border-slate-300 rounded-lg outline-none ${
                  isInstructor
                    ? 'bg-slate-100 cursor-not-allowed text-slate-700 font-medium'
                    : 'bg-white focus:ring-2 focus:ring-indigo-500'
                }`}
              >
                {isInstructor ? (
                  <option value={dbLangValue}>
                    {instructorLanguageLabel} (Branşınız Sebebiyle Sabitlendi)
                  </option>
                ) : (
                  <>
                    <option value="">Dil Seçiniz</option>
                    {LANGUAGE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </>
                )}
              </select>
            </div>

            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">Seviye</label>
              <select
                required
                value={formData.level}
                onChange={(e) => onChange({ ...formData, level: e.target.value })}
                className="w-full px-4 py-2.5 border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-indigo-500 bg-white"
              >
                {CEFR_LEVELS.map((l) => (
                  <option key={l} value={l}>
                    {l}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">Soru Tipi</label>
              <select
                required
                value={formData.question_type}
                onChange={(e) => {
                  const val = e.target.value;
                  onChange({ ...formData, question_type: val, is_reading: val === 'READING' });
                }}
                className="w-full px-4 py-2.5 border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-indigo-500 bg-white"
              >
                {QUESTION_TYPE_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-sm font-bold text-slate-700 mb-1">Soru Metni</label>
            <textarea
              rows="2"
              required
              value={formData.text}
              onChange={(e) => onChange({ ...formData, text: e.target.value })}
              className="w-full px-4 py-3 border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-indigo-500"
              placeholder="Soruyu buraya girin..."
            />
          </div>

          {formData.question_type === 'READING' && (
            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">Okuma Parçası (Paragraf)</label>
              <textarea
                rows="4"
                value={formData.reading_text}
                onChange={(e) => onChange({ ...formData, reading_text: e.target.value })}
                className="w-full px-4 py-3 border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-emerald-500"
                placeholder="Uzun okuma parçasını buraya girin..."
              />
            </div>
          )}

          {formData.question_type === 'LISTENING' && (
            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">
                Ses Dosyası (MP3/WAV){isEditing ? ' — Değiştirmek için yeni dosya seçin' : ''}
              </label>
              <div className="flex items-center gap-3">
                <label className="flex items-center gap-2 px-5 py-3 bg-amber-50 border-2 border-dashed border-amber-300 rounded-xl cursor-pointer hover:bg-amber-100 transition-colors flex-grow">
                  <Upload className="w-5 h-5 text-amber-600" />
                  <span className="text-sm font-bold text-amber-700">
                    {audioFile ? audioFile.name : 'Dosya seç veya sürükle...'}
                  </span>
                  <input
                    type="file"
                    accept=".mp3,.wav,.ogg,audio/*"
                    className="hidden"
                    onChange={(e) => onAudioFileChange(e.target.files?.[0] || null)}
                  />
                </label>
                {audioFile && (
                  <button
                    type="button"
                    onClick={() => onAudioFileChange(null)}
                    className="p-2 text-red-500 hover:bg-red-50 rounded-lg"
                  >
                    <X className="w-5 h-5" />
                  </button>
                )}
              </div>
            </div>
          )}

          {needsOptions ? (
            <>
              <div className="grid grid-cols-2 gap-4">
                {['A', 'B', 'C', 'D'].map((opt) => (
                  <div key={opt}>
                    <label className="block text-sm font-bold text-slate-700 mb-1">{opt} Şıkkı</label>
                    <input
                      type="text"
                      required
                      value={formData[`option_${opt.toLowerCase()}`]}
                      onChange={(e) => onChange({ ...formData, [`option_${opt.toLowerCase()}`]: e.target.value })}
                      className="w-full px-4 py-2.5 border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                ))}
              </div>
              <div>
                <label className="block text-sm font-bold text-slate-700 mb-1">Doğru Cevap</label>
                <select
                  required
                  value={formData.correct_answer}
                  onChange={(e) => onChange({ ...formData, correct_answer: e.target.value })}
                  className="w-full px-4 py-2.5 border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-indigo-500 bg-white"
                >
                  {['A', 'B', 'C', 'D'].map((o) => (
                    <option key={o} value={o}>
                      {o}
                    </option>
                  ))}
                </select>
              </div>
            </>
          ) : (
            <div className="bg-rose-50 border border-rose-200 rounded-xl p-4 flex items-start gap-3">
              <AlertCircle className="w-5 h-5 text-rose-500 shrink-0 mt-0.5" />
              <p className="text-sm text-rose-700">
                {formData.question_type === 'WRITING' ? 'Yazma' : 'Konuşma'} sorularında çoktan seçmeli şıklar yoktur.
                Öğrenci açık uçlu cevap verecektir.
              </p>
            </div>
          )}

          <div className="pt-4 flex justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              disabled={saving}
              className="px-5 py-2.5 text-slate-600 font-bold hover:bg-slate-100 rounded-lg"
            >
              İptal
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-6 py-2.5 bg-indigo-600 text-white font-bold rounded-lg hover:bg-indigo-700 disabled:opacity-50 shadow-sm flex items-center gap-2"
            >
              {saving && <Loader2 className="w-4 h-4 animate-spin" />}
              {isEditing ? 'Güncelle' : 'Kaydet'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default QuestionFormModal;
