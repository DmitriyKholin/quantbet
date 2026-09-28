import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import Script from 'next/script';
import { Inter } from 'next/font/google';
import './globals.css';
import { AuthProvider } from '@/contexts/AuthContext';
import { GlobalLoader } from '@/components/ui/global-loader';
import { YandexMetrika } from '@/components/analytics/yandex-metrika';
import { YandexMetrikaPageView } from '@/components/analytics/yandex-metrika-pageview';
import { MailRuPageView } from '@/components/analytics/mailru-pageview';


const inter = Inter({ subsets: ['latin'] });
const siteUrl = 'https://quantbet.ru';

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: {
    default: 'QuantBet | AI-анализ футбола и аналитический терминал',
    template: '%s | QuantBet',
  },
  description:
    'QuantBet — аналитическая платформа для футбольных данных, AI-анализа матчей, модельных сигналов, мониторинга динамики и вероятностных сценариев в едином интерфейсе.',
  keywords: [
    'QuantBet',
    'футбольная аналитика',
    'анализ футбольных матчей',
    'AI анализ матчей',
    'AI-анализ футбола',
    'аналитика футбольных данных',
    'спортивная аналитика',
    'аналитическая платформа',
    'вероятностные модели',
    'модельные сигналы',
    'контекст матча',
    'оценка риска матча',
    'аналитический терминал',
    'футбольные данные',
    'match analysis',
    'football analytics',
    'sports analytics',
    'AI match analysis',
    'football data platform',
    'predictive analytics football',
  ],
  applicationName: 'QuantBet',
  category: 'sports analytics',
  alternates: {
    canonical: '/',
  },
  openGraph: {
    type: 'website',
    url: siteUrl,
    siteName: 'QuantBet',
    title: 'QuantBet | AI-анализ футбола и аналитический терминал',
    description:
      'AI-анализ матчей, модельные сигналы, вероятностные сценарии и мониторинг футбольных данных в одном аналитическом интерфейсе.',
    locale: 'ru_RU',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'QuantBet | AI-анализ футбола и аналитический терминал',
    description:
      'Платформа для AI-анализа матчей, модельных сигналов, вероятностных сценариев и мониторинга футбольных данных.',
  },
  robots: {
    index: true,
    follow: true,
  },
};

export default function RootLayout({
  children,
}: {
  children: ReactNode;
}) {
  return (
    <html lang="ru" className="dark overflow-x-hidden">
      <body className={`${inter.className} bg-[#030712] text-slate-50 min-h-screen selection:bg-blue-500/40 overflow-x-hidden safe-container`}>
        <YandexMetrika />
        <YandexMetrikaPageView />
        <MailRuPageView />
        <Script id="tmr-counter" strategy="afterInteractive">
          {`
            window._tmr = window._tmr || [];
            (function (d, w, id) {
              if (d.getElementById(id)) return;
              var ts = d.createElement("script"); ts.type = "text/javascript"; ts.async = true; ts.id = id;
              ts.src = "https://top-fwz1.mail.ru/js/code.js";
              var f = function () {var s = d.getElementsByTagName("script")[0]; s.parentNode.insertBefore(ts, s);};
              if (w.opera == "[object Opera]") { d.addEventListener("DOMContentLoaded", f, false); } else { f(); }
            })(document, window, "tmr-code");
          `}
        </Script>
        <noscript>
          <div>
            <img
              src="https://top-fwz1.mail.ru/counter?id=3758764;js=na"
              style={{ position: 'absolute', left: '-9999px' }}
              alt="Top.Mail.Ru"
            />
          </div>
        </noscript>
        <GlobalLoader />
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
