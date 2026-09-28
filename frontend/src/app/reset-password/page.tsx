'use client';
import { useState } from 'react';
import Link from 'next/link';
import { ArrowLeft, Mail, ShieldAlert } from 'lucide-react';
import { api } from '@/lib/api';
import { FadeIn } from '@/components/ui/fade-in';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';

export default function ResetPasswordPage() {
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setSuccessMessage('');

    try {
      const res = await api.forgotPassword(email);
      setSuccessMessage(
        res?.message || 'Если аккаунт существует, инструкция по восстановлению пароля будет отправлена на email или доступна через поддержку.'
      );
    } catch (err: any) {
      setError(err.message || 'Ошибка запроса на восстановление пароля');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#030712] px-4 relative overflow-hidden font-sans selection:bg-blue-500/30">
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[400px] md:w-[800px] h-[300px] md:h-[600px] bg-blue-600/10 blur-[100px] md:blur-[150px] rounded-full pointer-events-none mix-blend-screen"></div>

      <Link href="/login" className="absolute top-6 left-6 md:top-8 md:left-8 text-slate-400 hover:text-white transition-colors glass p-3 rounded-full hover:bg-white/[0.05] z-20">
        <ArrowLeft size={20} />
      </Link>

      <FadeIn direction="up" className="w-full max-w-md relative z-10">
        <div className="glass border-white/[0.05] p-6 sm:p-8 md:p-12 rounded-3xl md:rounded-[2.5rem] premium-shadow glow-border relative overflow-hidden">
          <div className="absolute top-0 inset-x-0 h-px bg-gradient-to-r from-transparent via-blue-500/50 to-transparent"></div>

          <div className="flex justify-center mb-6">
            <div className="bg-blue-500/10 w-14 h-14 rounded-2xl border border-blue-500/20 flex items-center justify-center">
              <ShieldAlert className="text-blue-400" size={24} />
            </div>
          </div>

          <h2 className="text-3xl md:text-4xl font-black text-center mb-2 tracking-tighter text-white">
            Восстановление пароля
          </h2>
          <p className="text-center text-slate-400 font-light mb-8 md:mb-10 text-sm md:text-base">
            Укажите email, привязанный к аккаунту
          </p>

          {error && (
            <div className="mb-6">
              <ErrorState message={error} />
            </div>
          )}

          {successMessage ? (
            <div className="space-y-5">
              <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/10 p-5 text-sm md:text-base text-slate-200 leading-relaxed">
                {successMessage}
              </div>

              <div className="rounded-2xl border border-blue-500/20 bg-blue-500/10 p-5 text-sm text-slate-300 leading-relaxed">
                MVP-режим: автоматическая отправка письма пока не подключена. Если доступ нужно восстановить срочно — напишите в поддержку:{' '}
                <a href="mailto:support@quantbet.ru" className="font-bold text-blue-400 hover:text-blue-300 transition-colors">
                  support@quantbet.ru
                </a>
              </div>

              <Link
                href="/login"
                className="w-full inline-flex items-center justify-center bg-white hover:bg-slate-200 text-slate-950 font-bold py-4 rounded-2xl transition-all"
              >
                Вернуться ко входу
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-5">
              <div>
                <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-1.5 md:mb-2 uppercase tracking-widest">
                  Email адрес
                </label>
                <div className="relative">
                  <Mail size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-500" />
                  <input
                    type="email"
                    required
                    className="w-full bg-white/[0.02] border border-white/[0.05] rounded-xl md:rounded-2xl pl-12 pr-4 py-3 md:px-12 md:py-4 text-white focus:outline-none focus:border-blue-500/50 focus:bg-white/[0.05] focus:ring-4 focus:ring-blue-500/10 transition-all font-light text-base placeholder:text-slate-600"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="ivan@quantbet.ru"
                  />
                </div>
              </div>

              <div className="rounded-xl border border-white/[0.05] bg-white/[0.02] p-4 text-xs md:text-sm text-slate-400 leading-relaxed">
                Для OAuth-аккаунтов через Google / Яндекс восстановление пароля не требуется — используйте вход через вашего провайдера.
              </div>

              <Button
                type="submit"
                isLoading={loading}
                className="w-full mt-2"
              >
                Запросить восстановление
              </Button>

              <div className="text-center text-slate-400 font-light text-xs md:text-sm">
                Вспомнили пароль?{' '}
                <Link href="/login" className="text-blue-400 font-bold hover:text-blue-300 transition-colors">
                  Войти
                </Link>
              </div>
            </form>
          )}
        </div>
      </FadeIn>
    </div>
  );
}