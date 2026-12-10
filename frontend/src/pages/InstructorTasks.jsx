import { useCallback, useEffect, useState } from 'react';
import {
    AlertCircle, CheckSquare, Download, FileText, Headphones, Loader2,
    PlayCircle, RefreshCw, Target, Video,
} from 'lucide-react';
import StudentSidebar from '../components/StudentSidebar';
import { api } from '../services/api';
import { downloadAuthenticatedFile } from '../utils/fileDownload';
import AuthenticatedAudioPlayer from '../components/AuthenticatedAudioPlayer';

const getTheme = (task) => {
    const fileKind = String(task.file_kind || '').toLowerCase();
    const taskType = String(task.task_type || '').toLowerCase();

    if (fileKind === 'audio') {
        return {
            icon: <Headphones className="h-5 w-5 text-purple-600" />,
            actionIcon: <PlayCircle className="h-4 w-4" />,
            actionText: 'Ses Dosyasını Dinle',
            card: 'border-purple-200 bg-purple-50',
            badge: 'bg-purple-100 text-purple-700',
            button: 'bg-purple-600 hover:bg-purple-700',
        };
    }
    if (fileKind === 'video') {
        return {
            icon: <Video className="h-5 w-5 text-blue-600" />,
            actionIcon: <PlayCircle className="h-4 w-4" />,
            actionText: 'Videoyu İzle',
            card: 'border-blue-200 bg-blue-50',
            badge: 'bg-blue-100 text-blue-700',
            button: 'bg-blue-600 hover:bg-blue-700',
        };
    }
    const isAudioCategory = taskType.includes('dinleme') || taskType.includes('ses');
    return {
        icon: isAudioCategory ? <Headphones className="h-5 w-5 text-purple-600" /> : <FileText className="h-5 w-5 text-amber-600" />,
        actionIcon: <Download className="h-4 w-4" />,
        actionText: fileKind === 'pdf' || fileKind === 'image' ? 'Dosyayı Görüntüle / İndir' : 'Dosyayı İndir',
        card: isAudioCategory ? 'border-purple-200 bg-purple-50' : 'border-amber-200 bg-amber-50',
        badge: isAudioCategory ? 'bg-purple-100 text-purple-700' : 'bg-amber-100 text-amber-700',
        button: isAudioCategory ? 'bg-purple-600 hover:bg-purple-700' : 'bg-amber-600 hover:bg-amber-700',
    };
};

