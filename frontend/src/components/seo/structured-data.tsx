import { JsonLd } from './json-ld';

type BreadcrumbItem = {
  name: string;
  url: string;
};

interface BreadcrumbsJsonLdProps {
  items: BreadcrumbItem[];
}

interface ArticleJsonLdProps {
  title: string;
  description: string;
  url: string;
  datePublished?: string;
  dateModified?: string;
}

interface FAQJsonLdProps {
  items: Array<{
    question: string;
    answer: string;
  }>;
}

export function BreadcrumbsJsonLd({ items }: BreadcrumbsJsonLdProps) {
  const data = {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: items.map((item, index) => ({
      '@type': 'ListItem',
      position: index + 1,
      name: item.name,
      item: item.url,
    })),
  };

  return <JsonLd data={data} />;
}

export function ArticleJsonLd({
  title,
  description,
  url,
  datePublished,
  dateModified,
}: ArticleJsonLdProps) {
  const now = new Date().toISOString();

  const data = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: title,
    description,
    url,
    author: {
      '@type': 'Organization',
      name: 'QuantBet',
    },
    publisher: {
      '@type': 'Organization',
      name: 'QuantBet',
      url: 'https://quantbet.ru',
    },
    datePublished: datePublished || now,
    dateModified: dateModified || now,
    mainEntityOfPage: url,
  };

  return <JsonLd data={data} />;
}

export function FAQJsonLd({ items }: FAQJsonLdProps) {
  const data = {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: items.map((item) => ({
      '@type': 'Question',
      name: item.question,
      acceptedAnswer: {
        '@type': 'Answer',
        text: item.answer,
      },
    })),
  };

  return <JsonLd data={data} />;
}