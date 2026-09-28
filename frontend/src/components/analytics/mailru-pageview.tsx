'use client';

import { useEffect } from 'react';
import { usePathname } from 'next/navigation';

declare global {
  interface Window {
    _tmr?: Array<Record<string, unknown>>;
  }
}

const MAILRU_COUNTER_ID = '3758764';

export function MailRuPageView() {
  const pathname = usePathname();

  useEffect(() => {
    if (typeof window === 'undefined') return;

    window._tmr = window._tmr || [];
    window._tmr.push({
      id: MAILRU_COUNTER_ID,
      type: 'pageView',
      url: window.location.href,
      title: document.title,
    });
  }, [pathname]);

  return null;
}
