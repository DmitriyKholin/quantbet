import React from 'react';

interface PageHeaderProps {
  title: React.ReactNode;
  description?: string;
  children?: React.ReactNode;
}

export function PageHeader({ title, description, children }: PageHeaderProps) {
  return (
    <div className="flex flex-col xl:flex-row justify-between items-start xl:items-center gap-5 md:gap-6 mb-8 md:mb-10">
      <div className="min-w-0 w-full">
        <h1 className="text-3xl sm:text-4xl md:text-5xl font-black tracking-tighter text-white flex items-center gap-3 md:gap-4 flex-wrap break-words">
          {title}
        </h1>
        {description && (
          <p className="text-slate-400 mt-2 text-sm sm:text-base md:text-lg font-light leading-relaxed max-w-3xl">
            {description}
          </p>
        )}
      </div>
      {children && <div className="flex flex-wrap items-center gap-3 w-full xl:w-auto">{children}</div>}
    </div>
  );
}