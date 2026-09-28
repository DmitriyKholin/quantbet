import React from 'react';

interface LoadingSkeletonProps {
  variant?: 'dashboard' | 'card' | 'table';
  count?: number;
}

export function LoadingSkeleton({ variant = 'card', count = 1 }: LoadingSkeletonProps) {
  // UX PASS: Унифицирован цвет скелетонов (bg-white/[0.03]) для более мягкого визуального восприятия загрузки

  if (variant === 'dashboard') {
    return (
      <div className="space-y-8 md:space-y-10 w-full animate-in fade-in duration-300">
        <div className="h-10 md:h-12 w-full sm:w-72 bg-white/[0.03] rounded-xl border border-white/[0.05] animate-pulse"></div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 md:gap-6">
          {[1, 2, 3, 4].map(i => <div key={i} className="h-32 md:h-40 bg-white/[0.03] rounded-[1.5rem] md:rounded-[2rem] border border-white/[0.05] animate-pulse" style={{ animationDelay: `${i * 100}ms` }}></div>)}
        </div>
        <div className="h-64 md:h-96 bg-white/[0.03] rounded-[1.5rem] md:rounded-[2.5rem] border border-white/[0.05] animate-pulse delay-300"></div>
      </div>
    );
  }

  if (variant === 'table') {
    return (
      <div className="glass rounded-[1.5rem] md:rounded-[2rem] overflow-hidden border border-white/[0.05] shadow-2xl w-full animate-in fade-in duration-300">
        <div className="h-14 md:h-16 bg-white/[0.03] border-b border-white/[0.05] animate-pulse"></div>
        {[1, 2, 3, 4, 5].map(i => (
          <div key={i} className="h-16 md:h-20 border-b border-white/[0.02] bg-white/[0.01] animate-pulse" style={{ animationDelay: `${i * 100}ms` }}></div>
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-4 md:space-y-6 w-full animate-in fade-in duration-300">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="h-48 md:h-56 glass bg-white/[0.03] rounded-[1.5rem] md:rounded-[2.5rem] animate-pulse" style={{ animationDelay: `${i * 150}ms` }}></div>
      ))}
    </div>
  );
}