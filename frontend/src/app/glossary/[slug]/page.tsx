import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { BookOpen, Calculator } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { JsonLd } from '@/components/seo/json-ld';
import { GLOSSARY_ENTRIES, getGlossaryEntry } from '@/lib/programmatic-seo';

type PageProps = {
  params: Promise<{ slug: string }>;
};

export function generateStaticParams() {
  return GLOSSARY_ENTRIES.map((entry) => ({ slug: entry.slug }));
}

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { slug } = await params;
  const entry = getGlossaryEntry(slug);

  if (!entry) {
    return {
      title: 'Термин не найден',
    };
  }

  return {
    title: `${entry.title} | QuantBet Glossary`,
    description: entry.description,
    alternates: {
      canonical: `/glossary/${entry.slug}`,
    },
    openGraph: {
      title: `${entry.title}`,
      description: entry.description,
      url: `/glossary/${entry.slug}`,
    },
  };
}

export default async function GlossaryPage({ params }: PageProps) {
  const { slug } = await params;
  const entry = getGlossaryEntry(slug);

  if (!entry) {
    notFound();
  }

  return (
    <SeoPageLayout badge="GLOSSARY / FOOTBALL ANALYTICS" title={entry.title} description={entry.description}>
      <JsonLd
        data={{
          '@context': 'https://schema.org',
          '@type': 'DefinedTerm',
          name: entry.term,
          description: entry.shortDefinition,
          url: `https://quantbet.ru/glossary/${entry.slug}`,
        }}
      />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <div className="flex items-center gap-3 mb-4">
          <BookOpen className="text-blue-400" size={24} />
          <h2 className="text-2xl md:text-3xl font-black text-white">Короткое определение</h2>
        </div>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          {entry.shortDefinition}
        </p>

        {entry.formula && (
          <div className="mt-6 rounded-3xl border border-white/[0.05] bg-[#0a0f1a] p-5">
            <div className="flex items-center gap-2 text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-2">
              <Calculator size={14} className="text-emerald-400" />
              Формула
            </div>
            <div className="text-white text-xl md:text-2xl font-black">{entry.formula}</div>
          </div>
        )}
      </section>

      {entry.sections.map((section) => (
        <section key={section.heading} className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
          <h2 className="text-2xl md:text-3xl font-black text-white mb-4">{section.heading}</h2>
          <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
            {section.body}
          </p>
        </section>
      ))}

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Связанные материалы</h2>
        <div className="flex flex-wrap gap-3">
          {entry.related.map((item) => (
            <Link key={item.href} href={item.href} className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
              {item.label}
            </Link>
          ))}
        </div>
      </section>
    </SeoPageLayout>
  );
}
