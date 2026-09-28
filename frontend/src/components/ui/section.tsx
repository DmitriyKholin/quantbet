import React from 'react';

interface SectionProps {
  title?: string;
  children: React.ReactNode;
  className?: string;
}

export function Section({ title, children, className = '' }: SectionProps) {
  return (
    <section className={`flex flex-col ${className}`}>
      {title && <h2 className="text-2xl font-black mb-6 text-white tracking-tight">{title}</h2>}
      {children}
    </section>
  );
}