import { Database, Music, X, Zap } from 'lucide-react';
import AuthenticatedAudioPlayer from '../../../components/AuthenticatedAudioPlayer';
import { formatLevelLabel } from '../../../utils/cefr';
import {
  EXAM_TYPE_LABELS,
  LanguageBadge,
  QuestionTypeBadge,
  getExamTypeBadgeClass,
} from './examCenterHelpers';

/* eslint-disable react/prop-types */
const ExamDetailModal = ({ isOpen, isLoading, examDetail, onClose }) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-900/50 backdrop-blur-sm p-4">
      <div className="relative bg-white rounded-2xl shadow-2xl w-full max-w-3xl max-h-[85vh] overflow-hidden flex flex-col">
        <button
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 z-20 p-2 bg-slate-100 text-slate-400 hover:text-slate-700 hover:bg-slate-200 rounded-full transition-all"
          aria-label="Kapat"
        >
          <X className="w-5 h-5" />
        </button>

        <div className="p-6 border-b border-slate-200 shrink-0 pr-16 bg-white z-10">
          <h3 className="text-xl font-bold text-slate-800">{examDetail?.exam?.title || 'Sınav İçeriği'}</h3>
          {examDetail?.exam && (
            <div className="flex flex-wrap items-center gap-2 mt-2">
              <LanguageBadge language={examDetail.exam.language} />
              <span className={`px-2.5 py-1 rounded-md text-xs font-bold ${getExamTypeBadgeClass(examDetail.exam.exam_type)}`}>
                {EXAM_TYPE_LABELS[examDetail.exam.exam_type] || examDetail.exam.exam_type_display}
              </span>
              <span className="px-2.5 py-1 bg-blue-100 text-blue-700 rounded-md text-xs font-bold">
                {formatLevelLabel(examDetail.exam.level)}
              </span>
            </div>
          )}
        </div>

        <div className="p-6 overflow-y-auto flex-grow">
          {isLoading ? (
            <div className="text-center py-10 text-slate-500 animate-pulse">Yükleniyor...</div>
          ) : !examDetail ? (
            <div className="text-center py-10 text-red-500">Veriler alınamadı.</div>
          ) : examDetail.is_adaptive ? (
            <div className="text-center py-10">
              <div className="w-16 h-16 bg-violet-100 rounded-full flex items-center justify-center mx-auto mb-4">
                <Zap className="w-8 h-8 text-violet-600" />
              </div>
              <h4 className="text-lg font-bold text-slate-800 mb-2">Adaptive (Dinamik) Sınav</h4>
              <p className="text-slate-500 max-w-md mx-auto">
                Bu sınav dinamik olduğu için sabit bir soru listesi yoktur. Sorular havuzdan öğrenciye özel çekilir.
              </p>
              <div className="mt-6 grid grid-cols-3 gap-4 max-w-sm mx-auto">
                <div className="bg-slate-50 rounded-lg p-3 text-center">
                  <div className="text-lg font-bold text-slate-800">{examDetail.exam?.duration}</div>
                  <div className="text-xs text-slate-500">Dakika</div>
                </div>
                <div className="bg-slate-50 rounded-lg p-3 text-center">
                  <div className="text-lg font-bold text-slate-800">{examDetail.exam?.total_questions}</div>
                  <div className="text-xs text-slate-500">Maks. Soru</div>
                </div>
                <div className="bg-slate-50 rounded-lg p-3 text-center">
                  <div className="text-lg font-bold text-slate-800">{formatLevelLabel(examDetail.exam?.level)}</div>
                  <div className="text-xs text-slate-500">Seviye</div>
                </div>
              </div>
            </div>
          ) : (
            <div>
              <p className="text-sm text-slate-500 font-medium mb-4">
                Toplam <strong className="text-slate-800">{examDetail.questions?.length || 0}</strong> soru
              </p>
              {examDetail.questions?.length === 0 ? (
                <div className="text-center py-10 text-slate-400">
                  <Database className="w-10 h-10 mx-auto mb-2 opacity-50" />
                  <p>Henüz soru eklenmemiş.</p>
                </div>
              ) : (
                <div className="space-y-3">
                  {examDetail.questions.map((q, idx) => (
                    <div key={q.id} className="bg-slate-50 rounded-xl p-4 border border-slate-100">
                      <div className="flex items-start gap-3">
                        <span className="w-7 h-7 bg-indigo-100 text-indigo-700 rounded-full flex items-center justify-center text-xs font-bold shrink-0 mt-0.5">
                          {idx + 1}
                        </span>
                        <div className="flex-grow min-w-0">
                          <p className="text-sm text-slate-800 font-medium mb-2">{q.text}</p>

                          {q.question_type === 'LISTENING' && q.audio_file && (
                            <div className="mb-3 bg-amber-50 border border-amber-200 rounded-xl p-3 flex items-center gap-3">
                              <div className="w-8 h-8 bg-amber-100 rounded-full flex items-center justify-center shrink-0">
                                <Music className="w-4 h-4 text-amber-600" />
                              </div>
                              <AuthenticatedAudioPlayer src={q.audio_file} className="w-full h-8" preload="metadata" />
                            </div>
                          )}

                          {q.is_reading && q.reading_text && (
                            <div className="mb-3 bg-emerald-50 border border-emerald-200 rounded-xl p-3">
                              <p className="text-xs font-bold text-emerald-700 mb-1">Okuma Parçası:</p>
                              <p className="text-xs text-emerald-800 leading-relaxed whitespace-pre-line">
                                {q.reading_text}
                              </p>
                            </div>
                          )}

                          {q.option_a && (
                            <div className="grid grid-cols-2 gap-2 text-xs">
                              {['A', 'B', 'C', 'D'].map((opt) => (
                                <div
                                  key={opt}
                                  className={`px-3 py-1.5 rounded-lg ${
                                    q.correct_answer === opt
                                      ? 'bg-emerald-100 text-emerald-800 font-bold border border-emerald-200'
                                      : 'bg-white text-slate-600 border border-slate-200'
                                  }`}
                                >
                                  <span className="font-bold mr-1">{opt})</span> {q[`option_${opt.toLowerCase()}`]}
                                </div>
                              ))}
                            </div>
                          )}
                          <div className="flex items-center gap-2 mt-2">
                            <span className="text-xs font-bold text-slate-400">{formatLevelLabel(q.level_ad)}</span>
                            <QuestionTypeBadge type={q.question_type} />
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="p-4 border-t border-slate-200 bg-slate-50 flex justify-end shrink-0">
          <button
            type="button"
            onClick={onClose}
            className="px-6 py-2 bg-slate-200 hover:bg-slate-300 text-slate-700 font-bold rounded-lg transition-all"
          >
            Kapat
          </button>
        </div>
      </div>
    </div>
  );
};

export default ExamDetailModal;
