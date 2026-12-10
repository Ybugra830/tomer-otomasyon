import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import { api, getStoredAccessToken } from '../../services/api';
import { EXAM_DRAFT_STORAGE_PREFIX } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { useExperimentLogger } from '../../hooks/useExperimentLogger';
import {
    Loader2,
    ChevronRight,
    AlertCircle,
    Clock,
    Volume2,
    BookOpen,
    RefreshCw,
    CheckCircle2,
    Send,
    X,
} from 'lucide-react';
import AuthenticatedAudioPlayer from '../../components/AuthenticatedAudioPlayer';

const buildDraftStorageKey = (userKey, assignmentKey) =>
    `${EXAM_DRAFT_STORAGE_PREFIX}${userKey}_${assignmentKey}`;

const readDraft = (key) => {
    try {
        if (!key || typeof sessionStorage === 'undefined') return null;
        const raw = sessionStorage.getItem(key);
        if (!raw) return null;
        const parsed = JSON.parse(raw);
        return parsed && typeof parsed === 'object' ? parsed : null;
    } catch {
        return null;
    }
};

const writeDraft = (key, payload) => {
    try {
        if (!key || typeof sessionStorage === 'undefined') return;
        sessionStorage.setItem(key, JSON.stringify(payload));
    } catch {
        // Depolama kısıtlı ortamlarda sessizce devam edilir.
    }
};

const removeDraft = (key) => {
    try {
        if (!key || typeof sessionStorage === 'undefined') return;
        sessionStorage.removeItem(key);
    } catch {
        // Sessizce devam edilir.
    }
};

const isAnswerFilled = (val) => {
    if (val === null || val === undefined) return false;
    return String(val).trim().length > 0;
};

