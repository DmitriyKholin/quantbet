import type { Metadata } from 'next';
import Link from 'next/link';
import { HelpCircle, Mail, ShieldCheck } from 'lucide-react';

import { FadeIn } from '@/components/ui/fade-in';
import { StaggerList, StaggerItem } from '@/components/ui/stagger-list';
import { MagneticButton } from '@/components/ui/magnetic-button';
import { QbMark } from '@/components/brand/qb-mark';

export const metadata: Metadata = {
  title: 'FAQ | Анализ матчей, value betting, коэффициенты и CLV',
  description:
    'Ответы на вопросы о value betting, анализе матчей, коэффициентах, implied probability, CLV, AI-анализе и управлении риском.',
  keywords: [
    'QuantBet',
    'анализ футбольных матчей',
    'AI анализ матчей',
    'value betting',
    'коэффициенты букмекеров',
    'CLV',
    'implied probability',
    'спортивная аналитика',
    'вероятностные модели',
    'football analytics',
    'sports analytics',
  ],
  robots: {
    index: true,
    follow: true,
  },
  alternates: {
    canonical: 'https://quantbet.ru/faq',
  },
  openGraph: {
    title: 'FAQ | Анализ матчей, value betting, коэффициенты и CLV',
    description:
      'FAQ по value betting, анализу матчей, коэффициентам, CLV, AI-контексту и риск-менеджменту.',
    url: 'https://quantbet.ru/faq',
    siteName: 'QuantBet',
    locale: 'ru_RU',
    type: 'website',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'QuantBet | Анализ матчей, коэффициентов и AI-контекста',
    description:
      'Платформа для анализа матчей, вероятностных моделей, коэффициентов и риск-менеджмента.',
  },
};

const faqs = [
  {
    q: 'Что такое Value Betting?',
    a: 'Value betting — это подход к анализу коэффициентов, при котором внимание уделяется ситуациям, где модельная оценка вероятности исхода выше, чем вероятность, подразумеваемая рыночной ценой. Такой подход помогает находить потенциальные ценовые расхождения, однако не гарантирует положительный результат и требует осторожного управления риском.',
  },
  {
    q: 'Как считается edge?',
    a: 'Edge — это разница между финальной вероятностью модели и вероятностью, заложенной в доступном коэффициенте. Сначала коэффициент переводится в implied probability по формуле 1 / odds, затем сравнивается с модельной оценкой. Упрощенно: edge = final_prob - (1 / available_odd). На интерфейсе показатель отображается в процентах и помогает оценить, насколько цена отличается от модели.',
  },
  {
    q: 'Что такое shrinkage?',
    a: 'Shrinkage — это механизм корректировки модельной оценки в сторону рыночной линии, чтобы уменьшить риск переоценки на шумных или нестабильных матчах. Система не всегда полностью опирается только на ML-вероятность, а частично смешивает её с рыночной вероятностью. Параметр shrinkage_weight показывает, какой вес получила модель в итоговой оценке.',
  },
  {
    q: 'Что такое CLV (Closing Line Value)?',
    a: 'CLV — это разница между коэффициентом в момент анализа и коэффициентом закрытия линии перед началом матча. Обычно CLV рассматривается как один из индикаторов качества найденной цены, однако сам по себе он не является гарантией какого-либо финансового результата.',
  },
  {
    q: 'Почему это не гарантия результата?',
    a: 'Спортивные события обладают высокой вариативностью. На итог матча могут влиять удаления, травмы, случайные игровые эпизоды, изменения состава и другие трудно прогнозируемые факторы. Поэтому даже при наличии статистического преимущества отдельные решения могут не сработать. Именно поэтому важны дисциплина, риск-менеджмент и ответственное отношение.',
  },
  {
    q: 'Как работает AI-Risk (оценка контекста)?',
    a: 'Система анализирует свежий контекст матча: новости по командам, возможные травмы, кадровую ситуацию, мотивацию и другие нестандартные факторы. Если уровень неопределенности высокий, система может понизить итоговую оценку, пометить ситуацию как менее надежную или исключить её из числа приоритетных.',
  },
  {
    q: 'Почему сигнал может быть заблокирован?',
    a: 'Блокировка означает, что risk-manager не рекомендует действие даже при наличии формального edge. Это может происходить при высокой неопределенности: неподтвержденных составах, резких новостях перед матчем, низком confidence, повышенном injuries_risk или слабой надежности контекста. В таких случаях система может присвоить вердикт BLOCK или SKIP.',
  },
  {
    q: 'Как читать uncertainty и confidence?',
    a: 'Uncertainty — это индекс неопределенности матча. Чем он выше, тем ниже предсказуемость контекста. Confidence — это оценка уверенности системы в корректности своей аналитической сводки. Высокий uncertainty в сочетании с низким confidence — сигнал повышенного риска. Более умеренный uncertainty при высоком confidence обычно говорит о более стабильном аналитическом профиле.',
  },
  {
    q: 'Что значит lineup_confirmed?',
    a: 'lineup_confirmed показывает, подтверждены ли стартовые составы или достаточно надежно известна кадровая информация перед матчем. Значение Yes означает меньшую неопределенность по составам. Значение No означает, что часть контекста еще может измениться.',
  },
  {
    q: 'Как работает backtest?',
    a: 'Backtest — это историческая симуляция работы стратегии на уже завершившихся матчах. Система применяет заданные параметры модели и управления риском к архивным данным и рассчитывает метрики, такие как ROI, drawdown, win rate, average stake и equity curve. Backtest не является прогнозом будущих результатов и служит только инструментом аналитической оценки подхода.',
  },
  {
    q: 'Подходит ли QuantBet тем, кто ищет прогнозы на футбол?',
    a: 'Да, если под этим понимается аналитический подход. QuantBet — это не развлекательный сайт с субъективными советами, а платформа для анализа матчей, вероятностей, коэффициентов и контекста спортивных событий.',
  },
  {
    q: 'Можно ли использовать QuantBet ежедневно?',
    a: 'Да, платформу можно использовать для регулярного анализа матчей, коэффициентов и качества рыночной цены. При этом сервис ориентирован на аналитическую поддержку принятия решений, а не на обещание результата.',
  },
];

