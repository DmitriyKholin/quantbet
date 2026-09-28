"use client";
import React, { useState } from 'react';
import { X } from 'lucide-react';
import { FadeIn } from './fade-in';

interface OnboardingStep {
  icon: React.ReactNode;
  title: string;
  description: string;
}

interface OnboardingCardProps {
  title?: string;
  description?: string;
  steps: OnboardingStep[];
  onDismiss?: () => void;
}

export function OnboardingCard({
  title = "Добро пожаловать в QuantBet",
  description = "Краткий гид по квантовому терминалу:",
  steps,
  onDismiss
}: OnboardingCardProps) {
  const [isVisible, setIsVisible] = useState(true);

  const handleDismiss = () => {
    setIsVisible(false);
    if (onDismiss) onDismiss();
  };

  if (!isVisible) return null;

  return (
    <FadeIn direction="up">
      <div className="relative glass p-6 md:p-8 rounded-[1.5rem] md:rounded-[2rem] border border-blue-500/30 bg-gradient-to-br from-blue-900/20 to-[#030712] mb-8 overflow-hidden glow-border">
        {onDismiss && (
          <button
            onClick={handleDismiss}
            className="absolute top-4 right-4 p-2 text-slate-400 hover:text-white bg-white/[0.05] hover:bg-white/[0.1] rounded-full transition-colors z-10"
            title="Закрыть подсказку"
          >
            <X size={20} />
          </button>
        )}
        <div className="mb-6 md:mb-8 max-w-2xl relative z-10">
          <h3 className="text-2xl md:text-3xl font-black text-white tracking-tight mb-2">{title}</h3>
          <p className="text-slate-300 font-light text-sm md:text-base">{description}</p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 md:gap-6 relative z-10">
          {steps.map((step, idx) => (
            <div key={idx} className="bg-black/20 border border-white/[0.05] p-5 rounded-xl md:rounded-2xl hover:bg-white/[0.02] transition-colors">
              <div className="bg-blue-500/10 w-10 h-10 rounded-lg flex items-center justify-center mb-4 border border-blue-500/20 text-blue-400 shadow-[0_0_15px_rgba(59,130,246,0.1)]">
                {step.icon}
              </div>
              <h4 className="font-bold text-white mb-2 text-sm md:text-base">{step.title}</h4>
              <p className="text-xs md:text-sm text-slate-400 font-light leading-relaxed">{step.description}</p>
            </div>
          ))}
        </div>

        {/* Фоновый блюр для красоты */}
        <div className="absolute -bottom-20 -right-20 w-[300px] h-[300px] bg-blue-600/10 blur-[80px] rounded-full pointer-events-none mix-blend-screen z-0"></div>
      </div>
    </FadeIn>
  );
}