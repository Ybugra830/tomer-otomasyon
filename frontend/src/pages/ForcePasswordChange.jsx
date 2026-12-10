import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { getEffectiveUserRole, getRoleHomeRoute } from '../utils/authRole';
import { ShieldAlert, KeyRound, ArrowRight, LogOut } from 'lucide-react';
import PasswordPolicyChecklist from '../components/PasswordPolicyChecklist';
import { evaluatePasswordPolicy, PASSWORD_MAX_LENGTH } from '../utils/validation';

export default function ForcePasswordChange() {
  const navigate = useNavigate();
  const { user, retrySession, logout } = useAuth();
  const [formData, setFormData] = useState({
    newPassword: '',
    confirmPassword: ''
  });
  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const passwordPolicy = evaluatePasswordPolicy(formData.newPassword);
  const passwordsMatch =
    formData.newPassword.length > 0 && formData.newPassword === formData.confirmPassword;
  const canSubmit = passwordPolicy.isValid && passwordsMatch;

  const handleInputChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!passwordPolicy.isValid) {
      setError('Yeni şifre tüm güvenlik politikası kriterlerini sağlamalıdır.');
      return;
    }
    if (!passwordsMatch) {
      setError('Şifreler eşleşmiyor. Lütfen tekrar kontrol edin.');
      return;
    }

    try {
      setError('');
      setIsSubmitting(true);
      const response = await api.post('accounts/instructor/change-password/', {
        new_password: formData.newPassword
      });

      if (typeof retrySession === 'function') {
        await retrySession();
      }
      const role = getEffectiveUserRole(user);
      const targetHome = getRoleHomeRoute(role, '/login');
      alert(response.data.message || 'Şifreniz başarıyla güncellendi! Panelinize yönlendiriliyorsunuz.');
      navigate(targetHome, { replace: true });
    } catch (err) {
      setError(err.response?.data?.error || err.response?.data?.detail || 'Şifre güncellenirken bir hata oluştu');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleLogout = async () => {
    const role = getEffectiveUserRole(user);
    await logout();
    navigate(role === 'ADMIN' ? '/admin-login' : '/login', { replace: true });
  };

  return (
    <div className="w-full flex items-center justify-center py-8 px-4 font-sans">
      <div className="w-full max-w-md bg-white border border-slate-200 shadow-[0_8px_30px_rgb(0,0,0,0.08)] rounded-xl overflow-hidden relative z-10 mx-auto">
          <div className="h-2 w-full bg-gradient-to-r from-rose-600 to-slate-900"></div>

          <div className="p-8">
            <div className="flex flex-col items-center justify-center mb-8">
              <div className="bg-rose-100 p-3 rounded-full mb-3">
                <ShieldAlert className="w-8 h-8 text-rose-600" />
              </div>
              <h2 className="text-xl font-bold tracking-tight text-slate-800 text-center">
                Zorunlu Şifre Değişikliği
              </h2>
              <p className="text-sm text-slate-500 mt-2 text-center">
                Güvenliğiniz için lütfen sistem tarafından verilen varsayılan şifrenizi güncelleyin.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-6">
              <div>
                <label className="block text-sm font-semibold text-slate-800 mb-2">
                  Yeni Şifre
                </label>
                <div className="relative">
                  <input
                    type="password"
                    name="newPassword"
                    minLength={8}
                    maxLength={PASSWORD_MAX_LENGTH}
                    value={formData.newPassword}
                    onChange={handleInputChange}
                    required
                    placeholder="Yeni şifrenizi girin"
                    className="w-full pl-10 pr-4 py-3 bg-white border border-slate-200 rounded-xl focus:ring-2 focus:ring-rose-500/20 focus:border-rose-500 outline-none transition-all"
                  />
                  <KeyRound className="w-5 h-5 text-slate-400 absolute left-3 top-3.5" />
                </div>
                <PasswordPolicyChecklist password={formData.newPassword} />
              </div>

              <div>
                <label className="block text-sm font-semibold text-slate-800 mb-2">
                  Yeni Şifre (Tekrar)
                </label>
                <div className="relative">
                  <input
                    type="password"
                    name="confirmPassword"
                    minLength={8}
                    maxLength={PASSWORD_MAX_LENGTH}
                    value={formData.confirmPassword}
                    onChange={handleInputChange}
                    required
                    placeholder="Şifrenizi tekrar girin"
                    className="w-full pl-10 pr-4 py-3 bg-white border border-slate-200 rounded-xl focus:ring-2 focus:ring-rose-500/20 focus:border-rose-500 outline-none transition-all"
                  />
                  <KeyRound className="w-5 h-5 text-slate-400 absolute left-3 top-3.5" />
                </div>
                {formData.confirmPassword.length > 0 && !passwordsMatch && (
                  <p className="mt-1.5 text-xs font-medium text-rose-600">
                    Şifreler eşleşmiyor.
                  </p>
                )}
              </div>

              {error && (
                <div className="p-3 bg-rose-50 text-rose-700 text-sm font-medium rounded-lg border border-rose-100">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={!canSubmit || isSubmitting}
                className="w-full flex items-center justify-center gap-2 py-3.5 px-4 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl shadow-[0_4px_14px_0_rgba(37,99,235,0.39)] transition-all hover:shadow-[0_6px_20px_rgba(37,99,235,0.23)] hover:-translate-y-0.5 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0"
              >
                {isSubmitting ? 'Güncelleniyor...' : 'Şifremi Güncelle ve Devam Et'}
                <ArrowRight className="w-5 h-5" />
              </button>

              <button
                type="button"
                onClick={handleLogout}
                className="w-full flex items-center justify-center gap-2 py-2.5 px-4 border border-slate-200 hover:bg-slate-50 text-slate-600 font-semibold rounded-xl text-sm transition-colors"
              >
                <LogOut className="w-4 h-4" />
                Çıkış Yap
              </button>
            </form>
          </div>
        </div>
    </div>
  );
}
