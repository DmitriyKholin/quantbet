import type { Metadata } from 'next';
import type { ReactNode } from 'react';

export const metadata: Metadata = {
  title: 'Implied Probability Calculator — рассчитать вероятность по коэффициенту',
  description:
    'Рассчитайте implied probability по букмекерскому коэффициенту. Простой калькулятор вероятности, формула, примеры и объяснение.',
  alternates: {
    canonical: '/tools/implied-probability-calculator',
  },
  openGraph: {
    title: 'Implied Probability Calculator — рассчитать вероятность по коэффициенту',
    description:
      'Калькулятор implied probability: перевод коэффициента букмекера в вероятность, формулы и примеры.',
    url: '/tools/implied-probability-calculator',
  },
};

export default function ImpliedProbabilityCalculatorLayout({
  children,
}: {
  children: ReactNode;
}) {
  return children;
}
