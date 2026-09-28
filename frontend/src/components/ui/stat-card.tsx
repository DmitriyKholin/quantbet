import React from 'react';

interface IconProps {
  size?: number;
  className?: string;
}

interface StatCardProps {
  title: string;
  value: React.ReactNode;
  icon?: React.ReactElement<IconProps>;
  description?: string;
  trend?: 'up' | 'down' | 'neutral';
}

export function StatCard({
  title,
  value,
  icon,
  description,
  trend = 'neutral',
}: StatCardProps) {
  const trendColors = {
    up: 'text-emerald-400 drop-shadow-[0_0_10px_rgba(52,211,153,0.3)]',
    down: 'text-red-400',
    neutral: 'text-white',
  };

  return (
    <div className="glass p-5 sm:p-6 md:p-8 rounded-[1.5rem] md:rounded-[2rem] relative overflow-hidden group hover:bg-white/[0.04] transition-colors min-w-0">
      {icon && (
        <div className="absolute -right-4 -bottom-4 text-white/[0.02] transition-transform duration-700 group-hover:scale-110 pointer-events-none">
          {React.cloneElement(icon, { size: 120 })}
        </div>
      )}

      <div className="text-[10px] sm:text-xs text-slate-500 font-bold uppercase tracking-widest flex items-center gap-2 mb-4 relative z-10 min-w-0">
        {icon && React.cloneElement(icon, { size: 16 })}
        <span className="truncate">{title}</span>
      </div>

      <div
        className={`text-3xl sm:text-4xl md:text-5xl font-black tracking-tighter relative z-10 break-words ${trendColors[trend]}`}
      >
        {value}
      </div>

      {description && (
        <div className="text-xs sm:text-sm text-slate-400 mt-4 font-light relative z-10 border-t border-white/[0.05] pt-3 leading-relaxed break-words">
          {description}
        </div>
      )}
    </div>
  );
}