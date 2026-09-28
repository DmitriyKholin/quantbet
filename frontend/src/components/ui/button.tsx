import React from 'react';
import Link from 'next/link';
import { Loader2 } from 'lucide-react';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  href?: string;
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost';
  isLoading?: boolean;
  icon?: React.ReactNode;
}

export function Button({
  children,
  href,
  variant = 'primary',
  isLoading,
  icon,
  className = '',
  disabled,
  ...props
}: ButtonProps) {
  const baseStyle =
    'inline-flex items-center justify-center gap-2 font-bold transition-all duration-300 disabled:opacity-50 disabled:pointer-events-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 focus-visible:ring-offset-[#030712] active:scale-[0.98] active:translate-y-0 select-none touch-manipulation text-center min-h-[44px]';

  const variants = {
    primary:
      'bg-blue-600 hover:bg-blue-500 text-white rounded-2xl shadow-[0_0_30px_rgba(37,99,235,0.3)] hover:-translate-y-1 px-6 py-3 md:px-8 md:py-4',
    secondary:
      'bg-white hover:bg-slate-200 text-slate-950 rounded-2xl shadow-[0_0_30px_rgba(255,255,255,0.2)] hover:-translate-y-1 px-6 py-3 md:px-8 md:py-4',
    danger:
      'bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/20 rounded-xl px-5 py-3 md:px-6 md:py-3',
    ghost:
      'glass hover:bg-white/[0.05] text-white rounded-2xl border-white/[0.05] hover:border-white/[0.1] px-6 py-3 md:px-8 md:py-4',
  };

  const content = (
    <>
      {isLoading && <Loader2 className="animate-spin shrink-0" size={20} />}
      {!isLoading && icon}
      <span className="truncate">{children}</span>
    </>
  );

  const classes = `${baseStyle} ${variants[variant]} ${className}`;

  if (href) {
    return (
      <Link href={href} className={classes}>
        {content}
      </Link>
    );
  }

  return (
    <button className={classes} disabled={isLoading || disabled} {...props}>
      {content}
    </button>
  );
}