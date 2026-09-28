export const SITE_URL = 'https://quantbet.ru';

export type GlossaryEntry = {
  slug: string;
  term: string;
  title: string;
  description: string;
  shortDefinition: string;
  formula?: string;
  sections: {
    heading: string;
    body: string;
  }[];
  related: {
    label: string;
    href: string;
  }[];
};

export const GLOSSARY_ENTRIES: GlossaryEntry[] = [
  {
    slug: 'implied-probability',
    term: 'Implied Probability',
    title: 'Implied Probability — что это и как считать',
    description:
      'Implied probability показывает, какую вероятность исхода рынок заложил в коэффициент. Это базовая метрика для поиска value.',
    shortDefinition:
      'Implied probability — это вероятность, скрытая внутри букмекерского коэффициента.',
    formula: 'Implied Probability = 1 / Odds × 100%',
    sections: [
      {
        heading: 'Что означает implied probability',
        body:
          'Если коэффициент на исход равен 2.00, рынок в грубом виде оценивает вероятность около 50%. Если коэффициент 1.50 — около 66.7%. Эта оценка еще не учитывает маржу, но помогает быстро понять ожидания рынка.',
      },
      {
        heading: 'Как QuantBet использует эту метрику',
        body:
          'Мы сравниваем implied probability рынка с вероятностью нашей модели. Если модельная вероятность выше рыночной, появляется потенциальный математический перевес.',
      },
      {
        heading: 'Почему это важно',
        body:
          'Без перевода коэффициента в вероятность невозможно корректно сравнить модель и рынок. Коэффициент сам по себе не говорит, выгодна цена или нет.',
      },
    ],
    related: [
      { label: 'Implied Probability Calculator', href: '/tools/implied-probability-calculator' },
      { label: 'Value Bet Calculator', href: '/tools/value-bet-calculator' },
      { label: 'Fair Odds', href: '/betting/fair-odds' },
    ],
  },
  {
    slug: 'bookmaker-margin',
    term: 'Bookmaker Margin',
    title: 'Bookmaker Margin — маржа букмекера простыми словами',
    description:
      'Bookmaker margin — встроенная комиссия рынка, из-за которой сумма вероятностей исходов обычно выше 100%.',
    shortDefinition:
      'Bookmaker margin — это преимущество букмекера, заложенное в линию коэффициентов.',
    formula: 'Margin = Sum(1 / Odds_i) - 1',
    sections: [
      {
        heading: 'Как появляется маржа',
        body:
          'В честном рынке сумма вероятностей всех исходов равна 100%. На практике сумма implied probability часто выше 100%, потому что в коэффициенты встроена комиссия.',
      },
      {
        heading: 'Почему маржа мешает поиску value',
        body:
          'Чем выше маржа, тем сложнее найти положительное expected value. Поэтому важно смотреть не только на коэффициент, но и на качество цены относительно fair odds.',
      },
      {
        heading: 'Что делает модель',
        body:
          'Модель QuantBet оценивает исход независимо от рыночной маржи, а затем сравнивает свою вероятность с текущими odds.',
      },
    ],
    related: [
      { label: 'Odds Analysis', href: '/betting/odds-analysis' },
      { label: 'Fair Odds Calculator', href: '/betting/fair-odds-calculator' },
      { label: 'Value Betting Guide', href: '/guides/what-is-value-betting' },
    ],
  },
  {
    slug: 'closing-line-value',
    term: 'Closing Line Value',
    title: 'Closing Line Value — что показывает CLV',
    description:
      'Closing Line Value показывает, была ли взята цена лучше финального рыночного коэффициента перед матчем.',
    shortDefinition:
      'CLV — это сравнение вашего коэффициента с closing odds.',
    formula: 'CLV% = Taken Odds / Closing Odds - 1',
    sections: [
      {
        heading: 'Почему CLV важен',
        body:
          'Если вы регулярно берете коэффициенты лучше закрытия линии, это косвенный признак качественной модели и хорошего тайминга.',
      },
      {
        heading: 'CLV и результат матча',
        body:
          'CLV не гарантирует выигрыш конкретного исхода. Это метрика процесса, а не единичного результата.',
      },
      {
        heading: 'Как читать CLV',
        body:
          'Положительный CLV означает, что рынок к старту матча сдвинулся в вашу сторону. Отрицательный — что итоговая цена стала лучше вашей.',
      },
    ],
    related: [
      { label: 'CLV Dashboard', href: '/features/clv-tracking' },
      { label: 'Stats: Closing Line Value', href: '/stats/closing-line-value' },
      { label: 'Guide по CLV', href: '/guides/closing-line-value' },
    ],
  },
];

export function getGlossaryEntry(slug: string) {
  return GLOSSARY_ENTRIES.find((entry) => entry.slug === slug);
}

export const STATIC_PROGRAMMATIC_ROUTES = [
  '/tools/kelly-calculator',
  '/stats/closing-line-value',
  ...GLOSSARY_ENTRIES.map((entry) => `/glossary/${entry.slug}`),
];
