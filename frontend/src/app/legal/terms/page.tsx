import Link from 'next/link';
import { ArrowLeft } from 'lucide-react';
import { FadeIn } from '@/components/ui/fade-in';
import { QbMark } from '@/components/brand/qb-mark';

export default function TermsPage() {
  return (
    <div className="min-h-screen bg-[#030712] text-slate-50 font-sans selection:bg-blue-500/30 relative overflow-x-hidden safe-container">
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[300px] md:w-[800px] h-[300px] md:h-[600px] bg-blue-600/5 blur-[80px] md:blur-[150px] rounded-full pointer-events-none mix-blend-screen z-0"></div>

      <nav className="border-b border-white/[0.05] glass sticky top-0 z-50">
        <div className="flex items-center px-4 py-4 md:p-6 max-w-4xl mx-auto w-full gap-3 md:gap-6 min-w-0">
          <Link href="/" className="text-slate-400 hover:text-white transition-colors p-2 -ml-2 rounded-full hover:bg-white/[0.05] shrink-0">
            <ArrowLeft size={20} />
          </Link>
          <div className="h-4 w-px bg-slate-800 shrink-0"></div>
          <Link href="/" className="flex items-center gap-2 md:gap-3 group min-w-0">
            <QbMark className="w-6 h-6 md:w-8 md:h-8 group-hover:scale-110 transition-transform duration-500 shrink-0" />
            <span className="text-base sm:text-lg md:text-xl font-black text-white tracking-tighter truncate">
              Quant<span className="text-blue-500">Bet</span>
            </span>
          </Link>
        </div>
      </nav>

      <main className="max-w-3xl mx-auto px-4 md:px-6 py-10 md:py-20 relative z-10">
        <FadeIn direction="up">
          <div className="mb-10 md:mb-14 border-b border-white/[0.05] pb-8 md:pb-10">
            <h1 className="text-[2rem] sm:text-3xl md:text-5xl font-black tracking-tighter text-white mb-4 md:mb-6 leading-[1.05] break-words">
              Пользовательское соглашение, публичная оферта и условия подписки
            </h1>
            <p className="text-[10px] font-bold tracking-[0.2em] uppercase text-blue-400">
              Последнее обновление: {new Date().toLocaleDateString()}
            </p>
          </div>

          <div className="space-y-10 md:space-y-12 text-slate-300 leading-relaxed text-sm sm:text-base md:text-lg font-light">
            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">1. Принятие условий</h2>
              <p>Регистрируясь, оплачивая подписку и используя QuantBet («Сервис»), вы подтверждаете, что ознакомились и согласны с настоящими условиями использования, условиями подписки и положениями настоящей оферты. Если вы не согласны с условиями, использование Сервиса должно быть немедленно прекращено.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">2. Предмет оферты</h2>
              <p>QuantBet предоставляет пользователю ограниченный, неисключительный, отзывной доступ к цифровому программному продукту: интерфейсу аналитики, ML-прогнозам, AI-контексту, CLV-метрикам, историческим симуляциям и связанным функциям в пределах выбранного тарифа. Оплата подписки означает акцепт данной оферты.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">3. Не является финансовой рекомендацией / Отказ от ответственности</h2>
              <div className="bg-red-500/10 border border-red-500/30 rounded-2xl md:rounded-3xl p-5 md:p-8 text-slate-300 shadow-inner">
                <strong className="text-red-400 block mb-3 font-black tracking-widest uppercase text-xs">Важное предупреждение</strong>
                QuantBet предоставляет статистические данные, AI-анализ контекста и математические вероятности. Мы <strong className="text-white">НЕ</strong> даем финансовых рекомендаций и не гарантируем прибыль. Ставки на спорт сопряжены со значительным риском потери средств. Прошлые результаты, включая исторические бэктесты, не являются гарантией будущих доходов.
              </div>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">4. Тарифы и доступ</h2>
              <p>В Сервисе могут существовать бесплатный и платные тарифы. Состав функций, лимиты, глубина аналитики, доступ к AI-сводкам, CLV и бэктестам определяются текущим тарифным планом пользователя. Доступ к платным функциям предоставляется на срок оплаченной подписки либо на срок, выданный вручную администрацией.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">5. Auto-renew / автоматическое продление</h2>
              <p>Платная подписка оформляется как рекуррентный периодический доступ, если иное явно не указано в платежной форме. Это означает, что по окончании оплаченного периода подписка может быть автоматически продлена, а оплата — списана повторно способом, поддерживаемым платежным провайдером. Оформляя подписку, пользователь соглашается с таким механизмом auto-renew.</p>
              <p className="mt-4">Если автоматическое продление отключено со стороны платежного провайдера или не поддерживается конкретным методом оплаты, доступ прекращается по окончании оплаченного периода без дальнейшего продления.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">6. Стоимость и порядок списаний</h2>
              <p>Стоимость подписки указывается в интерфейсе Сервиса и/или в платежной форме до момента оплаты. Списание считается совершенным после подтверждения платежным провайдером. Доступ к PRO-функциям может активироваться не мгновенно, а после успешной обработки платежного статуса на стороне биллинга.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">7. Возвраты / refund policy</h2>
              <p>В связи с тем, что QuantBet предоставляет цифровой доступ к аналитике, моделям, сигналам и другому нематериальному контенту сразу после оплаты, <strong className="text-white">возврат средств по общему правилу не производится</strong>. Частично использованные периоды, неполные месяцы, а также случаи, когда пользователь не воспользовался доступом после оплаты, не являются основанием для возврата.</p>
              <p className="mt-4">Исключения возможны только в случаях явного двойного списания, подтвержденной технической ошибки биллинга или иных ситуаций, когда возврат обязателен по применимому законодательству либо отдельно одобрен службой поддержки.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">8. Прекращение доступа</h2>
              <p>После завершения оплаченного периода, неуспешного продления, отмены платежа, чарджбэка, возврата либо нарушения условий использования доступ к PRO-возможностям может быть ограничен или полностью прекращен. Базовые функции могут остаться доступны только в пределах бесплатного тарифа, если это предусмотрено архитектурой Сервиса.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">9. Блокировки аккаунта</h2>
              <p>Мы вправе ограничить или полностью заблокировать доступ к аккаунту без возврата средств при наличии оснований полагать, что пользователь нарушает правила использования Сервиса. К таким нарушениям относятся, включая, но не ограничиваясь: передача аккаунта третьим лицам, перепродажа сигналов, массовый парсинг данных, автоматизированный сбор контента, попытки обхода paywall, злоупотребление триальными/льготными механизмами, мошенническая платежная активность, чарджбэки без обращения в поддержку, а также использование Сервиса в незаконных целях.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">10. Использование сервиса</h2>
              <p>Пользователь обязуется использовать Сервис добросовестно и только в законных целях. Запрещается вмешательство в работу платформы, декомпиляция, копирование интерфейсов и контента, а также любые действия, способные повредить инфраструктуре, моделям, биллингу или репутации продукта.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">11. Ограничение ответственности</h2>
              <p>Сервис предоставляется по модели «as is». Мы не гарантируем непрерывную доступность, безошибочность работы, абсолютную точность источников, бесперебойную синхронизацию линий букмекеров или постоянную доступность отдельных функций. Мы не несем ответственности за прямые или косвенные убытки, связанные с интерпретацией аналитики, ставками, ошибками третьих лиц, действиями букмекеров или платежных провайдеров.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">12. Изменение условий</h2>
              <p>Мы вправе вносить изменения в настоящие условия, оферту, политику подписки и доступные тарифы. Актуальная редакция публикуется на сайте. Продолжение использования Сервиса после обновления условий считается согласием пользователя с новой редакцией.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">13. Поддержка</h2>
              <p>По вопросам подписки, доступа, блокировок и технических проблем пользователь может обратиться в службу поддержки через контактную форму на сайте или по адресу support@quantbet.ru.</p>
            </section>
          </div>
        </FadeIn>
      </main>
    </div>
  );
}