const ExamPlayer = () => {
    const { id } = useParams();
    const navigate = useNavigate();
    const location = useLocation();
    const { user, retrySession } = useAuth();
    const { startTask, finishTask, markTechnicalInterruption, getStartedAt } =
        useExperimentLogger({ taskCode: 'G2' });

    const authUser = user?.user || user;
    const userKey = authUser?.id || authUser?.username || 'student';

    const [exam, setExam] = useState(null);
    const [assignmentId, setAssignmentId] = useState(location.state?.assignmentId || null);
    const [questions, setQuestions] = useState([]);
    const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
    const [answers, setAnswers] = useState({});
    const [isLoading, setIsLoading] = useState(true);
    const [loadError, setLoadError] = useState('');
    const [submitError, setSubmitError] = useState('');
    const [isSubmitting, setIsSubmitting] = useState(false);
    const [showConfirmModal, setShowConfirmModal] = useState(false);
    const [timeLeft, setTimeLeft] = useState(null);
    const [timerReady, setTimerReady] = useState(false);

    const answersRef = useRef({});
    const currentIndexRef = useRef(0);
    const deadlineAtRef = useRef(null);
    const draftKeyRef = useRef('');
    const assignmentIdRef = useRef(location.state?.assignmentId || null);
    const isSubmittingRef = useRef(false);
    const hasSubmittedRef = useRef(false);
    const isMountedRef = useRef(true);
    const timerRef = useRef(null);
    const handleSubmitExamRef = useRef(null);

    const persistDraft = useCallback((overrides = {}) => {
        if (!draftKeyRef.current || hasSubmittedRef.current) return;
        const remaining =
            overrides.remainingSeconds !== undefined
                ? overrides.remainingSeconds
                : deadlineAtRef.current
                  ? Math.max(0, Math.ceil((deadlineAtRef.current - Date.now()) / 1000))
                  : null;

        writeDraft(draftKeyRef.current, {
            examId: Number(id),
            assignmentId: assignmentIdRef.current,
            answers: overrides.answers ?? answersRef.current,
            currentQuestionIndex:
                overrides.currentQuestionIndex ?? currentIndexRef.current,
            remainingSeconds: remaining,
            deadlineAt: overrides.deadlineAt ?? deadlineAtRef.current,
            g2StartedAt: getStartedAt(),
            updatedAt: Date.now(),
        });
    }, [id, getStartedAt]);

    useEffect(() => {
        isMountedRef.current = true;
        return () => {
            isMountedRef.current = false;
            if (timerRef.current) {
                clearInterval(timerRef.current);
                timerRef.current = null;
            }
        };
    }, []);

    useEffect(() => {
        let isFetchActive = true;
        setIsLoading(true);
        setLoadError('');
        setSubmitError('');
        setTimerReady(false);
        setTimeLeft(null);
        hasSubmittedRef.current = false;

        const fetchExamData = async () => {
            if (hasSubmittedRef.current) return;
            try {
                const token = getStoredAccessToken();
                if (!token) {
                    throw new Error('Oturum bilgisi bulunamadı. Lütfen tekrar giriş yapın.');
                }

                const response = await api.get(`exams/student/get-exam-questions/${id}/`);
                const responseData = response?.data;
                if (!responseData || typeof responseData !== 'object' || !responseData.exam) {
                    throw new TypeError('Sınav API yanıtı beklenen formatta değil.');
                }

                if (!isFetchActive || !isMountedRef.current) return;

                const resolvedAssignmentId =
                    responseData.assignment_id ??
                    location.state?.assignmentId ??
                    `exam_${responseData.exam.id}`;
                assignmentIdRef.current = responseData.assignment_id ?? location.state?.assignmentId ?? null;
                setAssignmentId(assignmentIdRef.current);

                const resolvedDraftKey = buildDraftStorageKey(userKey, resolvedAssignmentId);
                draftKeyRef.current = resolvedDraftKey;

                setExam(responseData.exam);
                const fetchedQuestions = Array.isArray(responseData.questions)
                    ? responseData.questions
                    : [];
                // Doğru cevapların istemci tarafında asla tutulmaması için temizleme
                const sanitizedQuestions = fetchedQuestions.map((q) => {
                    const safeQ = { ...q };
                    delete safeQ.correct_answer;
                    return safeQ;
                });
                setQuestions(sanitizedQuestions);

                const existingDraft = readDraft(resolvedDraftKey);
                const restoredAnswers =
                    existingDraft?.answers && typeof existingDraft.answers === 'object'
                        ? existingDraft.answers
                        : {};
                answersRef.current = restoredAnswers;
                setAnswers(restoredAnswers);

                const maxIdx = Math.max(0, sanitizedQuestions.length - 1);
                const restoredIdx = Number.isInteger(existingDraft?.currentQuestionIndex)
                    ? Math.min(Math.max(0, existingDraft.currentQuestionIndex), maxIdx)
                    : 0;
                currentIndexRef.current = restoredIdx;
                setCurrentQuestionIndex(restoredIdx);

                startTask({
                    taskCode: 'G2',
                    startedAt: existingDraft?.g2StartedAt || undefined,
                });

                const durationMinutes = Number(responseData.exam.duration);
                if (Number.isFinite(durationMinutes) && durationMinutes > 0 && sanitizedQuestions.length > 0) {
                    const fullSeconds = Math.round(durationMinutes * 60);
                    let initialSeconds = fullSeconds;
                    let resolvedDeadline = Date.now() + fullSeconds * 1000;

                    if (
                        Number.isFinite(existingDraft?.deadlineAt) &&
                        existingDraft.deadlineAt > Date.now()
                    ) {
                        const diffSec = Math.ceil((existingDraft.deadlineAt - Date.now()) / 1000);
                        initialSeconds = Math.max(1, Math.min(fullSeconds, diffSec));
                        resolvedDeadline = existingDraft.deadlineAt;
                    } else if (
                        Number.isFinite(existingDraft?.remainingSeconds) &&
                        existingDraft.remainingSeconds > 0
                    ) {
                        initialSeconds = Math.min(
                            fullSeconds,
                            Math.floor(existingDraft.remainingSeconds)
                        );
                        resolvedDeadline = Date.now() + initialSeconds * 1000;
                    }

                    deadlineAtRef.current = resolvedDeadline;
                    setTimeLeft(initialSeconds);
                    setTimerReady(true);
                    writeDraft(resolvedDraftKey, {
                        examId: Number(id),
                        assignmentId: assignmentIdRef.current,
                        answers: restoredAnswers,
                        currentQuestionIndex: restoredIdx,
                        remainingSeconds: initialSeconds,
                        deadlineAt: resolvedDeadline,
                        g2StartedAt: getStartedAt(),
                        updatedAt: Date.now(),
                    });
                }
            } catch (err) {
                console.error(err);
                if (isFetchActive && isMountedRef.current) {
                    setLoadError(
                        err.response?.data?.error ||
                        err.response?.data?.detail ||
                        err.message ||
                        'Sınav verileri yüklenirken bir sorun oluştu.'
                    );
                }
            } finally {
                if (isFetchActive && isMountedRef.current) {
                    setIsLoading(false);
                }
            }
        };

        fetchExamData();

        return () => {
            isFetchActive = false;
        };
    }, [id, userKey, location.state?.assignmentId, startTask, getStartedAt]);

    // Timer logic — yalnızca exam.duration yüklendikten ve timerReady=true olduktan sonra çalışır
    useEffect(() => {
        if (!timerReady || isLoading || loadError || hasSubmittedRef.current) {
            return undefined;
        }
        if (timerRef.current) {
            clearInterval(timerRef.current);
            timerRef.current = null;
        }

        timerRef.current = setInterval(() => {
            setTimeLeft((prev) => {
                if (prev === null || prev === undefined) return prev;
                if (prev <= 1) {
                    if (timerRef.current) {
                        clearInterval(timerRef.current);
                        timerRef.current = null;
                    }
                    persistDraft({ remainingSeconds: 0 });
                    setTimeout(
                        () => handleSubmitExamRef.current?.({ skipConfirm: true, isAutoSubmit: true }),
                        0
                    );
                    return 0;
                }
                const nextSec = prev - 1;
                persistDraft({ remainingSeconds: nextSec });
                return nextSec;
            });
        }, 1000);

        return () => {
            if (timerRef.current) {
                clearInterval(timerRef.current);
                timerRef.current = null;
            }
        };
    }, [timerReady, isLoading, loadError, persistDraft]);

    const formatTime = (seconds) => {
        if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) {
            return '--:--';
        }
        const safeSeconds = Math.max(0, Math.floor(seconds));
        const m = Math.floor(safeSeconds / 60);
        const s = safeSeconds % 60;
        return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
    };

    const handleOptionSelect = (option) => {
        const qId = questions[currentQuestionIndex].id;
        setSubmitError('');
        setAnswers((prev) => {
            const nextAnswers = { ...prev, [qId]: option };
            answersRef.current = nextAnswers;
            persistDraft({ answers: nextAnswers });
            return nextAnswers;
        });
    };

    const handleNext = () => {
        if (currentQuestionIndex < questions.length - 1) {
            const nextIdx = currentQuestionIndex + 1;
            currentIndexRef.current = nextIdx;
            setCurrentQuestionIndex(nextIdx);
            persistDraft({ currentQuestionIndex: nextIdx });
        } else {
            setShowConfirmModal(true);
        }
    };

    const handlePrev = () => {
        if (currentQuestionIndex > 0) {
            const prevIdx = currentQuestionIndex - 1;
            currentIndexRef.current = prevIdx;
            setCurrentQuestionIndex(prevIdx);
            persistDraft({ currentQuestionIndex: prevIdx });
        }
    };

    const handleSubmitExam = async ({ skipConfirm = false, isAutoSubmit = false } = {}) => {
        if (!skipConfirm) {
            setShowConfirmModal(true);
            return;
        }
        if (isSubmittingRef.current || hasSubmittedRef.current) return;

        setShowConfirmModal(false);
        isSubmittingRef.current = true;
        setIsSubmitting(true);
        setSubmitError('');

        const answersList = Object.keys(answersRef.current).map((qId) => ({
            question_id: parseInt(qId, 10),
            selected_option: answersRef.current[qId],
        }));

        const submitEndpoint = assignmentIdRef.current
            ? `exams/submit-static-exam/${id}/${assignmentIdRef.current}/`
            : `exams/submit-static-exam/${id}/`;

        try {
            await api.post(submitEndpoint, {
                answers: answersList,
            });
            hasSubmittedRef.current = true;
            if (timerRef.current) {
                clearInterval(timerRef.current);
                timerRef.current = null;
            }
            removeDraft(draftKeyRef.current);

            await finishTask({
                taskCode: 'G2',
                actionType: 'EXAM_SUBMIT_UI',
                targetType: 'StudentExamAssignment',
                targetId: assignmentIdRef.current || id,
                isSuccess: true,
                metadata: {
                    exam_id: Number(id),
                    answered_count: answersList.filter((item) => isAnswerFilled(item.selected_option)).length,
                    total_questions: questions.length,
                    is_auto_submit: Boolean(isAutoSubmit),
                },
            });

            alert('Sınavınız başarıyla tamamlandı.');
            navigate('/sinav-sonuclari', { replace: true });
            if (typeof retrySession === 'function') {
                retrySession({ silent: true });
            }
        } catch (err) {
            console.error(err);
            isSubmittingRef.current = false;
            // Bağlantı kopması veya HTTP hatasında cevaplar ve sessionStorage taslağı ASLA silinmez
            persistDraft();
            const isNetworkError = !err.response;
            await markTechnicalInterruption(
                isNetworkError ? 'NETWORK_DISCONNECT' : `HTTP_${err.response.status}`,
                {
                    taskCode: 'G2',
                    targetType: 'StudentExamAssignment',
                    targetId: assignmentIdRef.current || id,
                    metadata: {
                        exam_id: Number(id),
                        answered_count: answersList.length,
                    },
                }
            );
            if (isMountedRef.current) {
                setSubmitError(
                    err.response?.data?.error ||
                    err.response?.data?.detail ||
                    (isNetworkError
                        ? 'Bağlantı koptu! Cevaplarınız güvenle saklandı. İnternet bağlantınızı kontrol edip "Tekrar Gönder" butonuna tıklayabilirsiniz.'
                        : 'Sınav gönderilirken sunucu hatası oluştu. Cevaplarınız korundu, lütfen tekrar gönderin.')
                );
                setIsSubmitting(false);
            }
        }
    };

    handleSubmitExamRef.current = handleSubmitExam;

    if (isLoading) {
        return (
            <div className="w-full flex items-center justify-center min-h-[50vh]">
                <div className="text-center">
                    <Loader2 className="w-12 h-12 text-indigo-600 animate-spin mx-auto mb-4" />
                    <h2 className="text-xl font-bold text-slate-800">Sınav Yükleniyor...</h2>
                </div>
            </div>
        );
    }

    if (loadError || !exam || questions.length === 0) {
        return (
            <div className="w-full max-w-3xl mx-auto flex items-center justify-center min-h-[50vh]">
                <div className="text-center p-8 bg-white rounded-2xl shadow-lg border border-red-100">
                    <AlertCircle className="w-16 h-16 text-red-500 mx-auto mb-4" />
                    <h2 className="text-xl font-bold text-slate-800 mb-2">Başarısız</h2>
                    <p className="text-slate-600 mb-6">{loadError || 'Bu sınavda henüz soru bulunmuyor.'}</p>
                    <button
                        onClick={() => navigate('/ogrenci-panel')}
                        className="px-6 py-3 bg-slate-800 text-white rounded-xl font-bold"
                    >
                        Geri Dön
                    </button>
                </div>
            </div>
        );
    }

    const currentQuestion = questions[currentQuestionIndex];
    const isLastQuestion = currentQuestionIndex === questions.length - 1;
    const currentQId = currentQuestion.id;
    const selectedOption = answers[currentQId];
    const isListening = currentQuestion.question_type === 'LISTENING' && currentQuestion.audio_file;
    const answeredCount = questions.filter((q) => isAnswerFilled(answers[q.id])).length;
    const unansweredCount = questions.length - answeredCount;

    return (
        <div className="w-full max-w-5xl mx-auto flex flex-col h-[88vh] bg-white rounded-2xl shadow-xl overflow-hidden border border-slate-200 relative">
            {/* Top Bar */}
            <div className="bg-white border-b border-slate-200 shrink-0">
                <div className="h-1.5 bg-slate-100">
                    <div
                        className="h-full bg-gradient-to-r from-indigo-500 to-violet-500 transition-all rounded-r-full"
                        style={{ width: `${((currentQuestionIndex + 1) / questions.length) * 100}%` }}
                    />
                </div>
                <div className="px-6 py-4 flex flex-wrap justify-between items-center gap-3">
                    <div>
                        <h1 className="font-bold text-slate-800 text-lg">{exam.title}</h1>
                        <p className="text-sm text-slate-500">
                            Soru {currentQuestionIndex + 1} / {questions.length} · Yanıtlanan: {answeredCount}/{questions.length}
                            {assignmentId ? ` · Atama #${assignmentId}` : ''}
                        </p>
                    </div>
                    <div className="flex items-center gap-3">
                        <div
                            className={`flex items-center gap-2 px-4 py-2 rounded-lg font-bold border ${
                                timeLeft !== null && timeLeft < 300
                                    ? 'bg-red-50 text-red-600 border-red-200 animate-pulse'
                                    : 'bg-slate-50 text-slate-700 border-slate-200'
                            }`}
                        >
                            <Clock className="w-4 h-4" />
                            {formatTime(timeLeft)}
                        </div>
                        <button
                            type="button"
                            onClick={() => setShowConfirmModal(true)}
                            disabled={isSubmitting}
                            className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-bold transition-colors disabled:opacity-50"
                        >
                            Sınavı Bitir
                        </button>
                    </div>
                </div>

                {/* Bağlantı Kopması / Gönderim Hatası Koruması Bandı */}
                {submitError && (
                    <div className="mx-6 mb-4 p-4 rounded-xl bg-rose-50 border border-rose-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                        <div className="flex items-start gap-2.5 text-rose-800 text-sm font-semibold">
                            <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
                            <span>{submitError}</span>
                        </div>
                        <button
                            type="button"
                            onClick={() => handleSubmitExam({ skipConfirm: true })}
                            disabled={isSubmitting}
                            className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-sm font-bold shrink-0 transition-colors disabled:opacity-50"
                        >
                            <RefreshCw className={`w-4 h-4 ${isSubmitting ? 'animate-spin' : ''}`} />
                            {isSubmitting ? 'Gönderiliyor...' : 'Tekrar Gönder'}
                        </button>
                    </div>
                )}
            </div>

            {/* Main Content Area */}
            <div className="flex-grow flex flex-col md:flex-row overflow-hidden">
                {/* Reading Panel */}
                {currentQuestion.is_reading && currentQuestion.reading_text && (
                    <div className="md:w-1/2 p-6 bg-emerald-50/30 md:border-r border-slate-200 overflow-y-auto">
                        <div className="flex items-center gap-2 mb-4">
                            <BookOpen className="w-5 h-5 text-emerald-600" />
                            <h3 className="font-bold text-emerald-800">Okuma Parçası</h3>
                        </div>
                        <div className="bg-white rounded-xl p-5 border border-emerald-100">
                            <p className="text-slate-700 whitespace-pre-wrap">{currentQuestion.reading_text}</p>
                        </div>
                    </div>
                )}

                {/* Question Panel */}
                <div className={`p-6 md:p-8 bg-slate-50/50 overflow-y-auto flex flex-col ${currentQuestion.is_reading ? 'md:w-1/2' : 'w-full max-w-3xl mx-auto'}`}>
                    <h2 className="text-xl font-bold text-slate-800 mb-6">{currentQuestion.text}</h2>

                    {isListening && (
                        <div className="mb-6 bg-amber-50 rounded-xl p-4 flex items-center gap-4 border border-amber-200">
                            <Volume2 className="w-6 h-6 text-amber-600 shrink-0" />
                            <AuthenticatedAudioPlayer src={currentQuestion.audio_file} className="w-full h-10" preload="auto" />
                        </div>
                    )}

                    <div className="space-y-3 flex-grow">
                        {currentQuestion.question_type === 'WRITING' || (!currentQuestion.option_a && !currentQuestion.option_b) ? (
                            <textarea
                                className="w-full h-64 p-4 rounded-xl border-2 border-slate-200 focus:border-indigo-500 focus:outline-none focus:ring-4 focus:ring-indigo-500/20 bg-white text-slate-700 whitespace-pre-wrap resize-none transition-all"
                                placeholder="Kompozisyonunuzu veya cevabınızı buraya yazınız..."
                                value={answers[currentQuestion.id] || ''}
                                onChange={(e) => handleOptionSelect(e.target.value)}
                            />
                        ) : (
                            ['A', 'B', 'C', 'D'].map((opt) => {
                                const optText = currentQuestion[`option_${opt.toLowerCase()}`];
                                if (!optText) return null;
                                const isSelected = selectedOption === opt;

                                return (
                                    <button
                                        key={opt}
                                        type="button"
                                        onClick={() => handleOptionSelect(opt)}
                                        className={`w-full text-left p-4 rounded-xl border-2 transition-all flex items-start gap-4 ${isSelected ? 'border-indigo-500 bg-indigo-50 shadow-md' : 'border-slate-200 bg-white hover:border-indigo-300'}`}
                                    >
                                        <span className={`flex items-center justify-center w-8 h-8 rounded-lg font-bold shrink-0 ${isSelected ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-500'}`}>
                                            {opt}
                                        </span>
                                        <span className="text-slate-700 mt-0.5">{optText}</span>
                                    </button>
                                );
                            })
                        )}
                    </div>

                    <div className="mt-8 flex justify-between shrink-0">
                        <button
                            type="button"
                            onClick={handlePrev}
                            disabled={currentQuestionIndex === 0}
                            className="px-6 py-3 bg-white text-slate-600 border border-slate-200 rounded-xl font-bold disabled:opacity-50"
                        >
                            Önceki
                        </button>
                        <button
                            type="button"
                            onClick={handleNext}
                            disabled={isSubmitting}
                            className="px-8 py-3 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl font-bold flex items-center gap-2 disabled:opacity-50"
                        >
                            {isSubmitting ? 'Gönderiliyor...' : (isLastQuestion ? 'Sınavı Bitir' : 'Sonraki Soru')}
                            {!isLastQuestion && <ChevronRight className="w-5 h-5" />}
                        </button>
                    </div>
                </div>
            </div>

            {/* Sınav Gönderim Onay Penceresi */}
            {showConfirmModal && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
                    <div className="w-full max-w-md bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden">
                        <div className="px-6 py-4 bg-slate-50 border-b border-slate-100 flex items-center justify-between">
                            <div className="flex items-center gap-2.5">
                                <CheckCircle2 className="w-5 h-5 text-indigo-600" />
                                <h3 className="text-lg font-bold text-slate-800">Sınavı Göndermeyi Onayla</h3>
                            </div>
                            <button
                                type="button"
                                onClick={() => setShowConfirmModal(false)}
                                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/60"
                            >
                                <X className="w-5 h-5" />
                            </button>
                        </div>

                        <div className="p-6 space-y-4">
                            <p className="text-sm text-slate-600 leading-relaxed">
                                Sınavı gönderdikten sonra cevaplarınız üzerinde tekrar değişiklik yapamazsınız.
                            </p>
                            <div className="grid grid-cols-2 gap-3">
                                <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-100 text-center">
                                    <p className="text-xs font-semibold text-emerald-700">Yanıtlanan</p>
                                    <p className="text-2xl font-black text-emerald-800">{answeredCount}</p>
                                </div>
                                <div className="p-3 rounded-xl bg-amber-50 border border-amber-100 text-center">
                                    <p className="text-xs font-semibold text-amber-700">Boş Bırakılan</p>
                                    <p className="text-2xl font-black text-amber-800">{unansweredCount}</p>
                                </div>
                            </div>
                            {unansweredCount > 0 && (
                                <p className="text-xs font-semibold text-amber-700 bg-amber-50 border border-amber-200 rounded-lg p-3">
                                    Henüz yanıtlamadığınız {unansweredCount} soru bulunmaktadır. Yine de göndermek istiyor musunuz?
                                </p>
                            )}
                        </div>

                        <div className="px-6 py-4 bg-slate-50 border-t border-slate-100 flex justify-end gap-3">
                            <button
                                type="button"
                                onClick={() => setShowConfirmModal(false)}
                                disabled={isSubmitting}
                                className="px-4 py-2.5 rounded-xl border border-slate-300 bg-white text-slate-700 font-bold text-sm hover:bg-slate-100"
                            >
                                Sınava Dön
                            </button>
                            <button
                                type="button"
                                onClick={() => handleSubmitExam({ skipConfirm: true })}
                                disabled={isSubmitting}
                                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-sm shadow-sm disabled:opacity-50"
                            >
                                <Send className="w-4 h-4" />
                                {isSubmitting ? 'Gönderiliyor...' : 'Evet, Sınavı Gönder'}
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

export default ExamPlayer;
