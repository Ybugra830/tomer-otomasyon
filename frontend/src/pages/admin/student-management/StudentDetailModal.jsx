import {
  Check,
  FileSearch,
  FileText,
  Loader2,
  Trash2,
  UserCircle,
  X,
  XCircle,
  Zap,
} from 'lucide-react';
import { openAuthenticatedFile } from '../../../utils/fileDownload';
import { StudentStatusBadge } from './StudentTable';

const STATUS_LABELS = {
  BEKLIYOR: 'Bekliyor',
  ONAYLANDI: 'Onaylandı',
  REDDEDILDI: 'Reddedildi',
};

/* eslint-disable react/prop-types */
const StudentDetailModal = ({
  selectedStudent,
  detailData,
  detailLoading,
  actionLoading,
  assignLoading,
  assignDone,
  onClose,
  onApprove,
  onReject,
  onDeleteStudent,
  onAssignExam,
  onShowToast,
}) => {
  if (!selectedStudent) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-sm">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl max-h-[90vh] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        <div className="px-6 py-4 border-b border-slate-100 flex justify-between items-center bg-slate-50 shrink-0">
          <div className="flex items-center gap-3">
            <div className="bg-blue-100 p-2 rounded-lg text-blue-700">
              <UserCircle className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-xl font-black text-slate-800">Başvuru Detayları</h2>
              <p className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
                TC: {selectedStudent.kimlikNo}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-700 bg-white hover:bg-slate-100 p-2 rounded-full transition-colors border border-slate-200 shadow-sm"
          >
            <XCircle className="w-6 h-6" />
          </button>
        </div>

        <div className="p-6 overflow-y-auto flex-grow bg-slate-50/50">
          {detailLoading ? (
            <div className="flex items-center justify-center py-16">
              <Loader2 className="w-8 h-8 text-blue-600 animate-spin" />
              <span className="ml-3 text-slate-500 font-medium">Detaylar yükleniyor...</span>
            </div>
          ) : detailData ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                <h3 className="text-sm font-bold text-blue-700 uppercase tracking-wider mb-4 border-b border-slate-100 pb-2">
                  Kişisel Bilgiler
                </h3>
                <div className="space-y-3">
                  <div className="flex justify-between">
                    <span className="text-slate-500 text-sm font-medium">Ad Soyad</span>
                    <span className="text-slate-800 text-sm font-bold">
                      {detailData.aday.ad} {detailData.aday.soyad}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 text-sm font-medium">Kimlik Türü</span>
                    <span className="text-slate-800 text-sm font-bold">{detailData.aday.kimlik_tipi || '-'}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 text-sm font-medium">Kimlik No</span>
                    <span className="text-slate-800 text-sm font-mono font-bold">{detailData.aday.tc_pasaport_no}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 text-sm font-medium">Uyruk</span>
                    <span className="text-slate-800 text-sm font-bold">{detailData.aday.uyruk || '-'}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 text-sm font-medium">Anne / Baba Adı</span>
                    <span className="text-slate-800 text-sm font-bold">
                      {detailData.aday.anne_adi || '-'} / {detailData.aday.baba_adi || '-'}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 text-sm font-medium">Doğum Yeri</span>
                    <span className="text-slate-800 text-sm font-bold">{detailData.aday.dogum_yeri || '-'}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 text-sm font-medium">Doğum Tarihi</span>
                    <span className="text-slate-800 text-sm font-bold">{detailData.aday.dogum_tarihi || '-'}</span>
                  </div>
                  <div className="flex justify-between pt-2 border-t border-slate-50">
                    <span className="text-slate-500 text-sm font-medium">Telefon</span>
                    <span className="text-slate-800 text-sm font-bold">{detailData.aday.telefon1}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 text-sm font-medium">E-Posta</span>
                    <span className="text-slate-800 text-sm font-bold">{detailData.aday.eposta}</span>
                  </div>
                </div>
              </div>

              <div className="space-y-6">
                {detailData.basvurular.map((b, idx) => (
                  <div key={idx} className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                    <h3 className="text-sm font-bold text-blue-700 uppercase tracking-wider mb-4 border-b border-slate-100 pb-2">
                      Başvuru #{idx + 1} — {b.basvuru_turu}
                    </h3>
                    <div className="space-y-3">
                      <div className="flex justify-between">
                        <span className="text-slate-500 text-sm font-medium">Durum</span>
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${
                            b.durum === 'BEKLIYOR'
                              ? 'bg-amber-100 text-amber-700'
                              : b.durum === 'ONAYLANDI'
                                ? 'bg-emerald-100 text-emerald-700'
                                : 'bg-rose-100 text-rose-700'
                          }`}
                        >
                          {STATUS_LABELS[b.durum] || b.durum}
                        </span>
                      </div>
                      {b.dil && (
                        <div className="flex justify-between">
                          <span className="text-slate-500 text-sm font-medium">Dil</span>
                          <span className="text-slate-800 text-sm font-bold">{b.dil}</span>
                        </div>
                      )}
                      {b.seviye && (
                        <div className="flex justify-between">
                          <span className="text-slate-500 text-sm font-medium">Seviye</span>
                          <span className="text-slate-800 text-sm font-bold">{b.seviye}</span>
                        </div>
                      )}
                      {b.sube && (
                        <div className="flex justify-between">
                          <span className="text-slate-500 text-sm font-medium">Şube</span>
                          <span className="text-slate-800 text-sm font-bold">{b.sube}</span>
                        </div>
                      )}
                    </div>

                    <div className="mt-4 space-y-2">
                      <h4 className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">
                        Yüklenen Belgeler
                      </h4>
                      {(b.kimlik_dosyasi_download_url || b.kimlik_dosyasi_url) && (
                        <button
                          type="button"
                          onClick={async () => {
                            try {
                              await openAuthenticatedFile(
                                b.kimlik_dosyasi_download_url || b.kimlik_dosyasi_url,
                                `kimlik_${detailData?.aday?.tc_pasaport_no || 'belge'}`,
                              );
                            } catch (err) {
                              onShowToast(err.response?.data?.error || 'Kimlik belgesi açılamadı.', 'error');
                            }
                          }}
                          className="w-full flex items-center justify-between p-3 rounded-lg border border-slate-100 bg-slate-50 group hover:bg-blue-50 transition-colors text-left"
                        >
                          <div className="flex items-center gap-2">
                            <FileText className="w-5 h-5 text-slate-400 group-hover:text-blue-500" />
                            <span className="text-sm font-bold text-slate-700 group-hover:text-blue-700">
                              Kimlik/Pasaport Belgesi
                            </span>
                          </div>
                          <span className="text-xs font-semibold text-blue-600">Görüntüle ↗</span>
                        </button>
                      )}
                      {(b.indirim_belgesi_download_url || b.indirim_belgesi_url) && (
                        <button
                          type="button"
                          onClick={async () => {
                            try {
                              await openAuthenticatedFile(
                                b.indirim_belgesi_download_url || b.indirim_belgesi_url,
                                `indirim_${detailData?.aday?.tc_pasaport_no || 'belge'}`,
                              );
                            } catch (err) {
                              onShowToast(err.response?.data?.error || 'İndirim belgesi açılamadı.', 'error');
                            }
                          }}
                          className="w-full flex items-center justify-between p-3 rounded-lg border border-slate-100 bg-slate-50 group hover:bg-emerald-50 transition-colors text-left"
                        >
                          <div className="flex items-center gap-2">
                            <FileSearch className="w-5 h-5 text-slate-400 group-hover:text-emerald-500" />
                            <span className="text-sm font-bold text-slate-700 group-hover:text-emerald-700">
                              İndirim Belgesi
                            </span>
                          </div>
                          <span className="text-xs font-semibold text-emerald-600">Görüntüle ↗</span>
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="text-center py-12 text-slate-500">Detay bilgisi alınamadı.</div>
          )}
        </div>

        {detailData?.basvurular?.length > 0 && (
          <div className="px-6 py-4 border-t border-slate-100 bg-white shrink-0 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium text-slate-500">Mevcut Durum:</span>
              <StudentStatusBadge
                durumCode={detailData.basvurular[0].durum}
                durumLabel={STATUS_LABELS[detailData.basvurular[0].durum] || detailData.basvurular[0].durum}
              />
            </div>

            <div className="flex flex-wrap items-center gap-3">
              {detailData.basvurular[0].durum === 'ONAYLANDI' && (
                <button
                  onClick={onAssignExam}
                  disabled={assignLoading || assignDone || actionLoading}
                  className={`flex items-center gap-2 px-5 py-2.5 rounded-xl font-bold transition-all text-sm ${
                    assignDone
                      ? 'bg-violet-100 text-violet-700 border border-violet-200 cursor-not-allowed'
                      : 'bg-violet-600 text-white hover:bg-violet-700 shadow-md hover:shadow-lg disabled:opacity-50'
                  }`}
                >
                  {assignLoading ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : assignDone ? (
                    <Check className="w-4 h-4" />
                  ) : (
                    <Zap className="w-4 h-4" />
                  )}
                  {assignLoading ? 'Atanıyor...' : assignDone ? 'Sınav Atandı' : 'Seviye Tespit Sınavı Ata'}
                </button>
              )}

              {detailData.basvurular[0].durum === 'BEKLIYOR' && (
                <button
                  onClick={onReject}
                  disabled={actionLoading}
                  className="flex items-center gap-2 px-5 py-2.5 rounded-xl border border-rose-200 text-rose-600 hover:bg-rose-50 font-bold transition-colors disabled:opacity-50"
                >
                  {actionLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <X className="w-4 h-4" />}
                  Reddet ve Sil
                </button>
              )}

              {detailData.basvurular[0].durum !== 'BEKLIYOR' && (
                <button
                  type="button"
                  onClick={() =>
                    onDeleteStudent(detailData.aday.id, `${detailData.aday.ad} ${detailData.aday.soyad}`)
                  }
                  disabled={actionLoading}
                  className="flex items-center gap-2 px-5 py-2.5 rounded-xl border border-rose-200 text-rose-600 hover:bg-rose-600 hover:text-white font-bold transition-colors disabled:opacity-50"
                >
                  {actionLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Trash2 className="w-4 h-4" />}
                  Öğrenciyi Kalıcı Sil
                </button>
              )}

              {detailData.basvurular[0].durum !== 'ONAYLANDI' && (
                <button
                  onClick={onApprove}
                  disabled={actionLoading}
                  className="flex items-center gap-2 px-6 py-2.5 rounded-xl bg-emerald-600 text-white hover:bg-emerald-700 font-bold shadow-md hover:shadow-lg transition-all disabled:opacity-50"
                >
                  {actionLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
                  Kaydı Onayla
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default StudentDetailModal;
