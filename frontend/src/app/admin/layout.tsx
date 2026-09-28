'use client';

import { useAuth } from '@/contexts/AuthContext';
import { useRouter, usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { LogOut, ShieldAlert, Users, CreditCard, MessageSquare, Activity, ShieldCheck, LayoutDashboard, Menu, X, Film, Bell } from 'lucide-react';
import { FadeIn } from '@/components/ui/fade-in';
import { QbMark } from '@/components/brand/qb-mark';
import { QbLoader } from '@/components/brand/qb-loader';

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  useEffect(() => {
    if (!loading) {
      if (!user) {
        router.push('/login');
      } else if (user.role !== 'admin') {
        router.push('/dashboard');
      }
    }
  }, [user, loading, router]);

  useEffect(() => {
    setIsMobileMenuOpen(false);
  }, [pathname]);

  if (loading || !user || user.role !== 'admin') {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#030712] relative overflow-hidden">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[300px] md:w-[500px] h-[300px] md:h-[500px] bg-red-600/10 blur-[80px] md:blur-[120px] rounded-full pointer-events-none mix-blend-screen"></div>
        <QbLoader text="Проверка прав доступа..." />
      </div>
    );
  }

  const navItems = [
    { name: 'Обзор', href: '/admin', icon: LayoutDashboard },
    { name: 'Пользователи', href: '/admin/users', icon: Users },
    { name: 'Подписки', href: '/admin/subscriptions', icon: ShieldCheck },
    { name: 'Платежи', href: '/admin/payments', icon: CreditCard },
    { name: 'Сигналы и CLV', href: '/admin/signals', icon: Activity },
    { name: 'Видео-фабрика', href: '/admin/video', icon: Film },
    { name: 'Алерты', href: '/admin/alerts', icon: Bell },
    { name: 'Обращения', href: '/admin/contacts', icon: MessageSquare },
  ];

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-[#030712] text-slate-50 font-sans selection:bg-red-500/30 relative overflow-x-hidden">
      <div className="md:hidden flex items-center justify-between p-4 bg-[#030712]/90 backdrop-blur-xl border-b border-white/[0.05] sticky top-0 z-40 gap-3">
        <Link href="/admin" className="flex items-center gap-2 group min-w-0">
          <QbMark className="w-6 h-6 shrink-0" />
          <span className="text-white font-black text-lg tracking-tighter truncate">
            Admin<span className="text-red-500">Panel</span>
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
        } md:relative md:w-72 md:max-w-none md:translate-x-0 shadow-[5px_0_30px_rgba(0,0,0,0.5)]`}
      >
        <div className="min-h-0 flex flex-col">
          <div className="flex justify-between items-center mb-8 md:mb-12 gap-3">
            <Link href="/admin" className="flex items-center gap-3 group min-w-0">
              <QbMark className="w-8 h-8 group-hover:scale-110 transition-transform duration-500 shrink-0" />
              <span className="text-white font-black text-2xl tracking-tighter truncate">
                Admin<span className="text-red-500">Panel</span>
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
              const isActive =
                pathname === item.href ||
                (item.href !== '/admin' && pathname.startsWith(`${item.href}/`));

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
                  {isActive && <div className="absolute inset-y-0 left-0 w-1 bg-red-500 shadow-[0_0_10px_#ef4444] z-10"></div>}
                  <Icon size={20} className={`relative z-10 shrink-0 ${isActive ? 'text-red-400' : 'group-hover:scale-110 transition-transform'}`} />
                  <span className="relative z-10 truncate">{item.name}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="pt-6 md:pt-8 border-t border-white/[0.05]">
          <div className="text-[10px] text-slate-500 mb-2 uppercase tracking-widest font-black flex items-center gap-2">
            <ShieldAlert size={12} className="text-red-500 shrink-0" /> Root Access
          </div>
          <div className="text-xs md:text-sm font-bold truncate mb-4 md:mb-6 text-slate-300 bg-red-950/20 py-3 px-4 rounded-xl border border-red-500/20 shadow-inner">
            {user.email}
          </div>
          <button
            onClick={logout}
            className="flex items-center justify-center gap-2 text-slate-400 hover:text-red-400 hover:bg-red-500/10 transition-colors w-full px-4 py-3 rounded-xl border border-transparent hover:border-red-500/20 font-bold text-sm md:text-base"
          >
            <LogOut size={18} />
            <span>Выйти из админки</span>
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 p-4 md:p-6 lg:p-12 overflow-y-auto overflow-x-hidden relative z-10 bg-[url('data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI0IiBoZWlnaHQ9IjQiPgo8cmVjdCB3aWR0aD0iNCIgaGVpZ2h0PSI0IiBmaWxsPSJub25lIi8+CjxyZWN0IHdpZHRoPSI0IiBoZWlnaHQ9IjEiIGZpbGw9InJnYmEoMjU1LDI1NSwyNTUsMC4wMSkiLz4KPC9zdmc+')]">
        <FadeIn>{children}</FadeIn>
      </main>
    </div>
  );
}