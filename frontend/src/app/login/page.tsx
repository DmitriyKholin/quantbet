'use client';

import { useState } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { FadeIn } from '@/components/ui/fade-in';
import { ArrowLeft, X, Info } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';

export default function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [showGoogleStub, setShowGoogleStub] = useState(false);

  const isGoogleOAuthEnabled = true;
  const isYandexOAuthEnabled = true;
  const showOAuthSection = isGoogleOAuthEnabled || isYandexOAuthEnabled;
  const isProduction = process.env.NODE_ENV === 'production';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const data = await api.login(email, password, rememberMe);
      if (!data?.access_token) {
        throw new Error('Сервер не вернул access token');
      }
      if (data?.access_token) {
        api.persistToken(data.access_token, rememberMe);
      }
      window.location.href = '/dashboard';
    } catch (err: any) {
      setError(err.message || 'Ошибка входа');
      setLoading(false);
    }
  };

  const handleOAuth = (provider: string) => {
    const baseUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
    window.location.href = `${baseUrl.replace('/api/v1', '')}/api/v1/oauth/${provider}/login`;
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#030712] px-4 relative overflow-hidden font-sans selection:bg-blue-500/30 safe-container">
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[400px] md:w-[800px] h-[300px] md:h-[600px] bg-blue-600/10 blur-[100px] md:blur-[150px] rounded-full pointer-events-none mix-blend-screen"></div>

      <Link href="/" className="absolute top-4 left-4 md:top-8 md:left-8 text-slate-400 hover:text-white transition-colors glass p-3 rounded-full hover:bg-white/[0.05] z-20">
        <ArrowLeft size={20} />
      </Link>

      <FadeIn direction="up" className="w-full max-w-md relative z-10 py-8">
        <div className="glass border-white/[0.05] p-5 sm:p-6 md:p-12 rounded-3xl md:rounded-[2.5rem] premium-shadow glow-border relative overflow-hidden">
          <div className="absolute top-0 inset-x-0 h-px bg-gradient-to-r from-transparent via-blue-500/50 to-transparent"></div>

          <h2 className="text-3xl md:text-4xl font-black text-center mb-2 tracking-tighter text-white">Вход</h2>
          <p className="text-center text-slate-400 font-light mb-8 md:mb-10 text-sm md:text-base">С возвращением в терминал</p>

          {error && (
            <div className="mb-6">
              <ErrorState message={error} />
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4 md:space-y-5">
            <div>
              <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-1.5 md:mb-2 uppercase tracking-widest">
                Email адрес
              </label>
              <input
                type="email"
                required
                className="w-full bg-white/[0.02] border border-white/[0.05] rounded-xl md:rounded-2xl px-4 py-3 md:px-5 md:py-4 text-white focus:outline-none focus:border-blue-500/50 focus:bg-white/[0.05] focus:ring-4 focus:ring-blue-500/10 transition-all font-light text-base placeholder:text-slate-600"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="ivan@quantbet.ru"
              />
            </div>

            <div>
              <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-1.5 md:mb-2 uppercase tracking-widest">
                Пароль
              </label>
              <input
                type="password"
                required
                className="w-full bg-white/[0.02] border border-white/[0.05] rounded-xl md:rounded-2xl px-4 py-3 md:px-5 md:py-4 text-white focus:outline-none focus:border-blue-500/50 focus:bg-white/[0.05] focus:ring-4 focus:ring-blue-500/10 transition-all font-light text-base placeholder:text-slate-600"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
              />
            </div>

            <label className="flex items-start sm:items-center gap-3 rounded-xl border border-white/[0.05] bg-white/[0.02] px-4 py-3 cursor-pointer hover:bg-white/[0.04] transition-colors">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
                className="w-4 h-4 rounded text-blue-600 focus:ring-blue-500 bg-slate-800 border-slate-700 mt-0.5 sm:mt-0 shrink-0"
              />
              <div className="flex flex-col min-w-0">
                <span className="text-sm font-bold text-white">Запомнить меня</span>
                <span className="text-[11px] text-slate-500">Сохранять вход между сессиями браузера</span>
              </div>
            </label>

            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <Link href="/reset-password" className="text-xs md:text-sm text-blue-400 font-bold hover:text-blue-300 transition-colors">
                Забыли пароль?
              </Link>
              <span className="text-[10px] md:text-xs text-slate-500 text-left sm:text-right">
                Или напишите в поддержку
              </span>
            </div>

            <Button type="submit" isLoading={loading} className="w-full mt-4 md:mt-6">
              Войти в систему
            </Button>
          </form>

          <div className="mt-4 rounded-xl border border-blue-500/20 bg-blue-500/10 px-4 py-3 text-xs md:text-sm text-slate-300 leading-relaxed break-words">
            Забыли пароль? Напишите в поддержку:{' '}
            <a href="mailto:support@quantbet.ru" className="font-bold text-blue-400 hover:text-blue-300 transition-colors break-all">
              support@quantbet.ru
            </a>
          </div>

          {showOAuthSection && (
            <>
              <div className="mt-6 md:mt-8 flex items-center gap-4 before:h-px before:flex-1 before:bg-white/[0.05] after:h-px after:flex-1 after:bg-white/[0.05]">
                <span className="text-[10px] md:text-xs text-slate-500 uppercase tracking-widest font-bold whitespace-nowrap">
                  Или через
                </span>
              </div>

              <div className={`mt-6 md:mt-8 grid gap-3 md:gap-4 ${isGoogleOAuthEnabled && isYandexOAuthEnabled ? 'grid-cols-1 sm:grid-cols-2' : 'grid-cols-1'}`}>
                {isGoogleOAuthEnabled && (
                  <button
                    type="button"
                    onClick={() => setShowGoogleStub(true)}
                    className="w-full flex items-center justify-center gap-3 bg-white/[0.03] text-white font-medium py-3 text-sm md:text-base md:py-3.5 rounded-xl md:rounded-2xl transition-all duration-300 border border-white/[0.05] hover:bg-white/[0.08] hover:border-white/[0.2] hover:-translate-y-0.5 hover:shadow-[0_5px_15px_rgba(255,255,255,0.05)] active:scale-[0.98]"
                  >
                    <svg viewBox="0 0 24 24" className="w-5 h-5 shrink-0">
                      <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4" />
                      <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853" />
                      <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05" />
                      <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335" />
                    </svg>
                    Google
                  </button>
                )}

                {isYandexOAuthEnabled && (
                  <button
                    type="button"
                    onClick={() => handleOAuth('yandex')}
                    className="w-full flex items-center justify-center gap-3 bg-white/[0.03] text-white font-medium py-3 text-sm md:text-base md:py-3.5 rounded-xl md:rounded-2xl transition-all duration-300 border border-white/[0.05] hover:bg-white/[0.08] hover:border-white/[0.2] hover:-translate-y-0.5 hover:shadow-[0_5px_15px_rgba(255,255,255,0.05)] active:scale-[0.98]"
                  >
                    <svg viewBox="0 0 24 24" className="w-5 h-5 shrink-0" fill="none">
                      <path d="M12.9861 22.5L9.625 22.5L9.625 13.9167L5 6H8.56944L11.3056 11.2361L14.0417 6H17.5L12.9861 13.5694L12.9861 22.5Z" fill="#FC3F1D" />
                    </svg>
                    Яндекс
                  </button>
                )}
              </div>
            </>
          )}

          <div className="mt-8 md:mt-10 text-center text-slate-400 font-light text-xs md:text-sm">
            Нет аккаунта?{' '}
            <Link href="/register" className="text-blue-400 font-bold hover:text-blue-300 transition-colors">
              Зарегистрироваться
            </Link>
          </div>
        </div>
      </FadeIn>

      {showGoogleStub && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center px-4 bg-black/70 backdrop-blur-sm"
          onClick={() => setShowGoogleStub(false)}
        >
          <div
            className="relative w-full max-w-md glass border border-white/[0.08] rounded-3xl p-6 md:p-8 premium-shadow"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              onClick={() => setShowGoogleStub(false)}
              className="absolute top-4 right-4 text-slate-400 hover:text-white transition-colors"
              aria-label="Закрыть"
            >
              <X size={20} />
            </button>

            <div className="flex items-center justify-center w-14 h-14 rounded-2xl bg-blue-500/10 border border-blue-500/20 mx-auto mb-5">
              <Info size={26} className="text-blue-300" />
            </div>

            <h3 className="text-xl md:text-2xl font-black text-white text-center tracking-tight mb-3">
              Вход через Google временно недоступен
            </h3>

            <p className="text-sm md:text-base text-slate-400 font-light text-center leading-relaxed mb-6">
              Авторизация через Google сейчас недоступна для пользователей из России.
              Пожалуйста, войдите по email и паролю. Если у вас ещё нет аккаунта —
              зарегистрируйтесь, это займёт меньше минуты. Забыли пароль? Его можно восстановить.
            </p>

            <div className="space-y-3">
              <Button
                type="button"
                onClick={() => setShowGoogleStub(false)}
                className="w-full"
              >
                Войти по email
              </Button>

              <div className="flex items-center justify-center gap-4 text-xs md:text-sm">
                <Link
                  href="/register"
                  className="text-blue-400 font-bold hover:text-blue-300 transition-colors"
                >
                  Зарегистрироваться
                </Link>
                <span className="text-slate-600">•</span>
                <Link
                  href="/reset-password"
                  className="text-blue-400 font-bold hover:text-blue-300 transition-colors"
                >
                  Восстановить пароль
                </Link>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
