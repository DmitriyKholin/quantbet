import Link from 'next/link';
import { getSeoPageByUrl, type CachedSeoPage, type SeoFaqItem, type SeoLinkItem } from '@/lib/seoPage';
import { getPublicPreviewMatches, type PublicPreviewMatch } from '@/lib/publicPreview';
import WorldCup2026Groups from '@/components/WorldCup2026Groups';
import ChampionsLeagueTable from '@/components/ChampionsLeagueTable';

type Props = {
  url: string;
  fallbackTitle: string;
  fallbackDescription: string;
};

function asFaqList(value: CachedSeoPage['faq_json']): SeoFaqItem[] {
  return Array.isArray(value) ? value : [];
}

function asLinkList(value: CachedSeoPage['links_json']): SeoLinkItem[] {
  return Array.isArray(value) ? value : [];
}

function formatDate(value?: string | null): string | null {
  if (!value) return null;

  try {
    return new Intl.DateTimeFormat('ru-RU', {
      day: '2-digit',
      month: 'long',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(value));
  } catch {
    return null;
  }
}

function MatchPreviewGrid({
  title,
  description,
  matches,
  emptyTitle,
  emptyDescription,
}: {
  title: string;
  description: string;
  matches: PublicPreviewMatch[];
  emptyTitle: string;
  emptyDescription: string;
}) {
  return (
    <section className="rounded-3xl border border-white/10 bg-white/[0.035] p-6 sm:p-8">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-2xl font-black tracking-tight text-white sm:text-3xl">
            {title}
          </h2>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-slate-400">
            {description}
          </p>
        </div>

        <Link
          href="/register"
          className="inline-flex w-fit items-center justify-center rounded-2xl bg-emerald-400 px-5 py-3 text-sm font-black text-slate-950 transition hover:bg-emerald-300"
        >
          Попробовать терминал
        </Link>
      </div>

      {matches.length > 0 ? (
        <div className="mt-7 grid gap-4 lg:grid-cols-2">
          {matches.map((match) => (
            <article key={match.key} className="rounded-2xl border border-white/10 bg-black/25 p-5">
              <div className="mb-2 flex flex-wrap items-center gap-1.5">
                <span className="rounded-full border border-emerald-400/25 bg-emerald-400/10 px-2 py-0.5 text-[10px] font-bold text-emerald-300">
                  {match.source === 'value' ? 'Value preview' : 'Model preview'}
                </span>
                {match.league ? (
                  <span className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-slate-400">
                    {match.league}
                  </span>
                ) : null}
              </div>

              <h3 className="text-lg font-black leading-snug text-white">
                {match.title}
              </h3>

              {match.kickoff ? (
                <p className="mt-2 text-xs text-slate-500">
                  {match.kickoff}
                </p>
              ) : null}

              <p className="mt-4 text-sm font-bold text-emerald-200">
                {match.signal}
              </p>

              <p className="mt-3 text-sm leading-6 text-slate-400">
                {match.analysis}
              </p>

                {(match.probabilityPreview || match.confidenceLabel || match.riskLabel) ? (
                  <div className="mt-4 rounded-2xl border border-emerald-400/15 bg-emerald-400/[0.06] p-4">
                    {match.probabilityPreview ? (
                      <p className="text-sm font-bold leading-6 text-emerald-100">
                        {match.probabilityPreview}
                      </p>
                    ) : null}

                    <div className="mt-3 flex flex-wrap gap-2">
                      {match.confidenceLabel ? (
                        <span className="rounded-full border border-white/10 bg-black/20 px-3 py-1 text-xs font-bold text-slate-200">
                          {match.confidenceLabel}
                        </span>
                      ) : null}
                      {match.riskLabel ? (
                        <span className="rounded-full border border-amber-300/20 bg-amber-300/10 px-3 py-1 text-xs font-bold text-amber-100">
                          {match.riskLabel}
                        </span>
                      ) : null}
                    </div>
                  </div>
                ) : null}

                {match.marketContext ? (
                  <p className="mt-3 text-xs leading-5 text-slate-500">
                    {match.marketContext}
                  </p>
                ) : null}

                {match.modelFactors && match.modelFactors.length > 0 ? (
                  <div className="mt-4">
                    <div className="text-xs font-black uppercase tracking-[0.18em] text-slate-500">
                      Ключевые факторы модели
                    </div>
                    <div className="mt-2 flex flex-wrap gap-2">
                      {match.modelFactors.map((factor) => (
                        <span
                          key={factor}
                          className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-xs text-slate-300"
                        >
                          {factor}
                        </span>
                      ))}
                    </div>
                  </div>
                ) : null}

                {match.terminalUnlock ? (
                  <p className="mt-3 rounded-2xl border border-white/10 bg-white/[0.035] p-3 text-xs leading-5 text-slate-400">
                    {match.terminalUnlock}
                  </p>
                ) : null}

              <div className="mt-3 flex flex-wrap gap-2">
                {match.href ? (
                  <Link
                    href={match.href}
                    className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm font-bold text-white transition hover:border-emerald-400/40 hover:bg-emerald-400/10"
                  >
                    Открыть разбор
                  </Link>
                ) : null}

                <Link
                  href="/pricing"
                  className="rounded-xl border border-emerald-400/25 bg-emerald-400/10 px-4 py-2 text-sm font-bold text-emerald-200 transition hover:bg-emerald-400/15"
                >
                  Полная аналитика
                </Link>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="mt-7 rounded-2xl border border-dashed border-white/15 bg-black/20 p-6">
          <h3 className="text-lg font-black text-white">
            {emptyTitle}
          </h3>
          <p className="mt-3 text-sm leading-6 text-slate-400">
            {emptyDescription}
          </p>
          <Link
            href="/login?next=/dashboard"
            className="mt-5 inline-flex rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm font-bold text-white transition hover:border-emerald-400/40 hover:bg-emerald-400/10"
          >
            Войти в терминал
          </Link>
        </div>
      )}
    </section>
  );
}

function WorldCupTeamsBlock() {
  const hosts = [
    {
      name: 'США',
      note: 'один из хозяев турнира, сильная атлетичная команда с растущей глубиной состава',
    },
    {
      name: 'Канада',
      note: 'хозяин турнира с быстрыми флангами и высоким интересом рынка к домашнему фактору',
    },
    {
      name: 'Мексика',
      note: 'хозяин турнира с большим международным опытом и традиционно сильной поддержкой',
    },
  ];

  const contenders = [
    'Аргентина',
    'Франция',
    'Англия',
    'Испания',
    'Бразилия',
    'Португалия',
    'Германия',
    'Нидерланды',
  ];

  return (
    <section className="rounded-3xl border border-white/10 bg-white/[0.035] p-6 sm:p-8">
      <h2 className="text-2xl font-black tracking-tight text-white sm:text-3xl">
        Участники и ранний контекст ЧМ-2026
      </h2>

      <p className="mt-4 max-w-4xl text-sm leading-7 text-slate-400">
        Чемпионат мира 2026 на QuantBet: группы, календарь, участники, ранний турнирный контекст и будущая модельная аналитика матчей. Сейчас таблицы показывают стартовое состояние группового этапа, а прогнозы и value-сценарии будут добавляться по мере появления расчётов и линии.
      </p>

      <div className="mt-7">
        <WorldCup2026Groups />
      </div>

      <div className="mt-7 grid gap-4 md:grid-cols-3">
        {hosts.map((team) => (
          <article key={team.name} className="rounded-2xl border border-emerald-400/20 bg-emerald-400/[0.06] p-5">
            <div className="text-xs font-bold uppercase tracking-[0.2em] text-emerald-300">
              Хозяин турнира
            </div>
            <h3 className="mt-3 text-xl font-black text-white">
              {team.name}
            </h3>
            <p className="mt-3 text-sm leading-6 text-slate-300">
              {team.note}.
            </p>
          </article>
        ))}
      </div>

      

      

      <div className="mt-8 grid gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-white/10 bg-black/20 p-5">
          <h3 className="font-black text-white">Что появится после жеребьёвки</h3>
          <p className="mt-3 text-sm leading-6 text-slate-400">
            Группы, календарь, турнирные расклады, модельные вероятности выхода из группы и сценарии плей-офф.
          </p>
        </div>

        <div className="rounded-2xl border border-white/10 bg-black/20 p-5">
          <h3 className="font-black text-white">Что появится перед матчами</h3>
          <p className="mt-3 text-sm leading-6 text-slate-400">
            Прогнозы 1X2, fair odds, движение линии, публичные preview-сигналы и расширенный разбор в терминале.
          </p>
        </div>

        <div className="rounded-2xl border border-white/10 bg-black/20 p-5">
          <h3 className="font-black text-white">Что останется платным</h3>
          <p className="mt-3 text-sm leading-6 text-slate-400">
            Детальные value-метрики, расширенный AI-контекст, фильтры риска, история линии и профессиональные сигналы.
          </p>
        </div>
      </div>
    </section>
  );
}

function ChampionsLeagueFallbackBlock() {
  return (
    <section className="rounded-3xl border border-white/10 bg-white/[0.035] p-6 sm:p-8">
      <h2 className="text-2xl font-black tracking-tight text-white sm:text-3xl">
        Турнирный контекст Лиги чемпионов
      </h2>

      <div className="mt-5 grid gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-white/10 bg-black/20 p-5">
          <h3 className="font-black text-white">Матчи</h3>
          <p className="mt-3 text-sm leading-6 text-slate-400">
            После загрузки ближайшего календаря здесь появятся preview-карточки матчей Лиги чемпионов.
          </p>
        </div>

        <div className="rounded-2xl border border-white/10 bg-black/20 p-5">
          <h3 className="font-black text-white">Коэффициенты</h3>
          <p className="mt-3 text-sm leading-6 text-slate-400">
            QuantBet сравнивает рыночные коэффициенты с модельными fair odds и показывает публичный контекст без раскрытия всех платных сигналов.
          </p>
        </div>

        <div className="rounded-2xl border border-white/10 bg-black/20 p-5">
          <h3 className="font-black text-white">Value-подход</h3>
          <p className="mt-3 text-sm leading-6 text-slate-400">
            Потенциальный value возникает, когда оценка модели заметно расходится с implied probability рынка.
          </p>
        </div>
      </div>
    </section>
  );
}

export default async function SeoContentPage({ url, fallbackTitle, fallbackDescription }: Props) {
  const page = await getSeoPageByUrl(url);

  const isWorldCup = url.startsWith('/world-cup-2026');
  const isChampionsLeague = url.startsWith('/champions-league');
  const isPredictions = url.startsWith('/predictions');

  const isChampionsLeaguePage = isChampionsLeague;
  const isCompactSeoLanding =
    url === '/predictions' ||
    url === '/world-cup-2026' ||
    url === '/champions-league/predictions';

  const previewMatches = isChampionsLeaguePage
    ? await getPublicPreviewMatches({ limit: 6, league: 'champions-league' })
    : isPredictions
      ? await getPublicPreviewMatches({ limit: 6 })
      : [];

const h1 = page?.h1 || page?.title || fallbackTitle;
  const intro = page?.intro || fallbackDescription;
  const explanation =
    page?.plain_explanation ||
    'QuantBet использует модельные вероятности, рыночные коэффициенты, fair odds и value-подход для аналитического разбора футбольных матчей. Публичные страницы показывают preview-уровень аналитики, а полный набор метрик доступен в терминале.';

  const faq = asFaqList(page?.faq_json);
  const links = asLinkList(page?.links_json);

  const heroInnerClassName = isCompactSeoLanding
    ? 'relative mx-auto max-w-7xl px-4 py-3 sm:px-6 lg:px-8 lg:py-4'
    : 'relative mx-auto max-w-7xl px-4 py-5 sm:px-6 lg:px-8 lg:py-6';

  const heroBadgesClassName = isCompactSeoLanding
    ? 'mb-2 flex flex-wrap items-center gap-2'
    : 'mb-4 flex flex-wrap items-center gap-2';

  const heroTitleClassName = isCompactSeoLanding
    ? 'max-w-3xl text-xl font-black leading-tight tracking-tight text-white sm:text-2xl lg:text-[1.65rem]'
    : 'max-w-3xl text-2xl font-black leading-tight tracking-tight text-white sm:text-3xl lg:text-[2rem]';

  const heroIntroClassName = isCompactSeoLanding
    ? 'mt-1 max-w-3xl text-xs leading-5 text-slate-300 sm:text-sm sm:leading-6'
    : 'mt-2 max-w-3xl text-sm leading-6 text-slate-300';

  const heroActionsClassName = isCompactSeoLanding
    ? 'mt-4 flex flex-wrap gap-3'
    : 'mt-6 flex flex-wrap gap-3';

  const contentSectionClassName = isCompactSeoLanding
    ? 'mx-auto max-w-7xl space-y-6 px-4 pt-4 pb-10 sm:px-6 lg:px-8 lg:pt-5 lg:pb-12'
    : 'mx-auto max-w-7xl space-y-8 px-4 py-12 sm:px-6 lg:px-8 lg:py-16';

  return (
    <main className="min-h-screen bg-[#05070d] text-white">
      <section className="relative overflow-hidden border-b border-white/10">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_left,rgba(34,197,94,0.18),transparent_35%),radial-gradient(circle_at_top_right,rgba(59,130,246,0.16),transparent_35%)]" />

        <div className={heroInnerClassName}>
          <div className={heroBadgesClassName}>
            <span className="rounded-full border border-emerald-400/30 bg-emerald-400/10 px-2 py-0.5 text-[10px] font-bold uppercase tracking-[0.22em] text-emerald-300">
              QuantBet Analytics
            </span>
            <span className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-slate-300">
              Fair odds
            </span>
            <span className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-slate-300">
              Value preview
            </span>
            <span className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-slate-300">
              Платный терминал
            </span>
          </div>

          <h1 className={heroTitleClassName}>
            {h1}
          </h1>

          <p className={heroIntroClassName}>
            {intro}
          </p>

          <div className={heroActionsClassName}>
            <Link
              href="/register"
              className="rounded-xl bg-emerald-400 px-3.5 py-2 text-sm font-black text-slate-950 transition hover:bg-emerald-300"
            >
              Попробовать терминал
            </Link>
            <Link
              href="/login?next=/dashboard"
              className="rounded-xl border border-white/10 bg-white/5 px-3.5 py-2 text-sm font-bold text-white transition hover:border-emerald-400/40 hover:bg-emerald-400/10"
            >
              Уже есть аккаунт? Войти
            </Link>
          </div>
        </div>
      </section>

      <section className={contentSectionClassName}>
        {isPredictions ? (
          <MatchPreviewGrid
            title="Публичные preview-прогнозы"
            description="Несколько матчей из текущей аналитической выборки QuantBet. На странице показан только верхний слой: направление модели и контекст. Детальные вероятности, fair odds, value-метрики и расширенный AI-разбор остаются внутри терминала."
            matches={previewMatches}
            emptyTitle="Матчи для публичного preview пока не найдены"
            emptyDescription="Это не ошибка: возможно, календарь или коэффициенты ещё обновляются. Терминал и модели продолжают работать, а публичная витрина обновится после появления подходящих матчей."
          />
        ) : null}

        {isChampionsLeague ? (
          <>
            
              <ChampionsLeagueTable />
<MatchPreviewGrid
              title="Ближайшие матчи и аналитика Лиги чемпионов"
              description="Если в базе есть предстоящие матчи Лиги чемпионов, QuantBet показывает публичный preview: модельный сценарий, рыночный контекст и направление анализа без раскрытия всех платных метрик."
              matches={previewMatches}
              emptyTitle="Ближайшие матчи Лиги чемпионов пока не загружены"
              emptyDescription="После обновления календаря и коэффициентов здесь появятся карточки матчей, публичные прогнозы, контекст линии и ссылки на полный разбор."
            />
            <ChampionsLeagueFallbackBlock />
          </>
        ) : null}

        {isWorldCup ? (
          <WorldCupTeamsBlock />
        ) : null}

        <div className="grid gap-8 lg:grid-cols-[1.7fr_1fr]">
          <article className="rounded-3xl border border-white/10 bg-white/[0.035] p-6 shadow-2xl shadow-black/20 sm:p-8">
            <h2 className="text-2xl font-black tracking-tight text-white sm:text-3xl">
              Как читать эту аналитику
            </h2>

            <div className="mt-5 space-y-4 text-base leading-8 text-slate-300">
              <p>{explanation}</p>
              <p>
                Публичные страницы QuantBet предназначены для знакомства с подходом: модель сравнивает вероятности исходов с implied probability рынка, оценивает fair odds и выделяет матчи, которые заслуживают дополнительного анализа.
              </p>
              <p>
                Чтобы не раскрывать платную часть продукта, на SEO-страницах показывается только preview: общий сигнал, контекст турнира и направление разбора. Полные value-таблицы, расширенные фильтры и AI-объяснения доступны в терминале.
              </p>
            </div>

            {faq.length > 0 ? (
              <div className="mt-10">
                <h2 className="text-2xl font-black tracking-tight text-white">
                  FAQ
                </h2>

                <div className="mt-5 space-y-4">
                  {faq.map((item, index) => (
                    <div key={`${item.question || 'faq'}-${index}`} className="rounded-2xl border border-white/10 bg-black/20 p-5">
                      <h3 className="font-bold text-white">
                        {item.question || 'Вопрос'}
                      </h3>
                      <p className="mt-2 leading-7 text-slate-400">
                        {item.answer || 'Ответ обновляется автоматически.'}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
          </article>

          <aside className="space-y-6">
            <div className="rounded-3xl border border-emerald-400/20 bg-emerald-400/[0.06] p-6">
              <h2 className="text-xl font-black text-white">
                Что доступно в терминале
              </h2>
              <ul className="mt-4 space-y-3 text-sm leading-6 text-slate-300">
                <li>• расширенные value-сигналы;</li>
                <li>• fair odds и implied probability;</li>
                <li>• история движения линии;</li>
                <li>• CLV tracking;</li>
                <li>• AI-контекст матча.</li>
              </ul>
            </div>

            <div className="rounded-3xl border border-white/10 bg-white/[0.035] p-6">
              <h2 className="text-xl font-black text-white">
                Дисклеймер
              </h2>
              <p className="mt-3 text-sm leading-6 text-slate-300">
                QuantBet предоставляет аналитические данные, вероятности и рыночные сравнения. Это не финансовая рекомендация и не гарантия результата. Ставки на спорт связаны с риском.
              </p>
            </div>

            {links.length > 0 ? (
              <div className="rounded-3xl border border-white/10 bg-white/[0.035] p-6">
                <h2 className="text-xl font-black text-white">
                  Связанные разделы
                </h2>

                <div className="mt-4 space-y-3">
                  {links.map((item, index) => {
                    if (!item.url) return null;

                    return (
                      <Link
                        key={`${item.url}-${index}`}
                        href={item.url}
                        className="block rounded-2xl border border-white/10 bg-black/20 px-4 py-3 text-sm font-semibold text-slate-200 transition hover:border-emerald-400/40 hover:bg-emerald-400/10 hover:text-white"
                      >
                        {item.title || item.url}
                      </Link>
                    );
                  })}
                </div>
              </div>
            ) : null}
          </aside>
        </div>
      </section>
    </main>
  );
}
