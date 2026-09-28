import type { Metadata } from 'next';
import Link from 'next/link';
import { Activity, BrainCircuit, TrendingUp, Mail, ArrowRight, ShieldCheck, CheckCircle2, BarChart2, AlertTriangle } from 'lucide-react';
import { FadeIn } from '@/components/ui/fade-in';
import { GlowCard } from '@/components/ui/glow-card';
import { MagneticButton } from '@/components/ui/magnetic-button';
import { QbMark } from '@/components/brand/qb-mark';
import { HeroWaveTransition } from '@/components/hero/hero-wave-transition';
import { HeroScrollMarquee } from '@/components/hero/hero-scroll-marquee';
import { ScrollParallaxLayer } from '@/components/ui/scroll-parallax-layer';
import { SubtleParallax } from '@/components/ui/subtle-parallax';
import { ShimmerHighlight } from '@/components/ui/shimmer-highlight';
import { LandingBridgeBand } from '@/components/ui/landing-bridge-band';
import { GlobalContourPattern } from '@/components/ui/global-contour-pattern';
import { JsonLd } from '@/components/seo/json-ld';
import { TrackRecordBand } from '@/components/seo/track-record-band';
import { DemoMatchCard } from '@/components/ui/demo-match-card';
import { LeagueEceChart } from '@/components/ui/league-ece-chart';
import { TerminalPreview } from '@/components/ui/terminal-preview';
import { LandingFaq } from '@/components/ui/landing-faq';
import { SocialLinks } from '@/components/ui/social-links';
import { PROOF, MEASUREMENTS } from '@/lib/proof-stats';

export const metadata: Metadata = {
  title: { absolute: 'QuantBet | Вероятностная модель футбола с открытой погрешностью' },
  description:
    `Футбольная аналитика с проверяемой точностью: Brier ${PROOF.prodBrier} против ${PROOF.prodMarket} у Pinnacle, калибровка ${PROOF.prodEcePct}%, ${PROOF.nValidated} матчей out-of-sample. Вероятности, расхождения с рынком и движение линии в одном терминале.`,
  alternates: { canonical: '/' },
  openGraph: {
    title: { absolute: 'QuantBet | Вероятностная модель футбола с открытой погрешностью' },
    description: `Brier ${PROOF.prodBrier} · рынок ${PROOF.prodMarket} · ECE ${PROOF.prodEcePct}%. Публикуем и метрику, и погрешность.`,
    url: '/', siteName: 'QuantBet', type: 'website',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'QuantBet | Вероятностная модель футбола',
    description: `Brier ${PROOF.prodBrier}, калибровка ${PROOF.prodEcePct}%, ${PROOF.nValidated} матчей out-of-sample.`,
  },
};

const NAV_DESKTOP = [
  { href: '/predictions', label: 'Прогнозы' },
  { href: '/champions-league/predictions', label: 'Champions League', short: 'ЛЧ' },
  { href: '/tools', label: 'Инструменты', short: 'Инстр.' },
  { href: '/breakdowns', label: 'Разборы' },
  { href: '/pricing', label: 'Тарифы' },
  { href: '/faq', label: 'База знаний', short: 'FAQ' },
];

const NAV_MOBILE = [
  { href: '/predictions', label: 'Прогнозы' },
  { href: '/champions-league/predictions', label: 'Champions League' },
  { href: '/tools', label: 'Инструменты' },
  { href: '/breakdowns', label: 'Разборы' },
  { href: '/pricing', label: 'Тарифы' },
  { href: '/faq', label: 'База знаний' },
];

