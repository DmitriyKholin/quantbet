import Link from 'next/link';
import { ArrowLeft } from 'lucide-react';
import { FadeIn } from '@/components/ui/fade-in';
import { QbMark } from '@/components/brand/qb-mark';

export default function PrivacyPage() {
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
              Политика конфиденциальности
            </h1>
            <p className="text-[10px] font-bold tracking-[0.2em] uppercase text-blue-400">
              Последнее обновление: {new Date().toLocaleDateString()}
            </p>
          </div>
          <div className="space-y-10 md:space-y-12 text-slate-300 leading-relaxed text-sm sm:text-base md:text-lg font-light">
            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">1. Сбор данных</h2>
              <p>Мы собираем только ту информацию, которая необходима для работы нашего сервиса: ваш email, надежно захешированные пароли, данные профиля, настройки терминала и параметры симуляций/аналитики, которые вы сохраняете или используете внутри интерфейса.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">2. Обработка платежей и подписок</h2>
              <p>Мы не храним данные ваших банковских карт. Все платежи обрабатываются сторонним платежным провайдером. Мы можем хранить технические данные биллинга: идентификаторы платежей, статусы транзакций, план подписки, даты активации, даты окончания доступа, информацию о продлении, отмене, возврате, ошибке списания и связанных ограничениях доступа.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">3. Использование данных</h2>
              <p>Ваши данные используются исключительно для: предоставления доступа к платформе, управления аккаунтом, обработки подписки, подтверждения статуса оплаты, активации или ограничения доступа к функциям, отправки системных уведомлений и улучшения наших моделей машинного обучения на основе агрегированных и обезличенных пользовательских паттернов.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">4. Auto-renew, refund, доступ и блокировки</h2>
              <p>Для управления подпиской мы можем обрабатывать сведения о рекуррентных продлениях, неуспешных списаниях, отменах, возвратах, окончании периода доступа и блокировках аккаунта, если такие события влияют на исполнение договора и доступ к цифровому продукту. Эти данные используются только для корректной работы биллинга, контроля доступа и предотвращения злоупотреблений.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">5. Веб-аналитика и Яндекс.Метрика</h2>
              <p>Мы можем использовать системы веб-аналитики, включая Яндекс.Метрику, для анализа посещаемости сайта, источников трафика, поведения пользователей, технических характеристик устройств, глубины просмотра страниц и взаимодействия с интерфейсом.</p>
              <p className="mt-4">Яндекс.Метрика может собирать обезличенные технические данные, включая IP-адрес, сведения о браузере, операционной системе, типе устройства, cookie, параметры сессии, посещенные страницы, клики, переходы по ссылкам и иные события взаимодействия с сайтом.</p>
              <p className="mt-4">Эти данные используются исключительно для улучшения качества сервиса, анализа пользовательского опыта, оптимизации интерфейсов, маркетинговой оценки эффективности каналов привлечения и диагностики технических проблем.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">6. Передача данных</h2>
              <p>Мы не продаем и не передаем персональные данные третьим лицам в маркетинговых целях. Передача возможна только ограниченному кругу технических подрядчиков, участвующих в хостинге, аутентификации, биллинге, аналитике и доставке системных уведомлений, строго в объеме, необходимом для работы сервиса.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">7. Хранение и защита</h2>
              <p>Мы принимаем разумные организационные и технические меры для защиты данных от несанкционированного доступа, утраты, изменения и уничтожения. Однако ни одна интернет-инфраструктура не может гарантировать абсолютную безопасность, поэтому использование сервиса всегда предполагает принятие технологических рисков.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">8. Cookie и аналогичные технологии</h2>
              <p>Сайт может использовать cookie и аналогичные технологии хранения данных для корректной работы сессий, аутентификации, запоминания пользовательских настроек, повышения безопасности, а также для аналитики и оценки эффективности интерфейсов и рекламных каналов.</p>
              <p className="mt-4">Пользователь может ограничить или отключить cookie в настройках своего браузера, однако это может повлиять на доступность отдельных функций сайта и корректность работы некоторых разделов сервиса.</p>
            </section>

            <section>
              <h2 className="text-xl md:text-2xl font-black text-white mb-4 md:mb-5 tracking-tight">9. Обращения пользователей</h2>
              <p>Если вы направляете сообщение через форму обратной связи или в поддержку, мы можем хранить имя, email, содержание обращения, дату отправки и служебный статус запроса для последующей коммуникации и разрешения спорных ситуаций по доступу, оплате или блокировкам.</p>
            </section>
          </div>
        </FadeIn>
      </main>
    </div>
  );
}