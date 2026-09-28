'use client';

import { useEffect } from 'react';

declare global {
  interface Window {
    ym?: (...args: any[]) => void;
    _tmr?: Array<Record<string, unknown>>;
  }
}

const YM_ID = process.env.NEXT_PUBLIC_YANDEX_METRIKA_ID;
const MAIL_RU_COUNTER_ID = '3758764';

export function YandexMetrikaPageView() {
  useEffect(() => {
    if (typeof window === 'undefined') {
      return;
    }

    const counterId = YM_ID ? Number(YM_ID) : null;

    const trackPageView = () => {
      const url = `${window.location.pathname}${window.location.search}${window.location.hash}`;

      if (counterId && typeof window.ym === 'function') {
        window.ym(counterId, 'hit', url);
      }

      if (Array.isArray(window._tmr)) {
        window._tmr.push({
          id: MAIL_RU_COUNTER_ID,
          type: 'pageView',
          url,
          start: Date.now(),
        });
      }
    };

    const originalPushState = window.history.pushState;
    const originalReplaceState = window.history.replaceState;

    window.history.pushState = function (...args) {
      const result = originalPushState.apply(this, args);
      setTimeout(trackPageView, 0);
      return result;
    };

    window.history.replaceState = function (...args) {
      const result = originalReplaceState.apply(this, args);
      setTimeout(trackPageView, 0);
      return result;
    };

    window.addEventListener('popstate', trackPageView);

    trackPageView();

    return () => {
      window.history.pushState = originalPushState;
      window.history.replaceState = originalReplaceState;
      window.removeEventListener('popstate', trackPageView);
    };
  }, []);

  return null;
}
