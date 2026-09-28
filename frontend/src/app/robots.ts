import type { MetadataRoute } from 'next';

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: '*',
        allow: '/',
        disallow: [
          '/api/',
          '/dashboard/',
          '/admin/',
          '/account/',
          '/billing/',
        ],
      },
    ],
    sitemap: 'https://quantbet.ru/sitemap.xml',
    host: 'https://quantbet.ru',
  };
}
