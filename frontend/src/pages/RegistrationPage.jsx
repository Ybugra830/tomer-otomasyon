import { useEffect, useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { api } from '../services/api';
import { Loader2 } from 'lucide-react';
import logo from '../assets/logo.png';
import PasswordPolicyChecklist from '../components/PasswordPolicyChecklist';
import { useExperimentLogger } from '../hooks/useExperimentLogger';
import {
  evaluatePasswordPolicy,
  isValidPhone,
  isValidTcIdentity,
  PASSWORD_MAX_LENGTH,
  sanitizePhoneInput,
  sanitizeTcIdentity,
} from '../utils/validation';

export default function RegistrationPage() {
  const navigate = useNavigate();
  const { startTask, getStartedAt, resolveContext } = useExperimentLogger({ taskCode: 'G1' });
  const [formData, setFormData] = useState({
    firstName: '',
    lastName: '',
    identityNo: '',
    email: '',
    phone: '',
    password: '',
    language: 'turkce',
    level: 'A1'
  });
  const [status, setStatus] = useState({ type: '', message: '' });
  const [isLoading, setIsLoading] = useState(false);
  const [identifyDocument, setIdentifyDocument] = useState(null);

  useEffect(() => {
    startTask({ taskCode: 'G1' });
  }, [startTask]);

  const passwordPolicy = evaluatePasswordPolicy(formData.password);
  const tcValid = isValidTcIdentity(formData.identityNo);
  const phoneValid = isValidPhone(formData.phone);
  const canSubmit = !isLoading && tcValid && phoneValid && passwordPolicy.isValid;

  const handleChange = (e) => {
    const { name, value } = e.target;
    let nextValue = value;
    if (name === 'identityNo') {
      nextValue = sanitizeTcIdentity(value);
    } else if (name === 'phone') {
      nextValue = sanitizePhoneInput(value);
    }
    setFormData(prev => ({ ...prev, [name]: nextValue }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!tcValid) {
      setStatus({
        type: 'error',
        message: 'T.C. Kimlik / Pasaport No 6–20 karakter arasında yalnızca harf ve rakamdan oluşmalıdır.',
      });
      return;
    }
    if (!phoneValid) {
      setStatus({ type: 'error', message: 'Telefon numarası harf içeremez ve 10–15 rakam arasında olmalıdır.' });
      return;
    }
    if (!passwordPolicy.isValid) {
      setStatus({ type: 'error', message: 'Şifreniz tüm güvenlik politikası kriterlerini sağlamalıdır.' });
      return;
    }
    setIsLoading(true);
    setStatus({ type: '', message: '' });

    const formDataToSend = new FormData();
    formDataToSend.append('firstName', formData.firstName);
    formDataToSend.append('lastName', formData.lastName);
    formDataToSend.append('identityNo', formData.identityNo);
    formDataToSend.append('email', formData.email);
    formDataToSend.append('phone', formData.phone);
    formDataToSend.append('password', formData.password);
    formDataToSend.append('language', formData.language);
    formDataToSend.append('level', formData.level);
    formDataToSend.append('applicationType', 'KURS_ON_KAYIT');
    formDataToSend.append('educationMode', 'CEVRIM_ICI');

    if (identifyDocument) {
      formDataToSend.append('identify_document', identifyDocument);
    }

    const startedAt = getStartedAt();
    const expContext = resolveContext({ taskCode: 'G1' });
    if (startedAt) formDataToSend.append('started_at', startedAt);
    if (expContext.participant_code) formDataToSend.append('participant_code', expContext.participant_code);
    if (expContext.condition) formDataToSend.append('condition', expContext.condition);
    if (expContext.task_set) formDataToSend.append('task_set', expContext.task_set);

    try {
      // Merkezi api istemcisi üzerinden, eski Authorization başlığını temizleyerek kayıt isteği gönder
      const response = await api.post(
        'accounts/register/student/',
        formDataToSend,
        {
          skipAuth: true,
        }
      );

      if (response.status === 201 || response.status === 200) {
        setStatus({
          type: 'success',
          message:
            response.data?.message ||
            'Başvurunuz alındı, yönetici onayından sonra giriş yapabilirsiniz.'
        });
        setTimeout(() => {
          navigate('/login');
        }, 3000);
      }
    } catch (error) {
      console.error(error);
      const errorMsg = error.response?.data?.detail || error.response?.data?.error || 'Kayıt olurken bir hata oluştu. Lütfen tekrar deneyiniz.';
      setStatus({
        type: 'error',
        message: errorMsg
      });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center py-12 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md flex flex-col items-center">
        <img
          src={logo}
          alt="LANGUAGE & EXAM CORE Logo"
          className="h-16 w-16 object-contain rounded-full bg-white p-1 shadow-sm border border-slate-100 mb-3"
        />
        <p className="text-sm font-bold tracking-[0.14em] text-slate-900 text-center">
          LANGUAGE &amp; EXAM CORE
        </p>
        <p className="text-xs font-light tracking-[0.14em] text-slate-500 mt-0.5 text-center">
          Bütünleşik Dil &amp; Sınav Merkezi
        </p>
        <h2 className="mt-4 text-center text-3xl font-extrabold text-slate-900">
          Öğrenci Kayıt Formu
        </h2>
        <p className="mt-2 text-center text-sm text-slate-600">
          Zaten hesabınız var mı?{' '}
          <Link to="/login" className="font-medium text-blue-600 hover:text-blue-500">
            Buradan giriş yapın
          </Link>
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-white py-8 px-4 shadow sm:rounded-xl sm:px-10 border border-slate-200 relative overflow-hidden">
          <div className="h-2 w-full bg-gradient-to-r from-blue-700 to-slate-900 absolute top-0 left-0"></div>

          {status.message && (
            <div className={`mb-6 p-4 rounded-lg text-sm font-semibold flex items-start gap-3 ${status.type === 'success' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-rose-50 text-rose-700 border-rose-200'} border`}>
              <span>{status.message}</span>
            </div>
          )}

          <form className="space-y-6" onSubmit={handleSubmit}>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700">Ad</label>
                <div className="mt-1">
                  <input
                    name="firstName"
                    type="text"
                    required
                    value={formData.firstName}
                    onChange={handleChange}
                    className="appearance-none block w-full px-3 py-2 border border-slate-300 rounded-md shadow-sm placeholder-slate-400 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                    placeholder="Adınız"
                  />
                </div>
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">Soyad</label>
                <div className="mt-1">
                  <input
                    name="lastName"
                    type="text"
                    required
                    value={formData.lastName}
                    onChange={handleChange}
                    className="appearance-none block w-full px-3 py-2 border border-slate-300 rounded-md shadow-sm placeholder-slate-400 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                    placeholder="Soyadınız"
                  />
                </div>
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label className="block text-sm font-medium text-slate-700">T.C. Kimlik / Pasaport No</label>
                <span className={`text-xs font-semibold ${tcValid ? 'text-emerald-600' : 'text-slate-400'}`}>
                  {formData.identityNo.length}/20
                </span>
              </div>
              <div className="mt-1">
                <input
                  name="identityNo"
                  type="text"
                  minLength={6}
                  maxLength={20}
                  pattern="[A-Za-z0-9]{6,20}"
                  autoComplete="off"
                  required
                  value={formData.identityNo}
                  onChange={handleChange}
                  className="appearance-none block w-full px-3 py-2 border border-slate-300 rounded-md shadow-sm placeholder-slate-400 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                  placeholder="11 haneli T.C. Kimlik No veya Pasaport No"
                />
              </div>
              {formData.identityNo.length > 0 && !tcValid && (
                <p className="mt-1 text-xs font-medium text-rose-600">
                  T.C. Kimlik / Pasaport No 6–20 karakter arasında yalnızca harf ve rakamdan oluşmalıdır.
                </p>
              )}
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700">E-Posta Adresi</label>
              <div className="mt-1">
                <input
                  name="email"
                  type="email"
                  required
                  value={formData.email}
                  onChange={handleChange}
                  className="appearance-none block w-full px-3 py-2 border border-slate-300 rounded-md shadow-sm placeholder-slate-400 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                  placeholder="ornek@mail.com"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700">Telefon Numarası</label>
              <div className="mt-1">
                <input
                  name="phone"
                  type="tel"
                  inputMode="tel"
                  maxLength={16}
                  required
                  value={formData.phone}
                  onChange={handleChange}
                  className="appearance-none block w-full px-3 py-2 border border-slate-300 rounded-md shadow-sm placeholder-slate-400 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                  placeholder="+905XXXXXXXXX veya 05XXXXXXXXX"
                />
              </div>
              {formData.phone.length > 0 && !phoneValid && (
                <p className="mt-1 text-xs font-medium text-rose-600">
                  Yalnızca rakam (başta opsiyonel +) ve 10–15 hane giriniz.
                </p>
              )}
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700">Sistem Şifresi</label>
              <div className="mt-1">
                <input
                  name="password"
                  type="password"
                  minLength={8}
                  maxLength={PASSWORD_MAX_LENGTH}
                  required
                  value={formData.password}
                  onChange={handleChange}
                  className="appearance-none block w-full px-3 py-2 border border-slate-300 rounded-md shadow-sm placeholder-slate-400 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                  placeholder="••••••••"
                />
              </div>
              <PasswordPolicyChecklist password={formData.password} />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700">Öğrenmek İstenilen Dil</label>
                <div className="mt-1">
                  <select
                    name="language"
                    required
                    value={formData.language}
                    onChange={handleChange}
                    className="appearance-none block w-full px-3 py-2 border border-slate-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                  >
                    <option value="turkce">Türkçe</option>
                    <option value="ingilizce">İngilizce</option>
                    <option value="almanca">Almanca</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">Mevcut Seviye</label>
                <div className="mt-1">
                  <select
                    name="level"
                    required
                    value={formData.level}
                    onChange={handleChange}
                    className="appearance-none block w-full px-3 py-2 border border-slate-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                  >
                    <option value="A1">A1</option>
                    <option value="A2">A2</option>
                    <option value="B1">B1</option>
                    <option value="B2">B2</option>
                    <option value="C1">C1</option>
                    <option value="C2">C2</option>
                  </select>
                </div>
              </div>
            </div>

            <div className="mt-4">
              <label className="block text-sm font-medium text-slate-700">Kimlik / Pasaport Belgesi Yükleyin</label>
              <div className="mt-1">
                <input
                  type="file"
                  accept=".png,.jpeg,.jpg,.pdf"
                  required
                  onChange={(e) => setIdentifyDocument(e.target.files[0])}
                  className="appearance-none block w-full px-3 py-2 border border-slate-300 rounded-md shadow-sm bg-white focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm text-slate-500 file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-sm file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
                />
              </div>
            </div>

            <div className="pt-2">
              <button
                type="submit"
                disabled={!canSubmit}
                className="w-full flex justify-center py-2.5 px-4 border border-transparent rounded-lg shadow-sm text-sm font-bold text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
              >
                {isLoading ? (
                  <span className="flex items-center gap-2">
                    <Loader2 className="w-5 h-5 animate-spin" /> Kaydediliyor...
                  </span>
                ) : (
                  'Kayıt Ol'
                )}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