export default function LandingPage() {
  const softwareSchema = {
    '@context': 'https://schema.org', '@type': 'SoftwareApplication',
    name: 'QuantBet', applicationCategory: 'SportsApplication', operatingSystem: 'Web',
    url: 'https://quantbet.ru',
    description: 'Платформа футбольной аналитики: вероятностная модель с открытыми метриками точности.',
    offers: { '@type': 'Offer', price: String(PROOF.priceFrom), priceCurrency: 'RUB', category: 'subscription' },
  };
  const organizationSchema = {
    '@context': 'https://schema.org', '@type': 'Organization',
    name: 'QuantBet', url: 'https://quantbet.ru',
    sameAs: [
      'https://youtube.com/@quantbetqq',
      'https://www.instagram.com/quantbet.ru',
      'https://t.me/bald_charlatan',
    ],
  };
  const websiteSchema = {
    '@context': 'https://schema.org', '@type': 'WebSite',
    name: 'QuantBet', url: 'https://quantbet.ru', inLanguage: 'ru-RU',
    publisher: { '@type': 'Organization', name: 'QuantBet' },
  };

  return (
    <div className="min-h-screen flex flex-col text-slate-50 font-sans selection:bg-cyan-400/30 overflow-x-hidden bg-[#030712] safe-container">
      <JsonLd data={[softwareSchema, organizationSchema, websiteSchema]} />
      <GlobalContourPattern />

      {/* ═══════════ NAV ═══════════ */}
      <nav className="sticky top-0 left-0 z-50 w-full glass border-b border-white/[0.05]">
        <div className="mx-auto flex w-full max-w-7xl items-center justify-between gap-3 px-3 py-3 md:px-6 md:py-4">

          {/* Логотип + навигация — всё слева, без центральной колонки */}
          <div className="flex min-w-0 items-center gap-1">
            <Link href="/" className="mr-1 flex shrink-0 items-center gap-2 lg:mr-3 hover-logo-neon transition-all duration-300">
              <QbMark animated ambient className="hidden h-7 w-7 sm:block md:h-8 md:w-8" />
              <span className="whitespace-nowrap text-[19px] font-black tracking-tighter text-white transition-colors duration-300 hover:text-cyan-400 md:text-2xl">
                Quant<span className="text-blue-500">Bet</span>
              </span>
            </Link>

            <div className="hidden min-w-0 items-center gap-0.5 lg:flex">
              {NAV_DESKTOP.map(({ href, label, short }) => (
                <Link
                  key={href}
                  href={href}
                  className="whitespace-nowrap rounded-full px-2.5 py-1.5 text-xs font-semibold text-slate-400 transition-colors hover:bg-white/[0.06] hover:text-white"
                >
                  <span className="xl:hidden">{short ?? label}</span>
                  <span className="hidden xl:inline">{label}</span>
                </Link>
              ))}
            </div>
          </div>

          {/* Соцсети + вход + CTA */}
          <div className="flex shrink-0 items-center gap-2 md:gap-3">
            <SocialLinks variant="icons" className="hidden md:flex" />
            <div className="hidden h-4 w-px bg-slate-800 md:block" />
            <Link href="/login" className="whitespace-nowrap text-[13px] font-medium text-slate-300 transition-colors hover:text-white md:text-sm">
              Войти
            </Link>
            <Link
              href="/register"
              className="whitespace-nowrap rounded-full bg-white px-3.5 py-2 text-[13px] font-bold text-slate-950 shadow-[0_0_20px_rgba(255,255,255,0.15)] transition-all duration-300 hover:-translate-y-0.5 hover:bg-slate-200 hover:shadow-[0_0_30px_rgba(255,255,255,0.3)] md:px-5 md:py-2.5 md:text-sm"
            >
              <span className="sm:hidden">Начать</span>
              <span className="hidden sm:inline">Начать бесплатно</span>
            </Link>
          </div>
        </div>

        {/* Мобильная навигация: пилюли + соцсети отдельной строкой */}
        <div className="lg:hidden">
          <div className="mobile-seo-nav-row mx-auto grid w-full max-w-7xl grid-cols-3 gap-2 px-3 pb-2">
            {NAV_MOBILE.map(({ href, label }) => (
              <Link
                key={href}
                href={href}
                className="inline-flex w-full min-w-0 items-center justify-center truncate rounded-full border border-white/[0.08] bg-white/[0.03] px-2 py-1.5 text-[11px] font-bold text-slate-300 transition hover:border-blue-500/40 hover:bg-blue-500/10 hover:text-blue-300"
              >
                {label}
              </Link>
            ))}
          </div>
          <div className="flex items-center justify-center gap-2 pb-2.5 md:hidden">
            <SocialLinks variant="icons" />
          </div>
        </div>
      </nav>

      <HeroWaveTransition />

      {/* ═══════════ HERO ═══════════ */}
      <div className="relative z-50 flex flex-col items-center justify-center px-4 mt-0 md:-mt-6 lg:-mt-8 mb-10 sm:mb-14 md:mb-16 w-full">
        <FadeIn delay={0.15} direction="up" mode="blur" className="flex flex-col gap-6 w-full items-center">

          <div className="text-center max-w-4xl px-2 sm:px-4">
            <div className="inline-flex max-w-full flex-wrap justify-center items-center gap-2 rounded-full border border-cyan-500/20 bg-cyan-500/10 px-3 sm:px-4 py-2 text-[9px] sm:text-[10px] md:text-xs font-mono uppercase tracking-[0.12em] sm:tracking-[0.18em] text-cyan-300 mb-5">
              <span className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse" />
              CatBoost + Poisson · {PROOF.nFeatures} признаков · {PROOF.nLeagues} лиг
            </div>

            <h2 className="mx-auto text-2xl sm:text-4xl md:text-5xl font-black tracking-tight leading-[1.08] text-white text-balance">
              Никто в нише не публикует
              <br />
              <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-cyan-300">
                собственную погрешность
              </span>
            </h2>

            <p className="mt-4 md:mt-5 text-sm sm:text-base md:text-lg text-slate-400 font-light leading-relaxed max-w-2xl mx-auto">
              Мы измеряем, насколько ошибаемся — по каждой лиге, после каждого
              ретрейна — и выкладываем результат сюда. Включая матчи, где рынок точнее.
            </p>
          </div>

          <FadeIn delay={0.28} direction="up" mode="blur" className="flex flex-col sm:flex-row gap-4 w-full sm:w-auto items-center justify-center flex-wrap">
            <MagneticButton className="w-full sm:w-auto">
              <Link href="#demo" className="group w-full sm:w-auto relative flex items-center justify-center bg-blue-600 text-white font-black px-6 py-3.5 sm:px-8 md:px-11 md:py-5 rounded-2xl text-sm sm:text-base md:text-lg transition-all duration-300 premium-shadow hover-neon-blue">
                <ShimmerHighlight shimmerColor="rgba(255,255,255,0.25)" duration={4}>
                  <span className="relative z-10 flex items-center gap-2">
                    Смотреть демо-матч
                    <ArrowRight size={20} className="group-hover:translate-x-1.5 transition-transform duration-300 shrink-0" />
                  </span>
                </ShimmerHighlight>
              </Link>
            </MagneticButton>
            <Link href="/register" className="text-slate-300 hover:text-white font-bold text-sm border border-white/[0.08] rounded-2xl px-6 py-3.5 hover:bg-white/[0.04] transition-all">
              Регистрация за минуту →
            </Link>
          </FadeIn>

          <FadeIn delay={0.34} direction="up" mode="blur">
            <SocialLinks variant="inline" />
          </FadeIn>

          <FadeIn delay={0.4} direction="up" mode="blur" className="w-full max-w-4xl">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 md:gap-4">
              {[
                { icon: <BarChart2 size={14} />, label: 'Два независимых замера', text: `Прод-бленд на ${PROOF.prodNMatches} holdout-матчах и чистый ML на ${PROOF.nValidated}. Обе цифры ниже.` },
                { icon: <CheckCircle2 size={14} />, label: 'Погрешность по каждой лиге', text: `От ${PROOF.eceAvgPct >= 2 ? '1.9' : '1.9'}% до 7.1% ECE. Слабые лиги показываем наравне с сильными.` },
                { icon: <ShieldCheck size={14} />, label: 'Ни одного обещания', text: 'Не говорим «99% побед». Даём вероятность, её источник и размер ошибки.' },
              ].map(({ icon, label, text }) => (
                <div key={label} className="rounded-2xl border border-white/[0.06] bg-white/[0.03] px-4 py-3.5 text-left">
                  <div className="flex items-center gap-2 text-cyan-300 text-[11px] font-mono uppercase tracking-[0.14em] mb-2 flex-wrap">
                    {icon} {label}
                  </div>
                  <div className="text-sm text-slate-300 leading-relaxed">{text}</div>
                </div>
              ))}
            </div>
          </FadeIn>
        </FadeIn>
      </div>

      <HeroScrollMarquee />

      {/* ═══════════ ДЕМО-МАТЧ ═══════════ */}
      <section id="demo" className="relative z-40 py-16 md:py-24 px-4 w-full flex flex-col items-center bg-[#030712]">
        <FadeIn direction="up" mode="blur" className="w-full max-w-3xl text-center mb-8 md:mb-12">
          <div className="text-[10px] font-mono uppercase tracking-widest text-cyan-400 mb-3">Смотри сам · без регистрации</div>
          <h2 className="text-2xl sm:text-4xl font-black text-white tracking-tight mb-3">
            Реальный матч, реальная модель
          </h2>
          <p className="text-slate-400 text-sm sm:text-base font-light max-w-xl mx-auto">
            Живая карточка из базы прогнозов. Вероятности из модели,
            коэффициенты — Pinnacle. Расхождение видно сразу.
          </p>
        </FadeIn>
        <FadeIn direction="up" mode="blur" delay={0.1} className="w-full flex justify-center">
          <DemoMatchCard />
        </FadeIn>
      </section>

      {/* ═══════════ ДОКАЗАТЕЛЬСТВА ═══════════ */}
      <section id="proof" className="relative z-20 bg-[#030712] py-16 md:py-24 border-t border-white/[0.02] overflow-hidden px-4">
        <ScrollParallaxLayer speedY={-0.1} className="absolute inset-0 bg-radial-premium opacity-25 pointer-events-none transform-gpu" />

        <div className="max-w-6xl mx-auto relative z-10">
          <FadeIn direction="up" mode="blur" className="text-center mb-12 md:mb-16">
            <div className="text-[10px] font-mono uppercase tracking-widest text-blue-400 mb-3">Проверяемые метрики</div>
            <h2 className="text-2xl sm:text-4xl md:text-5xl font-black text-white tracking-tight mb-4">
              Два замера. Обе цифры на столе.
            </h2>
            <p className="text-slate-400 text-sm sm:text-base max-w-2xl mx-auto font-light">
              Считаются автоматически после каждого ретрейна.
              Последний прогон — {PROOF.gateRunAt}, {PROOF.retrainAt}.
            </p>
          </FadeIn>

          {/* Таблица двух контуров */}
          <FadeIn direction="up" mode="blur" className="mb-10 md:mb-14 overflow-x-auto mobile-scroll-x">
            <table className="w-full min-w-[560px] border-separate border-spacing-0">
              <thead>
                <tr>
                  <th className="text-left text-[10px] font-mono uppercase tracking-widest text-slate-600 pb-3 pr-4 font-normal">Контур</th>
                  <th className="text-right text-[10px] font-mono uppercase tracking-widest text-slate-600 pb-3 px-3 font-normal">Brier</th>
                  <th className="text-right text-[10px] font-mono uppercase tracking-widest text-slate-600 pb-3 px-3 font-normal">Рынок</th>
                  <th className="text-right text-[10px] font-mono uppercase tracking-widest text-slate-600 pb-3 px-3 font-normal">Разрыв</th>
                  <th className="text-right text-[10px] font-mono uppercase tracking-widest text-slate-600 pb-3 px-3 font-normal">ECE</th>
                  <th className="text-right text-[10px] font-mono uppercase tracking-widest text-slate-600 pb-3 pl-3 font-normal">Матчей</th>
                </tr>
              </thead>
              <tbody>
                {MEASUREMENTS.map((m) => (
                  <tr key={m.key} className={m.primary ? 'bg-cyan-500/[0.05]' : ''}>
                    <td className={`py-4 pr-4 border-t border-white/[0.06] ${m.primary ? 'border-l-2 border-l-cyan-500 pl-3 rounded-l-lg' : ''}`}>
                      <div className="text-sm font-bold text-white flex items-center gap-2 flex-wrap">
                        {m.label}
                        {m.primary && (
                          <span className="text-[9px] font-mono uppercase tracking-wider px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/25">
                            в проде
                          </span>
                        )}
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5">{m.sublabel}</div>
                    </td>
                    <td className={`py-4 px-3 text-right font-mono font-black text-lg border-t border-white/[0.06] ${m.primary ? 'text-cyan-300' : 'text-slate-300'}`}>
                      {m.brier.toFixed(4)}
                    </td>
                    <td className="py-4 px-3 text-right font-mono text-sm text-slate-500 border-t border-white/[0.06]">
                      {m.market.toFixed(4)}
                    </td>
                    <td className="py-4 px-3 text-right font-mono text-sm text-yellow-400/90 border-t border-white/[0.06]">
                      {m.gap.toFixed(4)}
                    </td>
                    <td className="py-4 px-3 text-right font-mono text-sm text-emerald-400 border-t border-white/[0.06]">
                      {m.ecePct}%
                    </td>
                    <td className={`py-4 pl-3 text-right font-mono text-sm text-slate-500 border-t border-white/[0.06] ${m.primary ? 'rounded-r-lg' : ''}`}>
                      {m.n}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </FadeIn>

          {/* Честное признание */}
          <FadeIn direction="up" mode="blur" className="mb-10 md:mb-14">
            <div className="rounded-2xl border border-yellow-500/20 bg-yellow-500/[0.04] p-5 md:p-6 flex items-start gap-4">
              <div className="w-10 h-10 rounded-xl bg-yellow-500/10 border border-yellow-500/20 flex items-center justify-center shrink-0">
                <AlertTriangle size={18} className="text-yellow-400" />
              </div>
              <div>
                <div className="text-sm font-bold text-white mb-1.5">Рынок пока точнее нас — и вот насколько</div>
                <p className="text-sm text-slate-400 leading-relaxed font-light">
                  Разрыв {PROOF.prodGap.toFixed(4)} по Brier ({PROOF.prodGapRelPct}% относительно рынка).
                  Pinnacle агрегирует деньги тысяч профессионалов — обойти его на дистанции
                  крайне трудно, и мы этого не заявляем. Наша ценность в другом: мы показываем,
                  откуда взялась каждая вероятность и где именно модель расходится с рынком.
                  Букмекер даёт цифру без объяснений.
                </p>
              </div>
            </div>
          </FadeIn>

          {/* ECE по лигам + два тезиса */}
          <div className="grid grid-cols-1 lg:grid-cols-[1.15fr_1fr] gap-6 items-start">
            <FadeIn direction="up" mode="blur" className="rounded-2xl border border-white/[0.06] bg-white/[0.02] p-5 md:p-7">
              <LeagueEceChart />
            </FadeIn>

            <FadeIn direction="up" mode="blur" delay={0.1} className="space-y-4">
              <GlowCard className="p-6 border-blue-500/10 bg-blue-950/10">
                <div className="flex items-start gap-4">
                  <div className="w-10 h-10 rounded-xl bg-blue-500/10 border border-blue-500/20 flex items-center justify-center shrink-0">
                    <BrainCircuit size={18} className="text-blue-400" />
                  </div>
                  <div>
                    <div className="text-sm font-bold text-white mb-1">Честный out-of-sample</div>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      {PROOF.nFolds}-fold TimeSeriesSplit: модель тестируется только
                      на матчах из будущего относительно обучения. Никаких утечек —
                      каждый признак считается строго по данным до даты матча.
                    </p>
                  </div>
                </div>
              </GlowCard>

              <GlowCard className="p-6 border-emerald-500/10 bg-emerald-950/10">
                <div className="flex items-start gap-4">
                  <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center shrink-0">
                    <TrendingUp size={18} className="text-emerald-400" />
                  </div>
                  <div>
                    <div className="text-sm font-bold text-white mb-1">Каждый признак проходит гейт</div>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      Новая фича принимается, только если Brier не ухудшился.
                      Иначе — откат. Топ по важности: Elo-разность {PROOF.eloImportancePct}%,
                      xG-разность {PROOF.xgImportancePct}%.
                    </p>
                  </div>
                </div>
              </GlowCard>
            </FadeIn>
          </div>
        </div>
      </section>

      {/* ═══════════ КАК ВЫГЛЯДИТ ВНУТРИ ═══════════ */}
      <section className="relative z-20 bg-[#030712] py-16 md:py-24 border-t border-white/[0.02] px-4 overflow-hidden">
        <div className="max-w-6xl mx-auto">
          <FadeIn direction="up" mode="blur" className="text-center mb-10 md:mb-14">
            <div className="text-[10px] font-mono uppercase tracking-widest text-cyan-400 mb-3">Реальный интерфейс</div>
            <h2 className="text-2xl sm:text-4xl md:text-5xl font-black text-white tracking-tight mb-4">
              Вот как это выглядит внутри
            </h2>
            <p className="text-slate-400 text-sm sm:text-base max-w-2xl mx-auto font-light">
              Кликайте по матчам — вероятности, расхождение с рынком, признаки модели.
              Данные настоящие, из базы прогнозов.
            </p>
          </FadeIn>

          <FadeIn direction="up" mode="blur" delay={0.1}>
            <TerminalPreview />
          </FadeIn>

          <FadeIn direction="up" mode="blur" delay={0.2} className="flex justify-center mt-8">
            <Link href="/register" className="group flex items-center gap-3 bg-blue-600 hover:bg-blue-500 text-white font-black px-8 py-4 rounded-2xl transition-all duration-300 hover-neon-blue">
              Открыть полный терминал
              <ArrowRight size={18} className="group-hover:translate-x-1 transition-transform shrink-0" />
            </Link>
          </FadeIn>
        </div>
      </section>

      {/* ═══════════ ЧТО ВНУТРИ ═══════════ */}
      <section className="py-16 md:py-20 px-4 md:px-6 max-w-7xl mx-auto w-full relative">
        <FadeIn direction="up" mode="blur" className="text-center mb-10 md:mb-14">
          <h2 className="text-2xl sm:text-4xl md:text-5xl font-black mb-4 tracking-tight text-white">
            Что внутри терминала
          </h2>
          <p className="text-base md:text-lg text-slate-400 max-w-2xl mx-auto font-light">
            Вероятности, происхождение цифры, расхождение с рынком и движение линии — в одном месте.
          </p>
        </FadeIn>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-4 md:gap-6">
          <SubtleParallax offset={10} className="md:col-span-7 h-full">
            <GlowCard className="p-6 sm:p-8 md:p-12 flex flex-col bg-[#0a0f1a] h-full">
              <div className="w-12 h-12 rounded-2xl bg-blue-500/10 border border-blue-500/20 flex items-center justify-center mb-6">
                <BrainCircuit className="text-blue-400" size={22} />
              </div>
              <h3 className="text-xl sm:text-2xl md:text-3xl font-black mb-3 text-white tracking-tight">
                Видно, откуда взялась вероятность
              </h3>
              <p className="text-slate-400 text-sm sm:text-base leading-relaxed font-light">
                По каждому матчу — вклад признаков, xG-прогноз Poisson, соотношение
                бленда ML и Poisson для конкретной лиги. Не «чёрный ящик выдал 43%»,
                а разложенная по составляющим оценка.
              </p>
              <div className="mt-6 grid grid-cols-2 gap-3">
                {[
                  `${PROOF.nFeatures} признаков`,
                  'CatBoost + Poisson',
                  `Elo ${PROOF.eloImportancePct}%`,
                  `xG ${PROOF.xgImportancePct}%`,
                ].map((f) => (
                  <div key={f} className="flex items-center gap-2 text-xs text-slate-400 font-mono">
                    <span className="w-1.5 h-1.5 rounded-full bg-blue-500/60 shrink-0" />
                    {f}
                  </div>
                ))}
              </div>
            </GlowCard>
          </SubtleParallax>

          <div className="md:col-span-5 grid grid-rows-2 gap-4 md:gap-6">
            <SubtleParallax offset={8} className="h-full">
              <GlowCard className="p-6 sm:p-8 flex flex-col bg-[#0a0f1a] h-full">
                <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center mb-4">
                  <TrendingUp className="text-emerald-400" size={18} />
                </div>
                <h3 className="text-lg sm:text-xl font-black mb-2 text-white tracking-tight">
                  Расхождение с рынком
                </h3>
                <p className="text-slate-400 text-sm leading-relaxed font-light">
                  По каждому исходу — наша вероятность против вероятности Pinnacle
                  после снятия маржи. Плюс CLV-трекинг движения линии.
                </p>
              </GlowCard>
            </SubtleParallax>

            <SubtleParallax offset={8} className="h-full">
              <GlowCard className="p-6 sm:p-8 flex flex-col bg-[#0a0f1a] h-full group">
                <div className="w-10 h-10 rounded-xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center mb-4 group-hover:rotate-12 transition-transform duration-500">
                  <Activity className="text-indigo-400" size={18} />
                </div>
                <h3 className="text-lg sm:text-xl font-black mb-2 text-white tracking-tight">
                  Ретрейн каждый день
                </h3>
                <p className="text-slate-400 text-sm leading-relaxed font-light">
                  Модель переобучается в {PROOF.retrainAt} на всех новых результатах.
                  Метрики пересчитываются автоматически.
                </p>
              </GlowCard>
            </SubtleParallax>
          </div>
        </div>
      </section>

      <TrackRecordBand />

      <div className="relative z-50 w-full bg-[#030712]">
        <LandingBridgeBand />
      </div>

      {/* ═══════════ FAQ ═══════════ */}
      <section className="relative z-20 bg-[#030712] py-16 md:py-24 border-t border-white/[0.02] px-4">
        <div className="max-w-4xl mx-auto">
          <FadeIn direction="up" mode="blur" className="text-center mb-10 md:mb-14">
            <div className="text-[10px] font-mono uppercase tracking-widest text-slate-500 mb-3">Частые вопросы</div>
            <h2 className="text-2xl sm:text-4xl font-black text-white tracking-tight mb-4">
              Честные ответы, включая неудобные
            </h2>
            <p className="text-slate-400 text-sm sm:text-base max-w-xl mx-auto font-light">
              Если вопроса нет в списке — напишите в{' '}
              <a href="https://t.me/DmitriyKh0" target="_blank" rel="noreferrer noopener" className="text-cyan-400 hover:underline">Telegram</a>.
            </p>
          </FadeIn>
          <FadeIn direction="up" mode="blur" delay={0.1}>
            <LandingFaq />
          </FadeIn>
        </div>
      </section>

      {/* ═══════════ ГАЙДЫ И ИНСТРУМЕНТЫ ═══════════ */}
      <section className="py-12 md:py-16 px-4 md:px-6 bg-[#030712] border-t border-white/[0.02]">
        <FadeIn direction="up" mode="blur" className="max-w-6xl mx-auto w-full">
          <div className="glass rounded-[2rem] border border-white/[0.05] p-6 md:p-10">
            <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-6 flex-wrap">
              <div className="max-w-3xl">
                <div className="text-[10px] md:text-xs font-mono text-cyan-400 uppercase tracking-[0.2em] mb-3">Гайды и инструменты</div>
                <h2 className="text-2xl sm:text-3xl md:text-4xl font-black tracking-tight text-white mb-4">
                  Хотите разобраться в методологии?
                </h2>
                <p className="text-slate-400 text-sm sm:text-base font-light leading-relaxed">
                  Объясняем, что такое Brier score, калибровка, implied probability
                  и closing line value. Плюс калькуляторы для собственных расчётов.
                </p>
              </div>
              <div className="flex flex-col sm:flex-row gap-3 flex-wrap">
                <Link href="/betting" className="inline-flex items-center justify-center rounded-full bg-blue-600 px-6 py-3 text-white font-bold hover:bg-blue-500 transition-colors">Открыть гайды</Link>
                <Link href="/tools" className="inline-flex items-center justify-center rounded-full border border-white/[0.08] bg-white/[0.02] px-6 py-3 text-slate-200 font-bold hover:bg-white/[0.04] transition-colors">Калькуляторы</Link>
              </div>
            </div>
            <div className="mt-6 flex flex-wrap gap-3">
              {[
                { href: '/betting/implied-probability-calculator', label: 'Implied Probability' },
                { href: '/betting/value-betting', label: 'Value Betting' },
                { href: '/betting/closing-line-value', label: 'Closing Line Value' },
                { href: '/tools/kelly-calculator', label: 'Kelly Calculator' },
                { href: '/analysis/football-matches', label: 'Анализ матчей' },
              ].map(({ href, label }) => (
                <Link key={href} href={href} className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm hover:bg-blue-500/20 transition-colors">
                  {label}
                </Link>
              ))}
            </div>
          </div>
        </FadeIn>
      </section>

      {/* ═══════════ ФИНАЛЬНЫЙ CTA ═══════════ */}
      <section className="py-16 sm:py-20 md:py-28 px-4 md:px-6 bg-[#030712] relative overflow-hidden mt-6 border-t border-white/[0.02]">
        <div className="absolute inset-0 bg-radial-premium opacity-50 pointer-events-none" />
        <FadeIn direction="up" mode="blur" className="max-w-6xl mx-auto w-full relative z-10">
          <div className="bg-[#050a15]/80 backdrop-blur-2xl border border-blue-500/20 rounded-[2rem] md:rounded-[3rem] p-6 sm:p-8 md:p-16 relative overflow-hidden premium-shadow scanline">
            <div className="absolute inset-0 bg-grid-pattern opacity-30" />
            <ScrollParallaxLayer speedY={0.05} className="absolute -right-20 -bottom-20 text-blue-500/[0.03] pointer-events-none mix-blend-screen scale-[2.5] transform-gpu">
              <QbMark className="w-[600px] h-[600px]" />
            </ScrollParallaxLayer>
            <div className="absolute top-0 left-1/4 w-1/2 h-px bg-gradient-to-r from-transparent via-cyan-400/50 to-transparent" />

            <div className="relative z-10 max-w-4xl">
              <div className="flex items-center gap-3 mb-6 flex-wrap">
                <span className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse" />
                <span className="text-[10px] md:text-xs font-mono text-cyan-400 uppercase tracking-[0.2em]">
                  Метрики обновляются ежедневно
                </span>
              </div>

              <h2 className="text-3xl sm:text-4xl md:text-5xl font-black mb-4 md:mb-6 tracking-tight text-white leading-[1.05]">
                Brier {PROOF.prodBrier}. Калибровка ±{PROOF.prodEcePct}%.
                <br />
                <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-cyan-300">
                  Разрыв с рынком {PROOF.prodGap.toFixed(4)}.
                </span>
              </h2>

              <p className="text-slate-400 text-sm sm:text-base md:text-lg mb-7 font-light leading-relaxed max-w-2xl">
                Три числа, которые большинство сервисов не публикует никогда.
                Мы показываем их первым экраном — включая то, где проигрываем.
              </p>

              <div className="flex flex-wrap gap-3 mb-8">
                <div className="flex items-center gap-2 px-4 py-2 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs font-bold">
                  <CheckCircle2 size={14} /> Регистрация бесплатна
                </div>
                <div className="flex items-center gap-2 px-4 py-2 rounded-full bg-white/[0.04] border border-white/[0.08] text-slate-300 text-xs font-bold">
                  Полный доступ — от {PROOF.priceFrom} ₽/мес
                </div>
                <Link href="/pricing" className="flex items-center gap-2 px-4 py-2 rounded-full bg-white/[0.04] border border-white/[0.08] text-slate-400 text-xs font-bold hover:text-white transition-colors">
                  Все тарифы →
                </Link>
              </div>

              <div className="flex flex-col sm:flex-row gap-5 items-stretch sm:items-center flex-wrap">
                <Link href="/register" className="group flex items-center justify-center bg-blue-600 text-white font-black px-8 py-4 sm:px-10 sm:py-5 rounded-2xl text-base md:text-lg hover-neon-blue transition-all duration-300">
                  <ShimmerHighlight shimmerColor="rgba(255,255,255,0.25)" duration={3}>
                    <span className="relative z-10 flex items-center gap-3">
                      Открыть терминал
                      <ArrowRight size={20} className="group-hover:translate-x-1.5 transition-transform duration-300 shrink-0" />
                    </span>
                  </ShimmerHighlight>
                </Link>
                <span className="flex items-center gap-2 text-[10px] md:text-xs font-mono text-slate-400 uppercase tracking-widest">
                  <ShieldCheck size={16} className="text-cyan-400 shrink-0" /> Без привязки карты
                </span>
              </div>
            </div>
          </div>
        </FadeIn>
      </section>

      {/* ═══════════ FOOTER ═══════════ */}
      <footer className="border-t border-white/[0.05] bg-[#030712] pt-14 md:pt-20 pb-8 md:pb-12 px-4 sm:px-6 mt-auto w-full relative">
        <div className="max-w-7xl mx-auto grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-8 sm:gap-10 md:gap-12 mb-10 md:mb-14 relative z-10">
          <div className="sm:col-span-2 lg:col-span-5">
            <Link href="/" className="flex items-center gap-3 mb-6 group w-max flex-wrap">
              <QbMark className="w-8 h-8 group-hover:scale-110 transition-transform duration-500 shrink-0" />
              <span className="text-xl sm:text-2xl font-black text-white tracking-tighter">
                Quant<span className="text-blue-500">Bet</span>
              </span>
            </Link>
            <p className="text-slate-400 text-sm sm:text-base mb-6 max-w-md leading-relaxed font-light">
              Вероятностная модель футбола с открытой погрешностью.
              Brier {PROOF.prodBrier}, калибровка ±{PROOF.prodEcePct}%,
              ретрейн ежедневно.
            </p>
            <a href="mailto:support@quantbet.ru" className="inline-flex items-center gap-3 px-4 py-3 md:px-6 md:py-3 rounded-xl glass text-slate-300 hover:text-white transition-all font-medium group hover-neon-cyan text-sm break-all flex-wrap">
              <Mail size={18} className="text-cyan-400 group-hover:scale-110 transition-transform shrink-0" /> support@quantbet.ru
            </a>

            <SocialLinks variant="block" className="mt-8" />
          </div>

          <div className="lg:col-span-2 lg:col-start-7">
            <h4 className="font-bold text-white mb-4 md:mb-6 uppercase tracking-widest text-xs md:text-sm">Продукт</h4>
            <ul className="space-y-3 md:space-y-4 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/pricing" className="hover:text-cyan-400 transition-colors">Тарифы</Link></li>
              <li><Link href="/predictions" className="hover:text-cyan-400 transition-colors">Прогнозы</Link></li>
              <li><Link href="/breakdowns" className="hover:text-cyan-400 transition-colors">Разборы</Link></li>
              <li><Link href="/register" className="hover:text-cyan-400 transition-colors">Регистрация</Link></li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h4 className="font-bold text-white mb-4 md:mb-6 uppercase tracking-widest text-xs md:text-sm">Поддержка</h4>
            <ul className="space-y-3 md:space-y-4 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/faq" className="hover:text-cyan-400 transition-colors">База знаний</Link></li>
              <li><Link href="/contact" className="hover:text-cyan-400 transition-colors">Связаться</Link></li>
              <li><a href="https://t.me/DmitriyKh0" target="_blank" rel="noreferrer noopener" className="hover:text-cyan-400 transition-colors">Telegram</a></li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h4 className="font-bold text-white mb-4 md:mb-6 uppercase tracking-widest text-xs md:text-sm">Legal</h4>
            <ul className="space-y-3 md:space-y-4 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/legal/terms" className="hover:text-cyan-400 transition-colors">Соглашение</Link></li>
              <li><Link href="/legal/privacy" className="hover:text-cyan-400 transition-colors">Конфиденциальность</Link></li>
              <li><Link href="/legal/responsible-gambling" className="text-orange-400 hover:text-orange-300 transition-colors flex items-center gap-2"><ShieldCheck size={14} />Ответственная игра</Link></li>
            </ul>
          </div>
        </div>

        <div className="max-w-7xl mx-auto pt-6 md:pt-8 border-t border-white/[0.05] flex flex-col md:flex-row items-center justify-between gap-4 text-xs md:text-sm text-slate-500 font-medium relative z-10 flex-wrap">
          <div>&copy; {new Date().getFullYear()} QuantBet. Все права защищены.</div>
          <div className="text-center md:text-right max-w-md font-light">
            QuantBet — программное обеспечение для статистического анализа.
            Не является советом по ставкам и не гарантирует результата.
          </div>
        </div>
      </footer>
    </div>
  );
}
