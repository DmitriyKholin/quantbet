'use client';
import React from 'react';

interface EmptyStateProps {
  icon: React.ReactElement<{ className?: string }>;
  title: string;
  description: string;
}

export function EmptyState({ icon, title, description }: EmptyStateProps) {
  return (
    <div className="glass rounded-[1.5rem] md:rounded-[2.5rem] p-8 sm:p-12 md:p-24 text-center flex flex-col items-center justify-center">
      <div className="bg-white/[0.02] w-16 h-16 md:w-24 md:h-24 rounded-full flex items-center justify-center mb-6 md:mb-8">
        {React.cloneElement(icon, {
          className: 'w-[24px] h-[24px] md:w-[40px] md:h-[40px] text-white/80',
        })}
      </div>

      <h3 className="text-2xl md:text-3xl font-black text-white mb-3 md:mb-4 tracking-tighter">
        {title}
      </h3>

      <p className="max-w-lg mx-auto text-sm sm:text-base md:text-xl text-slate-400 font-light leading-relaxed">
        {description}
      </p>
    </div>
  );
}