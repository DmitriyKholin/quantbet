'use client';

import { useState } from 'react';
import { api } from '@/lib/api';
import Link from 'next/link';
import { FadeIn } from '@/components/ui/fade-in';
import { ArrowLeft, CheckCircle2, ShieldCheck, Sparkles, X, Info } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';

export default function Register() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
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
      await api.register(email, password);
      const loginData = await api.login(email, password, true);

      if (!isProduction && loginData?.access_token) {
        api.persistToken(loginData.access_token, true);
      }

      window.location.href = '/dashboard';
    } catch (err: unknown) {
      const message =
        err instanceof Error ? err.message : 'Ошибка регистрации. Попробуйте снова.';
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  const handleOAuth = (provider: string) => {
    const baseUrl =
      process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
    window.location.href = `${baseUrl.replace('/api/v1', '')}/api/v1/oauth/${provider}/login`;
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#030712] px-4 relative overflow-hidden font-sans selection:bg-indigo-500/30 safe-container">
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[400px] md:w-[800px] h-[300px] md:h-[600px] bg-indigo-600/10 blur-[100px] md:blur-[150px] rounded-full pointer-events-none mix-blend-screen"></div>
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_top,rgba(99,102,241,0.08),transparent_35%)] pointer-events-none"></div>

      <Link
        href="/"
        className="absolute top-4 left-4 md:top-8 md:left-8 text-slate-400 hover:text-white transition-colors glass p-3 rounded-full hover:bg-white/[0.05] z-20"
        aria-label="Вернуться на главную"
      >
        <ArrowLeft size={20} />
      </Link>

      <FadeIn direction="up" className="w-full max-w-xl relative z-10 py-8">
        <div className="glass border-white/[0.05] p-5 sm:p-6 md:p-12 rounded-3xl md:rounded-[2.5rem] premium-shadow glow-border relative overflow-hidden">
          <div className="absolute top-0 inset-x-0 h-px bg-gradient-to-r from-transparent via-indigo-500/50 to-transparent"></div>

          <div className="text-center mb-6 md:mb-8">
            <div className="inline-flex items-center gap-2 rounded-full border border-indigo-500/20 bg-indigo-500/10 px-4 py-2 text-[10px] md:text-xs font-mono uppercase tracking-[0.18em] text-indigo-300 mb-4">
              <span className="w-2 h-2 rounded-full bg-indigo-400 animate-pulse"></span>
              Instant access to QuantBet
            </div>

            <h2 className="text-3xl md:text-4xl font-black text-center mb-2 tracking-tighter text-white">
              Создайте аккаунт
              <br />
              и войдите в терминал
            </h2>
            <p className="text-center text-slate-400 font-light text-sm md:text-base max-w-md mx-auto">
              Получите доступ к футбольной аналитике, AI-контексту матчей, модельным сигналам и рабочему интерфейсу для профессионального разбора событий.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-6 md:mb-8">
            <div className="rounded-2xl border border-white/[0.05] bg-white/[0.03] px-4 py-3 text-left">
              <div className="flex items-center gap-2 text-indigo-300 text-[10px] md:text-[11px] font-mono uppercase tracking-[0.12em] mb-2 break-words leading-snug">
                <Sparkles size={14} />
                Быстрый старт
              </div>
              <div className="text-xs md:text-sm text-slate-300 leading-relaxed">
                Доступ к платформе сразу после входа.
              </div>
            </div>

            <div className="rounded-2xl border border-white/[0.05] bg-white/[0.03] px-4 py-3 text-left">
              <div className="flex items-center gap-2 text-indigo-300 text-[10px] md:text-[11px] font-mono uppercase tracking-[0.12em] mb-2 break-words leading-snug">
                <CheckCircle2 size={14} />
                Без лишней рутины
              </div>
              <div className="text-xs md:text-sm text-slate-300 leading-relaxed">
                Все ключевые сигналы и контекст уже собраны внутри.
              </div>
            </div>

            <div className="rounded-2xl border border-white/[0.05] bg-white/[0.03] px-4 py-3 text-left">
              <div className="flex items-center gap-2 text-indigo-300 text-[10px] md:text-[11px] font-mono uppercase tracking-[0.12em] mb-2 break-words leading-snug">
                <ShieldCheck size={14} />
                Сильная аналитика
              </div>
              <div className="text-xs md:text-sm text-slate-300 leading-relaxed">
                Для тех, кто ценит структуру, скорость и качество анализа.
              </div>
            </div>
          </div>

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
                className="w-full bg-white/[0.02] border border-white/[0.05] rounded-xl md:rounded-2xl px-4 py-3 md:px-5 md:py-4 text-white focus:outline-none focus:border-indigo-500/50 focus:bg-white/[0.05] focus:ring-4 focus:ring-indigo-500/10 transition-all font-light text-base placeholder:text-slate-600"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="ivan@quantbet.ru"
                autoComplete="email"
              />
            </div>

            <div>
              <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-1.5 md:mb-2 uppercase tracking-widest">
                Пароль
              </label>
              <input
                type="password"
                required
                minLength={6}
                className="w-full bg-white/[0.02] border border-white/[0.05] rounded-xl md:rounded-2xl px-4 py-3 md:px-5 md:py-4 text-white focus:outline-none focus:border-indigo-500/50 focus:bg-white/[0.05] focus:ring-4 focus:ring-indigo-500/10 transition-all font-light text-base placeholder:text-slate-600"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Минимум 6 символов"
                autoComplete="new-password"
              />
              <div className="mt-2 text-[11px] md:text-xs text-slate-500 font-light">
                Регистрация занимает меньше минуты.
              </div>
            </div>

            <Button
              type="submit"
              isLoading={loading}
              className="w-full mt-4 md:mt-6 bg-indigo-600 hover:bg-indigo-500 shadow-[0_0_30px_rgba(79,70,229,0.3)]"
            >
              Создать аккаунт и войти
            </Button>
          </form>

          {showOAuthSection && (
            <>
              <div className="mt-6 md:mt-8 flex items-center gap-4 before:h-px before:flex-1 before:bg-white/[0.05] after:h-px after:flex-1 after:bg-white/[0.05]">
                <span className="text-[10px] md:text-xs text-slate-500 uppercase tracking-widest font-bold whitespace-nowrap">
                  Или через
                </span>
              </div>

              <div
                className={`mt-6 md:mt-8 grid gap-3 md:gap-4 ${
                  isGoogleOAuthEnabled && isYandexOAuthEnabled
                    ? 'grid-cols-1 sm:grid-cols-2'
                    : 'grid-cols-1'
                }`}
              >
                {isGoogleOAuthEnabled && (
                  <button
                    type="button"
                    onClick={() => setShowGoogleStub(true)}
                    className="w-full flex items-center justify-center gap-3 bg-white/[0.03] text-white font-medium py-3 text-sm md:text-base md:py-3.5 rounded-xl md:rounded-2xl transition-all duration-300 border border-white/[0.05] hover:bg-white/[0.08] hover:border-white/[0.2] hover:-translate-y-0.5 hover:shadow-[0_5px_15px_rgba(255,255,255,0.05)] active:scale-[0.98]"
                  >
                    <svg viewBox="0 0 24 24" className="w-5 h-5 shrink-0">
                      <path
                        d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                        fill="#4285F4"
                      />
                      <path
                        d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                        fill="#34A853"
                      />
                      <path
                        d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
                        fill="#FBBC05"
                      />
                      <path
                        d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
                        fill="#EA4335"
                      />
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
                    <svg
                      viewBox="0 0 24 24"
                      className="w-5 h-5 shrink-0"
                      fill="none"
                    >
                      <path
                        d="M12.9861 22.5L9.625 22.5L9.625 13.9167L5 6H8.56944L11.3056 11.2361L14.0417 6H17.5L12.9861 13.5694L12.9861 22.5Z"
                        fill="#FC3F1D"
                      />
                    </svg>
                    Яндекс
                  </button>
                )}
              </div>
            </>
          )}

          <div className="mt-8 md:mt-10 text-center text-slate-400 font-light text-xs md:text-sm">
            Уже есть аккаунт?{' '}
            <Link
              href="/login"
              className="text-indigo-400 font-bold hover:text-indigo-300 transition-colors"
            >
              Войти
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

            <div className="flex items-center justify-center w-14 h-14 rounded-2xl bg-indigo-500/10 border border-indigo-500/20 mx-auto mb-5">
              <Info size={26} className="text-indigo-300" />
            </div>

            <h3 className="text-xl md:text-2xl font-black text-white text-center tracking-tight mb-3">
              Вход через Google временно недоступен
            </h3>

            <p className="text-sm md:text-base text-slate-400 font-light text-center leading-relaxed mb-6">
              Авторизация через Google сейчас недоступна для пользователей из России.
              Пожалуйста, зарегистрируйтесь по email и паролю — это займёт меньше минуты.
              Если у вас уже есть аккаунт, войдите или восстановите пароль.
            </p>

            <div className="space-y-3">
              <Button
                type="button"
                onClick={() => setShowGoogleStub(false)}
                className="w-full bg-indigo-600 hover:bg-indigo-500 shadow-[0_0_30px_rgba(79,70,229,0.3)]"
              >
                Зарегистрироваться по email
              </Button>

              <div className="flex items-center justify-center gap-4 text-xs md:text-sm">
                <Link
                  href="/login"
                  className="text-indigo-400 font-bold hover:text-indigo-300 transition-colors"
                >
                  Войти
                </Link>
                <span className="text-slate-600">•</span>
                <Link
                  href="/reset-password"
                  className="text-indigo-400 font-bold hover:text-indigo-300 transition-colors"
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