const InstructorTasks = () => {
    const [tasks, setTasks] = useState([]);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState('');
    const [updatingTaskId, setUpdatingTaskId] = useState(null);
    const [downloadingTaskId, setDownloadingTaskId] = useState(null);

    const fetchTasks = useCallback(async (signal) => {
        setIsLoading(true);
        setError('');
        try {
            const response = await api.get('education/student/tasks/', { signal });
            setTasks(Array.isArray(response.data) ? response.data : []);
        } catch (requestError) {
            if (requestError.code !== 'ERR_CANCELED') {
                setError(requestError.response?.data?.error || 'Görevler yüklenemedi. Lütfen tekrar deneyin.');
            }
        } finally {
            if (!signal?.aborted) setIsLoading(false);
        }
    }, []);

    useEffect(() => {
        const controller = new AbortController();
        fetchTasks(controller.signal);
        return () => controller.abort();
    }, [fetchTasks]);

    const completeTask = async (taskId) => {
        const previousTasks = tasks;
        setTasks((current) => current.filter((task) => task.id !== taskId));
        setUpdatingTaskId(taskId);
        setError('');
        try {
            await api.patch('education/student/tasks/', {
                task_id: taskId,
                is_completed: true,
            });
        } catch (requestError) {
            setTasks(previousTasks);
            setError(requestError.response?.data?.error || 'Görev tamamlanamadı. Lütfen tekrar deneyin.');
        } finally {
            setUpdatingTaskId(null);
        }
    };

    return (
        <div className="flex min-h-[85vh] w-full flex-col overflow-hidden rounded-2xl border border-slate-200 shadow-2xl md:flex-row">
            <StudentSidebar />
            <main className="relative flex-grow overflow-auto bg-slate-50 p-6 md:p-10">
                <div className="mx-auto max-w-4xl">
                    <div className="mb-8 flex items-center gap-4">
                        <div className="rounded-2xl bg-indigo-100 p-3"><Target className="h-8 w-8 text-indigo-700" /></div>
                        <div>
                            <h1 className="text-3xl font-bold text-slate-800">Eğitmen Görevleri <span className="font-medium text-indigo-600">(Bana Özel)</span></h1>
                            <p className="mt-1 text-slate-500">Eğitmenleriniz tarafından size özel atanan çalışma ve materyaller.</p>
                        </div>
                    </div>

                    {error && (
                        <div className="mb-5 flex items-center justify-between gap-4 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-rose-700">
                            <div className="flex items-center gap-2 text-sm font-bold"><AlertCircle className="h-5 w-5" />{error}</div>
                            <button type="button" onClick={() => fetchTasks()} className="flex shrink-0 items-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-sm font-bold text-white">
                                <RefreshCw className="h-4 w-4" /> Tekrar Dene
                            </button>
                        </div>
                    )}

                    {isLoading ? (
                        <div className="flex flex-col items-center justify-center py-20 text-indigo-500"><Loader2 className="mb-4 h-10 w-10 animate-spin" /><p className="font-semibold">Görevler yükleniyor...</p></div>
                    ) : tasks.length === 0 ? (
                        <div className="flex flex-col items-center rounded-2xl border border-slate-100 bg-white py-16 text-center shadow-sm">
                            <div className="mb-4 flex h-20 w-20 items-center justify-center rounded-full border border-slate-100 bg-slate-50"><Target className="h-10 w-10 text-slate-300" /></div>
                            <h3 className="mb-2 text-xl font-bold text-slate-700">Aktif göreviniz bulunmuyor</h3>
                            <p className="text-slate-500">Yeni bir görev atandığında burada görüntülenecek.</p>
                        </div>
                    ) : (
                        <div className="space-y-5">
                            {tasks.map((task) => {
                                const theme = getTheme(task);
                                return (
                                    <article key={task.id} className={`relative flex flex-col items-start justify-between rounded-2xl border p-6 shadow-sm transition hover:shadow-md md:flex-row md:items-center ${theme.card}`}>
                                        <div className="mb-4 flex w-full items-start gap-4 md:mb-0 md:w-2/3">
                                            <div className="mt-1 shrink-0 rounded-xl border border-slate-100 bg-white p-2.5 shadow-sm">{theme.icon}</div>
                                            <div>
                                                <div className="mb-1 flex flex-wrap items-center gap-2">
                                                    <span className="text-sm font-bold text-slate-800">{task.instructor_name}</span>
                                                    <span className={`rounded-md px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide ${theme.badge}`}>{task.task_type}</span>
                                                </div>
                                                <h2 className="mb-1 text-base font-bold text-slate-800">{task.title}</h2>
                                                {task.message && <p className="mb-3 text-sm font-medium leading-relaxed text-slate-600">{task.message}</p>}
                                                <p className="text-xs font-bold text-slate-400">Atanma Tarihi: <span className="font-semibold">{task.created_at}</span></p>
                                            </div>
                                        </div>

                                        <div className="flex w-full shrink-0 flex-col items-stretch gap-3 border-slate-100 md:w-auto md:border-l md:pl-6">
                                            {(task.download_url || task.file_url) ? (
                                                <>
                                                    {task.file_kind === 'audio' && (task.download_url || task.file_url) && <AuthenticatedAudioPlayer preload="none" className="h-10 w-full max-w-64" src={task.download_url || task.file_url} />}
                                                    <button
                                                        type="button"
                                                        disabled={downloadingTaskId === task.id}
                                                        onClick={async () => {
                                                            setDownloadingTaskId(task.id);
                                                            setError('');
                                                            try {
                                                                await downloadAuthenticatedFile(task.download_url || task.file_url, task.file_name || task.title);
                                                            } catch (downloadErr) {
                                                                setError(downloadErr.response?.data?.error || 'Dosya indirilemedi. Lütfen tekrar deneyin.');
                                                            } finally {
                                                                setDownloadingTaskId(null);
                                                            }
                                                        }}
                                                        className={`flex items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-sm font-bold text-white shadow-sm transition disabled:opacity-60 ${theme.button}`}
                                                    >
                                                        {downloadingTaskId === task.id ? <Loader2 className="h-4 w-4 animate-spin" /> : theme.actionIcon}
                                                        {downloadingTaskId === task.id ? 'İndiriliyor...' : theme.actionText}
                                                    </button>
                                                </>
                                            ) : <span className="px-3 text-sm font-medium italic text-slate-400">Dosya yok</span>}
                                            <button type="button" onClick={() => completeTask(task.id)} disabled={updatingTaskId === task.id} className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-bold text-slate-600 transition hover:bg-slate-50 disabled:opacity-60">
                                                {updatingTaskId === task.id ? <Loader2 className="h-5 w-5 animate-spin" /> : <CheckSquare className="h-5 w-5 text-emerald-600" />} Tamamla
                                            </button>
                                        </div>
                                        <span className="absolute -right-2 -top-2 rounded-full bg-rose-500 px-2.5 py-1 text-[10px] font-black text-white shadow-sm">YENİ</span>
                                    </article>
                                );
                            })}
                        </div>
                    )}
                </div>
            </main>
        </div>
    );
};

export default InstructorTasks;
