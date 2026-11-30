import { useState, useEffect } from 'react';
import { api } from '../../services/AdminExamApi';
import InstructorSidebar from './InstructorSidebar';

const InstructorEvaluation = () => {
  const [pendingTasks, setPendingTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState({}); // Her answer_id için loading durumu
  const [scores, setScores] = useState({}); // Her answer_id için sayısal puan

  // Bekleyen yazma sınavlarını backend'den çekiyoruz
  const fetchPendingWritings = async () => {
    try {
      setLoading(true);
      const response = await api.get('exams/instructor/pending-writings/');
      setPendingTasks(response.data);
    } catch (error) {
      console.error("Bekleyen görevler yüklenirken hata oluştu:", error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchPendingWritings();
  }, []);

  // Sayısal puan veya TRUE/FALSE değerlendirme tetikleyicisi
  const handleEvaluate = async (answerId, isSuccessful, customScore = null) => {
    setSubmitting(prev => ({ ...prev, [answerId]: true }));

    try {
      const payload = {
        answer_id: answerId,
        is_writing_successful: isSuccessful,
      };
      if (customScore !== null && customScore !== '') {
        const numeric = Number(customScore);
        if (!Number.isFinite(numeric) || numeric < 0 || numeric > 100) {
          alert('Lütfen 0 ile 100 arasında geçerli bir puan girin.');
          setSubmitting(prev => ({ ...prev, [answerId]: false }));
          return;
        }
        payload.score = numeric;
      }

      const response = await api.post('exams/instructor/submit-grade/', payload);

      const data = response.data;
      alert(
        `✅ Değerlendirme Kaydedildi!\n\n` +
        `Puan: ${data.score ?? data.success_rate}\n` +
        `Karar: ${data.is_writing_successful ? 'Başarılı' : 'Başarısız'}\n` +
        `Başarı Oranı: %${data.success_rate}\n` +
        `Sonuç: ${data.decision} → ${data.assigned_level}`
      );

      // Listeyi yenile ki değerlendirilen kağıt ekrandan düşsün
      fetchPendingWritings();

    } catch (error) {
      console.error("Değerlendirme gönderilirken hata oluştu:", error);
      alert(error.response?.data?.error || "Değerlendirme kaydedilirken bir sunucu hatası meydana geldi.");
    } finally {
      setSubmitting(prev => ({ ...prev, [answerId]: false }));
    }
  };

  return (
    <div className="flex min-h-[85vh] bg-slate-50 w-full relative z-10">
      <InstructorSidebar />
      <main className="flex-1 overflow-y-auto">
        <div className="p-6 max-w-6xl mx-auto">
          <div className="mb-6">
            <h1 className="text-2xl font-bold text-slate-800">Eğitmen Görev Havuzu</h1>
            <p className="text-slate-500 text-sm">Öğrencilerin gönderdiği ve değerlendirilmesi bekleyen Yazma (Writing) sınavları.</p>
          </div>

          {loading ? (
            <div className="flex justify-center items-center h-64">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-indigo-600"></div>
              <span className="ml-3 text-slate-600 font-medium">Bekleyen sınav kağıtları getiriliyor...</span>
            </div>
          ) : pendingTasks.length === 0 ? (
            <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 p-6 rounded-xl text-center font-medium">
              🎉 Harika! Şu anda okunmayı bekleyen hiçbir öğrenci kompozisyonu bulunmuyor.
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-6">
              {pendingTasks.map((task) => (
                <div key={task.answer_id} className="bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden flex flex-col md:flex-row">

                  {/* Sol Taraf: Öğrenci ve Sınav Bilgileri */}
                  <div className="p-6 bg-slate-50 md:w-1/4 border-b md:border-b-0 md:border-r border-slate-200 flex flex-col justify-between">
                    <div>
                      <span className="px-2.5 py-1 text-xs font-semibold rounded-full bg-indigo-100 text-indigo-800">
                        Yazma Sınavı
                      </span>
                      <h3 className="mt-3 font-bold text-slate-800 text-lg">{task.student_name}</h3>
                      <p className="text-slate-500 text-xs mt-1">Sınav: {task.exam_title}</p>
                    </div>
                    <div className="mt-4 text-xs text-slate-400">
                      ID: #{task.answer_id}
                    </div>
                  </div>

                  {/* Orta Kısım: Öğrencinin Yazdığı Kompozisyon Metni */}
                  <div className="p-6 flex-1 bg-white">
                    <h4 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">Soru Detayı</h4>
                    <p className="text-slate-700 text-sm font-medium mb-4 bg-slate-50 p-3 rounded-lg border border-slate-100 italic">
                      &quot;{task.question_text}&quot;
                    </p>

                    <h4 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">Öğrencinin Cevabı</h4>
                    <div className="text-slate-800 text-base bg-amber-50/40 p-4 rounded-xl border border-amber-100 font-serif whitespace-pre-wrap leading-relaxed shadow-inner min-h-[120px]">
                      {task.text_answer || <span className="text-slate-400 italic">Öğrenci bu alanı boş bırakmış.</span>}
                    </div>
                  </div>

                  {/* Sağ Taraf: Sayısal Puan & Başarılı / Başarısız Butonları */}
                  <div className="p-6 bg-slate-50/50 md:w-1/4 flex flex-col justify-center items-center gap-3 border-t md:border-t-0 md:border-l border-slate-200">
                    <span className="text-xs font-bold text-slate-600 uppercase tracking-wider mb-1">
                      Değerlendirme
                    </span>
                    <div className="w-full">
                      <label className="block text-xs font-semibold text-slate-500 mb-1">Puan (0-100)</label>
                      <input
                        type="number"
                        min="0"
                        max="100"
                        step="1"
                        value={scores[task.answer_id] ?? '85'}
                        onChange={(e) => setScores(prev => ({ ...prev, [task.answer_id]: e.target.value }))}
                        className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-bold text-slate-800 focus:border-indigo-500 focus:outline-none"
                      />
                    </div>
                    <button
                      disabled={submitting[task.answer_id]}
                      onClick={() => handleEvaluate(task.answer_id, true, scores[task.answer_id] ?? '85')}
                      className="w-full bg-emerald-600 hover:bg-emerald-700 text-white font-semibold py-3 px-4 rounded-xl text-sm transition shadow-sm hover:shadow disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      {submitting[task.answer_id] ? 'İşleniyor...' : '✓ Başarılı (Geçer)'}
                    </button>
                    <button
                      disabled={submitting[task.answer_id]}
                      onClick={() => handleEvaluate(task.answer_id, false, 0)}
                      className="w-full bg-slate-300 hover:bg-red-500 hover:text-white text-slate-700 font-semibold py-3 px-4 rounded-xl text-sm transition shadow-sm hover:shadow disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      {submitting[task.answer_id] ? 'İşleniyor...' : '✗ Başarısız (Kalır)'}
                    </button>
                  </div>

                </div>
              ))}
            </div>
          )}
        </div>
      </main>
    </div>
  );
};

export default InstructorEvaluation;
