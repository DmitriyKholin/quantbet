'use client';
import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Settings, ShieldCheck, Lock, KeyRound, AlertTriangle, UserRound, Save } from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';
import { Button } from '@/components/ui/button';
export default function SettingsPage() {
  const [profile, setProfile] = useState<any>(null);
  const [loadingProfile, setLoadingProfile] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPassword, setSavingPassword] = useState(false);
  const [fullName, setFullName] = useState('');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [repeatNewPassword, setRepeatNewPassword] = useState('');
  const [profileError, setProfileError] = useState('');
  const [profileSuccess, setProfileSuccess] = useState('');
  const [passwordError, setPasswordError] = useState('');
  const [passwordSuccess, setPasswordSuccess] = useState('');
  const [pageError, setPageError] = useState('');
  const fetchProfile = async () => {
    try {
      const res = await api.getProfile();
      setProfile(res);
      setFullName(res?.full_name || '');
    } catch (err: any) {
      setPageError(err.message || 'Не удалось загрузить настройки профиля');
    } finally {
      setLoadingProfile(false);
    }
  };
  useEffect(() => {
    fetchProfile();
  }, []);
  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setProfileError('');
    setProfileSuccess('');
    const trimmedName = fullName.trim();
    if (trimmedName.length < 2) {
      setProfileError('Имя должно содержать минимум 2 символа');
      return;
    }
    if (trimmedName.length > 255) {
      setProfileError('Имя слишком длинное');
      return;
    }
    setSavingProfile(true);
    try {
      const res = await api.updateProfile(trimmedName);
      setProfileSuccess(res?.message || 'Имя успешно обновлено');
      setProfile((prev: any) => ({
        ...prev,
        full_name: trimmedName,
      }));
      setFullName(trimmedName);
    } catch (err: any) {
      setProfileError(err.message || 'Не удалось обновить имя');
    } finally {
      setSavingProfile(false);
    }
  };
  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPasswordError('');
    setPasswordSuccess('');
    if (!currentPassword || !newPassword || !repeatNewPassword) {
      setPasswordError('Заполните все поля');
      return;
    }
    if (newPassword.length < 6) {
      setPasswordError('Новый пароль должен содержать минимум 6 символов');
      return;
    }
    if (newPassword !== repeatNewPassword) {
      setPasswordError('Новый пароль и подтверждение не совпадают');
      return;
    }
    if (currentPassword === newPassword) {
      setPasswordError('Новый пароль должен отличаться от текущего');
      return;
    }
    setSavingPassword(true);
    try {
      const res = await api.changePassword(currentPassword, newPassword);
      setPasswordSuccess(res?.message || 'Пароль успешно изменен');
      setCurrentPassword('');
      setNewPassword('');
      setRepeatNewPassword('');
    } catch (err: any) {
      setPasswordError(err.message || 'Не удалось сменить пароль');
    } finally {
      setSavingPassword(false);
    }
  };
  if (loadingProfile) {
    return <LoadingSkeleton variant="card" count={2} />;
  }
  return (
    <div className="max-w-4xl mx-auto space-y-8 md:space-y-10">
      <PageHeader
        title="Настройки профиля"
        description="Управление данными аккаунта и безопасностью."
      />
      {pageError && <ErrorState message={pageError} />}
      <div className="glass rounded-[1.5rem] md:rounded-[2rem] p-6 md:p-8 border border-white/[0.05]">
        <div className="flex items-center gap-3 mb-6">
          <div className="bg-blue-500/10 p-2 rounded-lg border border-blue-500/20">
            <Settings className="text-blue-400" size={18} />
          </div>
          <h2 className="text-xl md:text-2xl font-black text-white tracking-tight">Информация об аккаунте</h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 md:gap-6">
          <div className="bg-[#0a0f1a] border border-white/[0.05] rounded-xl md:rounded-2xl p-4 md:p-5">
            <div className="text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-2">Email</div>
            <div className="text-white font-bold break-all">{profile?.email || '—'}</div>
          </div>
          <div className="bg-[#0a0f1a] border border-white/[0.05] rounded-xl md:rounded-2xl p-4 md:p-5">
            <div className="text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-2">Имя</div>
            <div className="text-white font-bold">{profile?.full_name || 'Не указано'}</div>
          </div>
          <div className="bg-[#0a0f1a] border border-white/[0.05] rounded-xl md:rounded-2xl p-4 md:p-5">
            <div className="text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-2">Провайдер входа</div>
            <div className="text-white font-bold uppercase">{profile?.auth_provider || 'local'}</div>
          </div>
        </div>
      </div>
      <div className="glass rounded-[1.5rem] md:rounded-[2rem] p-6 md:p-8 border border-white/[0.05]">
        <div className="flex items-center gap-3 mb-6">
          <div className="bg-blue-500/10 p-2 rounded-lg border border-blue-500/20">
            <UserRound className="text-blue-400" size={18} />
          </div>
          <h2 className="text-xl md:text-2xl font-black text-white tracking-tight">Смена имени</h2>
        </div>
        {profileError && <div className="mb-5"><ErrorState message={profileError} /></div>}
        {profileSuccess && (
          <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/10 p-4 md:p-5 text-emerald-400 font-bold flex items-start gap-3 mb-5">
            <ShieldCheck className="shrink-0 mt-0.5" size={18} />
            <span>{profileSuccess}</span>
          </div>
        )}
        <form onSubmit={handleSaveProfile} className="space-y-5">
          <div>
            <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-2 uppercase tracking-widest">
              Ваше имя
            </label>
            <div className="relative">
              <UserRound size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-500" />
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-xl md:rounded-2xl pl-12 pr-4 py-3 md:py-4 text-white focus:outline-none focus:border-blue-500/50 transition-all"
                placeholder="Введите ваше имя"
                maxLength={255}
              />
            </div>
          </div>

          <div className="pt-2">
            <Button
              type="submit"
              isLoading={savingProfile}
              className="w-full sm:w-auto"
              icon={<Save size={16} />}
            >
              Сохранить имя
            </Button>
          </div>
        </form>
      </div>
      <div className="glass rounded-[1.5rem] md:rounded-[2rem] p-6 md:p-8 border border-white/[0.05]">
        <div className="flex items-center gap-3 mb-6">
          <div className="bg-blue-500/10 p-2 rounded-lg border border-blue-500/20">
            <KeyRound className="text-blue-400" size={18} />
          </div>
          <h2 className="text-xl md:text-2xl font-black text-white tracking-tight">Смена пароля</h2>
        </div>
        {!profile?.has_password || profile?.auth_provider !== 'local' ? (
          <div className="rounded-2xl border border-yellow-500/20 bg-yellow-500/10 p-5 md:p-6 text-slate-200">
            <div className="flex items-start gap-3">
              <AlertTriangle className="text-yellow-400 shrink-0 mt-0.5" size={18} />
              <div>
                <div className="font-black text-white mb-2">Смена пароля недоступна</div>
                <p className="text-sm md:text-base text-slate-300 leading-relaxed">
                  Ваш аккаунт использует вход через <span className="font-bold uppercase">{profile?.auth_provider || 'OAuth'}</span>.
                  Для таких аккаунтов пароль внутри системы не задан.
                </p>
              </div>
            </div>
          </div>
        ) : (
          <form onSubmit={handleChangePassword} className="space-y-5">
            {passwordError && <div className="mb-1"><ErrorState message={passwordError} /></div>}
            {passwordSuccess && (
              <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/10 p-4 md:p-5 text-emerald-400 font-bold flex items-start gap-3">
                <ShieldCheck className="shrink-0 mt-0.5" size={18} />
                <span>{passwordSuccess}</span>
              </div>
            )}
            <div>
              <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-2 uppercase tracking-widest">
                Текущий пароль
              </label>
              <div className="relative">
                <Lock size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-500" />
                <input
                  type="password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-xl md:rounded-2xl pl-12 pr-4 py-3 md:py-4 text-white focus:outline-none focus:border-blue-500/50 transition-all"
                  placeholder="Введите текущий пароль"
                />
              </div>
            </div>
            <div>
              <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-2 uppercase tracking-widest">
                Новый пароль
              </label>
              <div className="relative">
                <Lock size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-500" />
                <input
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-xl md:rounded-2xl pl-12 pr-4 py-3 md:py-4 text-white focus:outline-none focus:border-blue-500/50 transition-all"
                  placeholder="Минимум 6 символов"
                />
              </div>
            </div>
            <div>
              <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-2 uppercase tracking-widest">
                Повторите новый пароль
              </label>
              <div className="relative">
                <Lock size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-500" />
                <input
                  type="password"
                  value={repeatNewPassword}
                  onChange={(e) => setRepeatNewPassword(e.target.value)}
                  className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-xl md:rounded-2xl pl-12 pr-4 py-3 md:py-4 text-white focus:outline-none focus:border-blue-500/50 transition-all"
                  placeholder="Повторите новый пароль"
                />
              </div>
            </div>
            <div className="pt-2">
              <Button
                type="submit"
                isLoading={savingPassword}
                className="w-full sm:w-auto"
              >
                Сменить пароль
              </Button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
