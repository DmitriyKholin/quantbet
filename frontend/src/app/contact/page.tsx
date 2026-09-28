'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Mail, MessageSquare, ShieldCheck } from 'lucide-react';
import { api } from '@/lib/api';
import { FadeIn } from '@/components/ui/fade-in';
import { GlowCard } from '@/components/ui/glow-card';
import { MagneticButton } from '@/components/ui/magnetic-button';
import { QbMark } from '@/components/brand/qb-mark';

export default function ContactPage() {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [message, setMessage] = useState('');
  const [sent, setSent] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await api.sendContactMessage(name, email, message);
      setSent(true);
      setName('');
      setEmail('');
      setMessage('');
    } catch (err: any) {
      alert(err.message || 'Ошибка отправки сообщения');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#030712] text-slate-50 font-sans selection:bg-blue-500/30 overflow-x-hidden safe-container">
      <nav className="fixed top-0 left-0 w-full z-50 glass border-b-0 border-white/[0.05]">
        <div className="flex justify-between items-center px-4 py-3 md:p-6 max-w-7xl mx-auto w-full relative gap-3">
          <Link href="/" className="flex-1 min-w-0 flex items-center">
            <span className="text-lg sm:text-xl md:text-2xl font-black text-white tracking-tighter hover:text-blue-400 transition-colors duration-300 truncate">
              Quant<span className="text-blue-500">Bet</span>
            </span>
          </Link>

          <div className="absolute left-1/2 -translate-x-1/2 hidden sm:block">
            <Link href="/" className="block hover-logo-neon transition-all duration-300">
              <QbMark animated ambient className="w-8 h-8 md:w-10 md:h-10" />
            </Link>
          </div>

          <div className="flex-1 flex items-center justify-end gap-2 sm:gap-3 md:gap-6 min-w-0">
            <Link href="/pricing" className="text-sm font-medium text-slate-400 hover:text-white transition-colors hidden lg:block">Тарифы</Link>
            <Link href="/faq" className="text-sm font-medium text-slate-400 hover:text-white transition-colors hidden lg:block">База знаний</Link>
            <div className="h-4 w-px bg-slate-800 hidden lg:block"></div>
            <Link href="/login" className="text-slate-300 hover:text-white font-medium text-xs sm:text-sm transition-colors whitespace-nowrap">Войти</Link>
            <Link
              href="/register"
              className="bg-white text-slate-950 hover:bg-slate-200 font-bold px-3 py-1.5 sm:px-4 sm:py-2 md:px-5 md:py-2.5 rounded-full transition-all text-[11px] sm:text-xs md:text-sm shadow-[0_0_20px_rgba(255,255,255,0.15)] hover:shadow-[0_0_30px_rgba(255,255,255,0.3)] hover:-translate-y-0.5 duration-300 whitespace-nowrap"
            >
              Регистрация
            </Link>
          </div>
        </div>
      </nav>

      <main className="flex-1 max-w-6xl mx-auto w-full px-4 sm:px-5 md:px-6 pt-28 sm:pt-32 md:pt-40 pb-16 md:pb-20 grid lg:grid-cols-2 gap-10 md:gap-16 items-start lg:items-center relative">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[300px] md:w-[800px] h-[300px] md:h-[800px] bg-blue-600/5 blur-[80px] md:blur-[150px] rounded-full pointer-events-none mix-blend-screen"></div>

        <FadeIn direction="right" className="relative z-10 mt-4 md:mt-0">
          <h1 className="text-[2rem] sm:text-4xl md:text-[5rem] font-black mb-4 md:mb-6 tracking-tighter leading-[1.05] md:leading-tight text-white text-center lg:text-left break-words text-balance">
            Служба поддержки
          </h1>
          <p className="text-slate-400 text-sm sm:text-base md:text-xl mb-8 md:mb-12 leading-relaxed font-light text-center lg:text-left">
            Нужна помощь с аккаунтом, лицензией или настройками терминала? Напишите нам, мы стараемся отвечать в течение 24 часов.
          </p>

          <div className="space-y-4 md:space-y-6">
            <GlowCard className="p-5 md:p-8 rounded-[1.5rem] md:rounded-[2rem] group">
              <div className="flex flex-col sm:flex-row sm:items-center gap-4 sm:gap-6 text-center sm:text-left min-w-0">
                <div className="bg-blue-500/10 p-4 rounded-2xl border border-blue-500/20 group-hover:scale-110 transition-transform duration-500 mx-auto sm:mx-0 inline-flex shrink-0">
                  <Mail className="text-blue-400" size={24} />
                </div>
                <div className="min-w-0">
                  <div className="text-[10px] text-slate-500 font-bold uppercase tracking-widest mb-1">Email Поддержка</div>
                  <a
                    href="mailto:support@quantbet.ru"
                    className="text-lg sm:text-xl md:text-2xl text-white font-black hover:text-blue-400 transition-colors tracking-tight break-all"
                  >
                    support@quantbet.ru
                  </a>
                </div>
              </div>
            </GlowCard>

            <GlowCard className="p-5 md:p-8 rounded-[1.5rem] md:rounded-[2rem] group">
              <div className="flex flex-col sm:flex-row sm:items-center gap-4 sm:gap-6 text-center sm:text-left min-w-0">
                <div className="bg-blue-500/10 p-4 rounded-2xl border border-blue-500/20 group-hover:scale-110 transition-transform duration-500 mx-auto sm:mx-0 inline-flex shrink-0">
                  <MessageSquare className="text-blue-400" size={24} />
                </div>
                <div className="min-w-0">
                  <div className="text-[10px] text-slate-500 font-bold uppercase tracking-widest mb-1">Telegram Чат</div>
                  <a
                    href="https://t.me/DmitriyKh0"
                    target="_blank"
                    rel="noreferrer"
                    className="text-lg sm:text-xl md:text-2xl text-white font-black hover:text-blue-400 transition-colors tracking-tight break-all"
                  >
                    @DmitriyKh0
                  </a>
                </div>
              </div>
            </GlowCard>
          </div>
        </FadeIn>

        <FadeIn direction="left" delay={0.2} className="relative z-10">
          <div className="glass border-white/[0.05] p-5 sm:p-6 md:p-14 rounded-[2rem] md:rounded-[3rem] premium-shadow relative overflow-hidden glow-border bg-[#0a0f1a]">
            <div className="absolute top-0 right-0 w-[200px] md:w-[300px] h-[200px] md:h-[300px] bg-blue-500/10 blur-[60px] md:blur-[100px] rounded-full pointer-events-none mix-blend-screen"></div>

            <h2 className="text-2xl sm:text-3xl md:text-4xl font-black mb-6 md:mb-8 relative z-10 text-white tracking-tighter break-words">
              Отправить сообщение
            </h2>

            {sent ? (
              <div className="bg-emerald-500/10 border border-emerald-500/20 p-5 sm:p-6 md:p-8 rounded-[1.5rem] md:rounded-[2rem] text-center relative z-10 backdrop-blur-sm mt-6 md:mt-10">
                <p className="font-black text-2xl md:text-3xl text-emerald-400 mb-3 md:mb-4 tracking-tight">
                  Запрос передан в обработку
                </p>
                <p className="text-slate-300 text-sm sm:text-base md:text-lg font-light leading-relaxed">
                  Мы получили ваше обращение и свяжемся с вами по указанному email.
                </p>
                <button
                  onClick={() => setSent(false)}
                  className="mt-6 md:mt-8 glass text-white font-bold px-6 py-4 md:px-8 md:py-5 rounded-2xl hover:bg-white/[0.05] transition-all duration-300 w-full"
                >
                  Новый запрос
                </button>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-5 md:space-y-6 relative z-10">
                <div>
                  <label className="block text-[10px] font-bold text-slate-500 mb-1.5 md:mb-2 uppercase tracking-widest">Ваше имя</label>
                  <input
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                    className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-xl md:rounded-2xl px-4 py-3 md:px-5 md:py-4 text-white focus:outline-none focus:border-blue-500/50 focus:bg-blue-900/10 focus:ring-4 focus:ring-blue-500/10 transition-all text-base md:text-lg font-light placeholder:text-slate-600"
                    placeholder="Иван Иванов"
                  />
                </div>

                <div>
                  <label className="block text-[10px] font-bold text-slate-500 mb-1.5 md:mb-2 uppercase tracking-widest">Email адрес</label>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                    className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-xl md:rounded-2xl px-4 py-3 md:px-5 md:py-4 text-white focus:outline-none focus:border-blue-500/50 focus:bg-blue-900/10 focus:ring-4 focus:ring-blue-500/10 transition-all text-base md:text-lg font-light placeholder:text-slate-600"
                    placeholder="john@example.com"
                  />
                </div>

                <div>
                  <label className="block text-[10px] font-bold text-slate-500 mb-1.5 md:mb-2 uppercase tracking-widest">Сообщение</label>
                  <textarea
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    required
                    rows={5}
                    className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-xl md:rounded-2xl px-4 py-3 md:px-5 md:py-4 text-white focus:outline-none focus:border-blue-500/50 focus:bg-blue-900/10 focus:ring-4 focus:ring-blue-500/10 transition-all resize-y text-base md:text-lg font-light placeholder:text-slate-600 min-h-[140px]"
                    placeholder="Опишите ваш вопрос..."
                  ></textarea>
                </div>

                <div className="pt-2 md:pt-4 w-full">
                  <MagneticButton className="w-full">
                    <button
                      type="submit"
                      disabled={loading}
                      className="w-full bg-blue-600 hover:bg-blue-500 text-white font-black py-4 md:py-5 rounded-xl md:rounded-2xl text-base md:text-lg transition-all shadow-[0_0_30px_rgba(37,99,235,0.3)] hover:-translate-y-1 disabled:opacity-50 disabled:hover:translate-y-0"
                    >
                      {loading ? 'Отправка...' : 'Отправить сообщение'}
                    </button>
                  </MagneticButton>
                </div>
              </form>
            )}
          </div>
        </FadeIn>
      </main>

      <footer className="border-t border-white/[0.05] bg-[#030712] pt-14 md:pt-24 pb-8 md:pb-12 px-4 sm:px-6 mt-auto w-full relative">
        <div className="max-w-7xl mx-auto grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-8 sm:gap-10 md:gap-12 mb-10 md:mb-16 relative z-10">
          <div className="sm:col-span-2 lg:col-span-5">
            <Link href="/" className="flex items-center gap-3 mb-6 md:mb-8 group w-max max-w-full">
              <QbMark className="w-8 h-8 group-hover:scale-110 transition-transform duration-500 shrink-0" />
              <span className="text-xl sm:text-2xl font-black text-white tracking-tighter">Quant<span className="text-blue-500">Bet</span></span>
            </Link>
            <p className="text-slate-400 text-sm sm:text-base md:text-lg mb-6 md:mb-10 max-w-sm leading-relaxed font-light">
              Профессиональные предиктивные модели и ИИ-менеджмент рисков для ставок на спорт. Создано для инвесторов, ориентированных на долгосрочную доходность.
            </p>
            <a
              href="mailto:support@quantbet.ru"
              className="inline-flex max-w-full items-center gap-3 px-4 py-3 md:px-6 md:py-3 rounded-xl glass text-slate-300 hover:text-white hover:border-white/[0.1] transition-all font-medium group hover-neon-cyan text-sm md:text-base break-all"
            >
              <Mail size={18} className="text-cyan-400 group-hover:scale-110 transition-transform shrink-0" /> support@quantbet.ru
            </a>
          </div>

          <div className="lg:col-span-2 lg:col-start-7">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Продукт</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/pricing" className="hover:text-cyan-400 transition-colors flex items-center gap-2">Тарифы</Link></li>
              <li><Link href="/faq" className="hover:text-cyan-400 transition-colors flex items-center gap-2">База знаний</Link></li>
              <li><Link href="/login" className="hover:text-cyan-400 transition-colors flex items-center gap-2">Вход</Link></li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Поддержка</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/contact" className="hover:text-cyan-400 transition-colors flex items-center gap-2">Служба поддержки</Link></li>
              <li><a href="https://t.me/DmitriyKh0" target="_blank" rel="noreferrer" className="hover:text-cyan-400 transition-colors flex items-center gap-2">Telegram Чат</a></li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Legal</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/legal/terms" className="hover:text-cyan-400 transition-colors">Соглашение</Link></li>
              <li><Link href="/legal/privacy" className="hover:text-cyan-400 transition-colors">Конфиденциальность</Link></li>
              <li><Link href="/legal/responsible-gambling" className="text-orange-400 hover:text-orange-300 transition-colors flex items-center gap-2"><ShieldCheck size={14} />Ответственная игра</Link></li>
            </ul>
          </div>
        </div>

        <div className="max-w-7xl mx-auto pt-6 md:pt-8 border-t border-white/[0.05] flex flex-col md:flex-row items-center justify-between gap-4 text-xs md:text-sm text-slate-500 font-medium relative z-10">
          <div className="text-center md:text-left">&copy; {new Date().getFullYear()} QuantBet. Все права защищены.</div>
          <div className="text-center md:text-right max-w-md font-light">
            Отказ от ответственности: QuantBet — это ПО для статистического анализа, а не букмекерская контора. Ставки сопряжены с риском.
          </div>
        </div>
      </footer>
    </div>
  );
}