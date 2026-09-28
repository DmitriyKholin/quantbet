import type { Metadata } from 'next';
import type { ReactNode } from 'react';

export const metadata: Metadata = {
  title: 'Value Bet Calculator — рассчитать expected value ставки',
  description:
    'Проверьте, есть ли value в ставке. Введите коэффициент и свою оценку вероятности, чтобы рассчитать expected value.',
  alternates: {
    canonical: '/tools/value-bet-calculator',
  },
  openGraph: {
    title: 'Value Bet Calculator — рассчитать expected value ставки',
    description:
      'Калькулятор value bet: расчет expected value, оценка перевеса и понимание, есть ли value в ставке.',
    url: '/tools/value-bet-calculator',
  },
};

export default function ValueBetCalculatorLayout({
  children,
}: {
  children: ReactNode;
}) {
  return children;
}
