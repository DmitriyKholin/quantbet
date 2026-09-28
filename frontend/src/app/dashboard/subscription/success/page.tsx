'use client';
import { useEffect } from 'react';
import { CheckCircle } from 'lucide-react';
import { api } from '@/lib/api';

export default function SuccessPage() {
  useEffect(() => {
    const refetchSub = async () => {
      try {
        await api.getSubscription();
      } catch (err) {
        console.error('Failed to refetch subscription:', err);
      }
    };

    refetchSub();
  }, []);

  return (
    <div className="w-full max-w-2xl mx-auto px-4 sm:px-5 md:px-0 py-6 sm:py-8 md:py-10">
      <div className="text-center bg-slate-900 border border-slate-800 p-6 sm:p-8 md:p-10 lg:p-12 rounded-[1.75rem] sm:rounded-[2rem] md:rounded-3xl shadow-2xl">
        <CheckCircle
          size={64}
          className="text-emerald-500 mx-auto mb-5 sm:mb-6 md:mb-7 sm:w-[72px] sm:h-[72px] md:w-20 md:h-20"
        />

        <h1 className="text-2xl sm:text-3xl md:text-4xl font-black text-white mb-4 tracking-tight break-words">
          Платеж успешно получен
        </h1>

        <p className="text-slate-400 text-sm sm:text-base md:text-lg leading-relaxed mb-6 sm:mb-8 md:mb-10 max-w-xl mx-auto">
          Спасибо за покупку. Ваша подписка PRO сейчас обрабатывается и вскоре станет активной.
        </p>

        <a
          href="/dashboard"
          className="inline-flex w-full sm:w-auto items-center justify-center bg-blue-600 hover:bg-blue-700 text-white font-bold py-3.5 sm:py-4 px-6 sm:px-8 md:px-10 rounded-xl transition-all shadow-lg shadow-blue-500/20 text-sm sm:text-base"
        >
          Перейти в Обзор
        </a>
      </div>
    </div>
  );
}