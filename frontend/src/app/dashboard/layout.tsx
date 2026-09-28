'use client';

import { useAuth } from '@/contexts/AuthContext';
import { useRouter, usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  LogOut,
  LayoutDashboard,
  Gem,
  History,
  CreditCard,
  LineChart,
  Menu,
  X,
  Settings,
  Target,
} from 'lucide-react';
import { FadeIn } from '@/components/ui/fade-in';
import { QbMark } from '@/components/brand/qb-mark';
import { QbLoader } from '@/components/brand/qb-loader';

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  useEffect(() => {
    if (!loading && !user) {
      router.push('/login');
    }
  }, [user, loading, router]);

  useEffect(() => {
    setIsMobileMenuOpen(false);
  }, [pathname]);

  if (loading) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-[#030712] relative overflow-hidden">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[300px] md:w-[500px] h-[300px] md:h-[500px] bg-blue-600/10 blur-[80px] md:blur-[120px] rounded-full pointer-events-none mix-blend-screen"></div>
        <QbLoader text="Синхронизация с сервером..." />
      </div>
    );
  }

  if (!user) return null;

  const navItems = [
    { name: 'Обзор', href: '/dashboard', icon: LayoutDashboard },
    { name: 'Value Bets', href: '/dashboard/value-bets', icon: Gem },
    { name: 'История сигналов', href: '/dashboard/history', icon: History },
    { name: 'Аналитика', href: '/dashboard/analytics', icon: LineChart },
    { name: 'CLV', href: '/dashboard/clv', icon: Target },
    { name: 'Подписка', href: '/dashboard/subscription', icon: CreditCard },
    { name: 'Настройки', href: '/dashboard/settings', icon: Settings },
  ];

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-[#030712] text-slate-50 font-sans selection:bg-blue-500/30 relative overflow-x-hidden">
      <div className="md:hidden flex items-center justify-between p-4 bg-[#030712]/90 backdrop-blur-xl border-b border-white/[0.05] sticky top-0 z-40 gap-3">
        <Link href="/" className="flex items-center gap-2 group min-w-0">
          <QbMark className="w-6 h-6 shrink-0" />
          <span className="text-white font-black text-lg tracking-tighter truncate">
            Quant<span className="text-blue-500">Bet</span>
          </span>
        </Link>
        <button
          onClick={() => setIsMobileMenuOpen(true)}
          className="p-2 -mr-2 text-slate-400 hover:text-white transition-colors rounded-lg hover:bg-white/[0.05] shrink-0"
        >
          <Menu size={24} />
        </button>
      </div>

      {isMobileMenuOpen && (
        <div
          className="fixed inset-0 bg-black/60 backdrop-blur-sm z-40 md:hidden"
          onClick={() => setIsMobileMenuOpen(false)}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 w-[88vw] max-w-72 bg-[#030712]/95 backdrop-blur-2xl border-r border-white/[0.05] p-5 md:p-6 flex flex-col justify-between shrink-0 transition-transform duration-300 ease-in-out transform ${
          isMobileMenuOpen ? 'translate-x-0' : '-translate-x-full'
        } md:relative md:w-72 md:max-w-none md:translate-x-0`}
      >
        <div className="min-h-0 flex flex-col">
          <div className="flex justify-between items-center mb-8 md:mb-12 gap-3">
            <Link href="/" className="flex items-center gap-3 group min-w-0">
              <QbMark className="w-8 h-8 group-hover:scale-110 transition-transform duration-500 shrink-0" />
              <span className="text-white font-black text-2xl tracking-tighter truncate">
                Quant<span className="text-blue-500">Bet</span>
              </span>
            </Link>
            <button
              onClick={() => setIsMobileMenuOpen(false)}
              className="md:hidden p-2 -mr-2 text-slate-400 hover:text-white rounded-lg hover:bg-white/[0.05] shrink-0"
            >
              <X size={20} />
            </button>
          </div>

          <nav className="space-y-2 mb-8 overflow-y-auto pr-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = pathname === item.href;

              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setIsMobileMenuOpen(false)}
                  className={`flex items-center gap-4 px-4 py-3 md:px-5 md:py-3.5 rounded-xl md:rounded-2xl transition-all font-medium relative group overflow-hidden ${
                    isActive
                      ? 'text-white bg-white/[0.03] border border-white/[0.05]'
                      : 'text-slate-400 hover:text-slate-100 hover:bg-white/[0.02] border border-transparent'
                  }`}
                >
                  {isActive && <div className="absolute inset-y-0 left-0 w-1 bg-blue-500 shadow-[0_0_10px_#3b82f6] z-10"></div>}
                  <Icon size={20} className={`relative z-10 shrink-0 ${isActive ? 'text-blue-400' : 'group-hover:scale-110 transition-transform'}`} />
                  <span className="relative z-10 truncate">{item.name}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="pt-6 md:pt-8 border-t border-white/[0.05]">
          <div className="text-[10px] text-slate-500 mb-2 uppercase tracking-widest font-bold">Аккаунт сессии</div>
          <div className="text-xs md:text-sm font-bold truncate mb-4 md:mb-6 text-slate-300 bg-[#0a0f1a] py-3 px-4 rounded-xl border border-white/[0.05] shadow-inner">
            {user.email}
          </div>
          <button
            onClick={logout}
            className="flex items-center justify-center gap-2 text-slate-400 hover:text-red-400 hover:bg-red-500/10 transition-colors w-full px-4 py-3 rounded-xl border border-transparent hover:border-red-500/20 font-bold text-sm md:text-base"
          >
            <LogOut size={18} />
            <span>Выйти из системы</span>
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 p-4 md:p-6 lg:p-12 overflow-y-auto overflow-x-hidden relative z-10 bg-[url('data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI0IiBoZWlnaHQ9IjQiPgo8cmVjdCB3aWR0aD0iNCIgaGVpZ2h0PSI0IiBmaWxsPSJub25lIi8+CjxyZWN0IHdpZHRoPSI0IiBoZWlnaHQ9IjEiIGZpbGw9InJnYmEoMjU1LDI1NSwyNTUsMC4wMSkiLz4KPC9zdmc+')]">
        <FadeIn>{children}</FadeIn>
      </main>
    </div>
  );
}