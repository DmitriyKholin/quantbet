import React from 'react';
import { AlertCircle } from 'lucide-react';

interface ErrorStateProps {
  message: string;
}

export function ErrorState({ message }: ErrorStateProps) {
  return (
    // UX PASS: Плавное появление (animate-in) и легкая пульсация иконки для привлечения внимания
    <div className="bg-red-500/10 border border-red-500/30 text-red-400 p-4 md:p-6 rounded-xl md:rounded-2xl font-bold flex flex-col sm:flex-row items-start sm:items-center gap-3 md:gap-4 w-full animate-in fade-in slide-in-from-bottom-2 duration-300">
      <div className="bg-red-500/20 p-2 rounded-lg border border-red-500/30 shrink-0">
        <AlertCircle size={20} className="md:w-[24px] md:h-[24px] animate-pulse" />
      </div>
      <p className="text-sm md:text-base leading-relaxed">{message}</p>
    </div>
  );
}