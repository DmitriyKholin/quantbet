'use client';
import { useEffect, useState, Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import { useAuth } from '@/contexts/AuthContext';
import Link from 'next/link';
import { FadeIn } from '@/components/ui/fade-in';
import { AlertCircle } from 'lucide-react';
import { QbLoader } from '@/components/brand/qb-loader';

function CallbackContent() {
  const searchParams = useSearchParams();
  const { login } = useAuth();
  const [error, setError] = useState('');

  useEffect(() => {
    const token = searchParams.get('token');
    const errorParam = searchParams.get('error');

    if (errorParam) {
      switch (errorParam) {
        case 'GoogleNotConfigured':
          setError('Авторизация через Google временно недоступна (не настроены ключи).');
          break;
        case 'YandexNotConfigured':
          setError('Авторизация через Яндекс временно недоступна (не настроены ключи).');
          break;
        case 'GoogleAuthFailed':
          setError('Не удалось авторизоваться через Google. Пожалуйста, попробуйте еще раз.');
          break;
        case 'YandexAuthFailed':
          setError('Не удалось авторизоваться через Яндекс. Пожалуйста, попробуйте еще раз.');
          break;
        case 'NoEmailProvided':
          setError('Ваш аккаунт соцсети не предоставил email. Для работы системы email обязателен.');
          break;
        default:
          setError('Произошла неизвестная ошибка при авторизации. Пожалуйста, обратитесь в поддержку.');
      }
      return;
    }

    if (token) {
      login(token).catch((err) => {
        console.error('Login failed:', err);
        setError('Не удалось выполнить вход через провайдера. Пожалуйста, попробуйте еще раз.');
      });
      return;
    }

    login().catch((err) => {
      console.error('Cookie login failed:', err);
      setError('Не удалось выполнить вход через cookie-сессию. Пожалуйста, попробуйте еще раз.');
    });
  }, [searchParams, login]);

  if (error) {
    return (
      <FadeIn direction="up" className="w-full text-center">
        <div className="inline-flex justify-center items-center w-14 h-14 sm:w-16 sm:h-16 md:w-20 md:h-20 rounded-2xl md:rounded-3xl glass border-red-500/30 mb-5 sm:mb-6 md:mb-8 shadow-lg">
          <AlertCircle
            size={28}
            className="text-red-400 drop-shadow-[0_0_10px_rgba(239,68,68,0.5)] sm:w-8 sm:h-8 md:w-10 md:h-10"
          />
        </div>

        <h2 className="text-2xl sm:text-3xl md:text-4xl font-black text-white mb-4 tracking-tighter break-words">
          Ошибка авторизации
        </h2>

        <div className="bg-red-500/10 border border-red-500/20 text-slate-300 p-4 sm:p-5 md:p-6 rounded-xl md:rounded-2xl mb-6 md:mb-8 font-light leading-relaxed text-sm sm:text-base break-words">
          {error}
        </div>

        <Link
          href="/login"
          className="inline-flex w-full sm:w-auto items-center justify-center glass hover:bg-white/[0.05] text-white font-bold py-3.5 md:py-4 px-5 sm:px-6 md:px-8 rounded-xl md:rounded-2xl transition-all shadow-lg text-sm md:text-base"
        >
          Вернуться на страницу входа
        </Link>
      </FadeIn>
    );
  }

  return (
    <FadeIn direction="up" className="w-full flex justify-center">
      <QbLoader text="Устанавливаем соединение..." className="scale-[0.9] sm:scale-100" />
    </FadeIn>
  );
}

export default function OAuthCallbackPage() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-[#030712] px-4 sm:px-5 md:px-6 py-6 sm:py-8 relative overflow-hidden font-sans safe-container">
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[260px] sm:w-[340px] md:w-[600px] h-[260px] sm:h-[340px] md:h-[600px] bg-blue-600/10 blur-[70px] sm:blur-[90px] md:blur-[150px] rounded-full pointer-events-none mix-blend-screen"></div>

      <div className="w-full max-w-lg relative z-10">
        <div className="glass border-white/[0.05] px-4 py-6 sm:px-6 sm:py-8 md:px-10 md:py-12 lg:px-16 lg:py-16 rounded-[1.75rem] sm:rounded-[2rem] md:rounded-[3rem] premium-shadow relative overflow-hidden flex flex-col items-center justify-center min-h-[280px] sm:min-h-[320px] md:min-h-[400px]">
          <Suspense fallback={<QbLoader text="Инициализация провайдера..." className="scale-[0.9] sm:scale-100" />}>
            <CallbackContent />
          </Suspense>
        </div>
      </div>
    </div>
  );
}