const faqJsonLd = {
  '@context': 'https://schema.org',
  '@type': 'FAQPage',
  mainEntity: faqs.map((item) => ({
    '@type': 'Question',
    name: item.q,
    acceptedAnswer: {
      '@type': 'Answer',
      text: item.a,
    },
  })),
};

export default function FAQPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[#030712] text-slate-50 font-sans selection:bg-blue-500/30 overflow-x-hidden safe-container">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(faqJsonLd) }}
      />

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
            <Link href="/pricing" className="text-sm font-medium text-slate-400 hover:text-white transition-colors hidden lg:block">
              Тарифы
            </Link>
            <Link href="/faq" className="text-sm font-medium text-white transition-colors hidden lg:block">
              База знаний
            </Link>
            <div className="h-4 w-px bg-slate-800 hidden lg:block"></div>
            <Link href="/login" className="text-slate-300 hover:text-white font-medium text-xs sm:text-sm transition-colors whitespace-nowrap">
              Войти
            </Link>
            <Link
              href="/register"
              className="bg-white text-slate-950 hover:bg-slate-200 font-bold px-3 py-1.5 sm:px-4 sm:py-2 md:px-5 md:py-2.5 rounded-full transition-all text-[11px] sm:text-xs md:text-sm shadow-[0_0_20px_rgba(255,255,255,0.15)] hover:shadow-[0_0_30px_rgba(255,255,255,0.3)] hover:-translate-y-0.5 duration-300 whitespace-nowrap"
            >
              Регистрация
            </Link>
          </div>
        </div>
      </nav>

      <main className="flex-1 max-w-4xl mx-auto w-full px-4 sm:px-5 md:px-6 pt-28 sm:pt-32 md:pt-40 pb-16 md:pb-20 relative">
        <div className="absolute top-[10%] md:top-[20%] left-1/2 -translate-x-1/2 w-[280px] sm:w-[420px] md:w-[600px] h-[280px] sm:h-[420px] md:h-[600px] bg-blue-600/5 blur-[80px] md:blur-[150px] rounded-full pointer-events-none mix-blend-screen"></div>

        <FadeIn direction="up" className="text-center mb-12 md:mb-20 relative z-10">
          <div className="inline-flex justify-center items-center w-12 h-12 md:w-16 md:h-16 rounded-2xl glass border border-blue-500/20 mb-6 md:mb-8 shadow-[0_0_30px_rgba(59,130,246,0.2)]">
            <HelpCircle size={24} className="md:w-[32px] md:h-[32px] text-blue-400" />
          </div>
          <h1 className="text-[2rem] sm:text-4xl md:text-[5rem] font-black mb-4 md:mb-6 tracking-tighter leading-[1.05] md:leading-tight text-white break-words text-balance">
            FAQ: анализ матчей, коэффициентов и value betting
          </h1>
          <p className="text-slate-400 text-sm sm:text-base md:text-xl max-w-3xl mx-auto font-light leading-relaxed">
            Ответы на вопросы о вероятностном анализе матчей, value betting, CLV, implied probability, AI-контексте и управлении риском.
          </p>
        </FadeIn>

        <StaggerList className="space-y-4 md:space-y-6 relative z-10">
          {faqs.map((faq, index) => (
            <StaggerItem
              key={index}
              className="glass border-white/[0.05] rounded-[1.5rem] sm:rounded-[2rem] md:rounded-[2.5rem] p-5 sm:p-6 md:p-12 hover:bg-[#0a0f1a]/80 hover:border-blue-500/30 transition-all duration-500 group cursor-default"
            >
              <h2 className="text-lg sm:text-xl md:text-3xl font-black mb-4 md:mb-6 text-white tracking-tight group-hover:text-blue-400 transition-colors break-words">
                {faq.q}
              </h2>
              <p className="text-slate-400 leading-relaxed text-sm sm:text-base md:text-lg font-light">
                {faq.a}
              </p>
            </StaggerItem>
          ))}
        </StaggerList>

        <section className="mt-16 md:mt-20 relative z-10">
          <div className="glass rounded-[2rem] md:rounded-[3rem] p-6 md:p-10 border border-white/[0.05]">
            <h2 className="text-2xl sm:text-3xl md:text-3xl font-black text-white tracking-tight mb-4 break-words">
              Дополнительно: аналитика матчей и работа с коэффициентами
            </h2>
            <div className="space-y-4 text-slate-300 font-light text-sm sm:text-base md:text-lg leading-relaxed">
              <p>
                Многие пользователи ищут прогнозы на футбол, анализ матчей, коэффициенты букмекеров и способы лучше понимать рыночную цену.
              </p>
              <p>
                QuantBet помогает решать эту задачу за счет аналитического подхода: сервис позволяет оценивать вероятность исхода, контекст матча, качество коэффициента и уровень неопределенности.
              </p>
              <p>
                Платформа полезна как новичкам, которым нужен структурированный анализ, так и более опытным пользователям, которые следят за метриками вроде edge и CLV.
              </p>
            </div>
          </div>
        </section>

        <FadeIn
          direction="up"
          delay={0.4}
          className="mt-16 md:mt-24 text-center glass border-blue-500/20 rounded-[2rem] md:rounded-[3rem] p-6 sm:p-8 md:p-16 relative overflow-hidden"
        >
          <div className="absolute inset-0 bg-blue-600/10 blur-2xl md:blur-3xl pointer-events-none mix-blend-screen"></div>
          <div className="relative z-10">
            <h3 className="text-2xl sm:text-3xl md:text-4xl font-black text-white mb-4 md:mb-6 tracking-tight break-words">
              Остались вопросы?
            </h3>
            <p className="text-slate-300 text-sm sm:text-base md:text-xl mb-8 md:mb-10 max-w-md mx-auto font-light leading-relaxed">
              Наша служба поддержки поможет разобраться в моделях, показателях и аналитических инструментах платформы.
            </p>
            <div className="flex flex-col sm:flex-row items-center justify-center gap-4 md:gap-5 w-full">
              <MagneticButton className="w-full sm:w-auto">
                <Link
                  href="/contact"
                  className="bg-blue-600 hover:bg-blue-500 text-white font-black px-8 py-4 md:px-10 md:py-5 rounded-2xl transition-all shadow-[0_0_30px_rgba(37,99,235,0.4)] w-full sm:w-auto flex justify-center items-center text-base md:text-lg"
                >
                  Служба поддержки
                </Link>
              </MagneticButton>
            </div>
          </div>
        </FadeIn>
      </main>

      <footer className="border-t border-white/[0.05] bg-[#030712] pt-14 md:pt-24 pb-8 md:pb-12 px-4 sm:px-6 mt-auto w-full relative">
        <div className="max-w-7xl mx-auto grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-8 sm:gap-10 md:gap-12 mb-10 md:mb-16 relative z-10">
          <div className="sm:col-span-2 lg:col-span-5">
            <Link href="/" className="flex items-center gap-3 mb-6 md:mb-8 group w-max max-w-full">
              <QbMark className="w-8 h-8 group-hover:scale-110 transition-transform duration-500 shrink-0" />
              <span className="text-xl sm:text-2xl font-black text-white tracking-tighter">
                Quant<span className="text-blue-500">Bet</span>
              </span>
            </Link>
            <p className="text-slate-400 text-sm sm:text-base md:text-lg mb-6 md:mb-10 max-w-sm leading-relaxed font-light">
              Платформа для вероятностного анализа матчей, оценки коэффициентов и ИИ-поддержки принятия решений с учетом риска и контекста.
            </p>
            <a
              href="mailto:support@quantbet.ru"
              className="inline-flex max-w-full items-center gap-3 px-4 py-3 md:px-6 md:py-3 rounded-xl glass text-slate-300 hover:text-white hover:border-white/[0.1] transition-all font-medium group text-sm md:text-base break-all"
            >
              <Mail size={18} className="text-blue-400 group-hover:scale-110 transition-transform shrink-0" />
              support@quantbet.ru
            </a>
          </div>

          <div className="lg:col-span-2 lg:col-start-7">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Продукт</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li>
                <Link href="/pricing" className="hover:text-blue-400 transition-colors">
                  Тарифы
                </Link>
              </li>
              <li>
                <Link href="/faq" className="hover:text-blue-400 transition-colors">
                  База знаний
                </Link>
              </li>
              <li>
                <Link href="/login" className="hover:text-blue-400 transition-colors">
                  Вход
                </Link>
              </li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Поддержка</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li>
                <Link href="/contact" className="hover:text-blue-400 transition-colors">
                  Служба поддержки
                </Link>
              </li>
              <li>
                <a href="https://t.me/DmitriyKh0" target="_blank" rel="noreferrer" className="hover:text-blue-400 transition-colors">
                  Telegram Чат
                </a>
              </li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Legal</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li>
                <Link href="/legal/terms" className="hover:text-blue-400 transition-colors">
                  Соглашение
                </Link>
              </li>
              <li>
                <Link href="/legal/privacy" className="hover:text-blue-400 transition-colors">
                  Конфиденциальность
                </Link>
              </li>
              <li>
                <Link
                  href="/legal/responsible-gambling"
                  className="text-orange-400 hover:text-orange-300 transition-colors flex items-center gap-2"
                >
                  <ShieldCheck size={14} />
                  Ответственная игра
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="max-w-7xl mx-auto pt-6 md:pt-8 border-t border-white/[0.05] flex flex-col md:flex-row items-center justify-between gap-4 text-xs md:text-sm text-slate-500 font-medium relative z-10">
          <div className="text-center md:text-left">© 2026 QuantBet. Все права защищены.</div>
          <div className="text-center md:text-right max-w-md font-light">
            QuantBet — аналитическая платформа и ПО для статистического анализа спортивных событий. Информация на сайте не является гарантией результата и не должна рассматриваться как обещание доходности.
          </div>
        </div>
      </footer>
    </div>
  );
}
