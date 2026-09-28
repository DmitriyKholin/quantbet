"use client";

import { Youtube, Instagram, Send } from "lucide-react";

const SOCIALS = [
  { name: "YouTube",   href: "https://youtube.com/@quantbetqq",        icon: Youtube,   hover: "hover:text-red-400 hover:border-red-500/40 hover:bg-red-500/10" },
  { name: "Instagram", href: "https://www.instagram.com/quantbet.ru",  icon: Instagram, hover: "hover:text-pink-400 hover:border-pink-500/40 hover:bg-pink-500/10" },
  { name: "Telegram",  href: "https://t.me/DmitriyKh0",                icon: Send,      hover: "hover:text-cyan-400 hover:border-cyan-500/40 hover:bg-cyan-500/10" },
];

/** icons — компактно для шапки | inline — с подписью | block — крупно для футера */
export function SocialLinks({
  variant = "icons",
  className = "",
}: {
  variant?: "icons" | "inline" | "block";
  className?: string;
}) {
  if (variant === "block") {
    return (
      <div className={className}>
        <div className="text-[10px] font-mono uppercase tracking-widest text-slate-500 mb-3">
          Мы в соцсетях
        </div>
        <div className="flex flex-wrap gap-2">
          {SOCIALS.map(({ name, href, icon: Icon, hover }) => (
            <a key={name} href={href} target="_blank" rel="noreferrer noopener" aria-label={name}
               className={`inline-flex items-center gap-2 rounded-xl border border-white/[0.08] bg-white/[0.02] px-4 py-2.5 text-sm font-bold text-slate-300 transition-all duration-300 ${hover}`}>
              <Icon size={16} className="shrink-0" />
              {name}
            </a>
          ))}
        </div>
      </div>
    );
  }

  if (variant === "inline") {
    return (
      <div className={`flex items-center gap-3 flex-wrap justify-center ${className}`}>
        <span className="text-[10px] font-mono uppercase tracking-widest text-slate-500">
          Разборы матчей:
        </span>
        <div className="flex gap-2">
          {SOCIALS.map(({ name, href, icon: Icon, hover }) => (
            <a key={name} href={href} target="_blank" rel="noreferrer noopener" aria-label={name} title={name}
               className={`inline-flex h-9 w-9 items-center justify-center rounded-full border border-white/[0.08] bg-white/[0.02] text-slate-400 transition-all duration-300 hover:-translate-y-0.5 ${hover}`}>
              <Icon size={16} />
            </a>
          ))}
        </div>
      </div>
    );
  }

  // icons — теперь с рамкой, иначе на тёмном фоне их не видно
  return (
    <div className={`flex items-center gap-1.5 ${className}`}>
      {SOCIALS.map(({ name, href, icon: Icon, hover }) => (
        <a key={name} href={href} target="_blank" rel="noreferrer noopener" aria-label={name} title={name}
           className={`inline-flex h-8 w-8 items-center justify-center rounded-full border border-white/[0.08] bg-white/[0.02] text-slate-400 transition-all duration-300 ${hover}`}>
          <Icon size={14} />
        </a>
      ))}
    </div>
  );
}
