'use client';
import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { api } from '@/lib/api';
import { ArchiveRestore, Calendar, Filter, Search, Trophy } from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { ErrorState } from '@/components/ui/error-state';
import { EmptyState } from '@/components/ui/empty-state';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { Button } from '@/components/ui/button';

type HistoryStatusFilter = 'ALL' | 'placed' | 'settled' | 'skipped';

export default function HistoryPage() {
 const [history, setHistory] = useState<any[]>([]);
 const [loading, setLoading] = useState(true);
 const [loadingMore, setLoadingMore] = useState(false);
 const [error, setError] = useState('');
 const [limit, setLimit] = useState(50);
 const [offset, setOffset] = useState(0);
 const [hasMore, setHasMore] = useState(true);
 const [status, setStatus] = useState<HistoryStatusFilter>('ALL');
 const [league, setLeague] = useState('ALL');
 const [dateFrom, setDateFrom] = useState('');
 const [dateTo, setDateTo] = useState('');

 const fetchHistory = async ({
   nextLimit = limit,
   nextOffset = 0,
   append = false,
 }: {
   nextLimit?: number;
   nextOffset?: number;
   append?: boolean;
 }) => {
   setError('');
   if (append) {
     setLoadingMore(true);
   } else {
     setLoading(true);
   }

   try {
     const data = await api.getHistory(
       nextLimit,
       nextOffset,
       status,
       dateFrom || undefined,
       dateTo || undefined,
       league
     );

     if (append) {
       setHistory((prev) => [...prev, ...data]);
     } else {
       setHistory(data);
     }

     setHasMore(data.length === nextLimit);
     setOffset(nextOffset);
   } catch (err: any) {
     setError(err.message || 'Не удалось загрузить историю');
   } finally {
     setLoading(false);
     setLoadingMore(false);
   }
 };

 useEffect(() => {
   setLimit(50);
   setOffset(0);
   setHasMore(true);
   fetchHistory({ nextLimit: 50, nextOffset: 0, append: false });
 }, [status, league, dateFrom, dateTo]);

 const handleLoadMore = () => {
   const nextOffset = offset + limit;
   fetchHistory({ nextLimit: limit, nextOffset, append: true });
 };

 const leagueOptions = useMemo(() => {
   const unique = Array.from(
     new Set(history.map((item) => item.league_name).filter(Boolean))
   ) as string[];
   return unique.sort((a, b) => a.localeCompare(b, 'ru'));
 }, [history]);

 const getStatusClass = (currentStatus: string) => {
   if (currentStatus === 'settled') {
     return 'bg-white/[0.05] text-slate-300 border border-white/[0.1]';
   }
   if (currentStatus === 'placed') {
     return 'bg-blue-500/10 text-blue-400 border border-blue-500/20';
   }
   if (currentStatus === 'skipped') {
     return 'bg-red-500/10 text-red-400 border border-red-500/20';
   }
   return 'bg-white/[0.05] text-slate-400 border border-white/[0.08]';
 };

 const getStatusLabel = (currentStatus: string) => {
   if (currentStatus === 'settled') return 'Рассчитан';
   if (currentStatus === 'placed') return 'В игре';
   if (currentStatus === 'skipped') return 'Пропущен';
   return currentStatus;
 };

 return (
   <div className="max-w-7xl mx-auto space-y-8 md:space-y-10">
     <PageHeader
       title="История системных сигналов"
       description="Общий журнал системных сигналов, прошедших через risk-manager."
     >
       <div className="w-full xl:w-auto">
         <div className="glass rounded-2xl p-3 border border-white/[0.05]">
           <div className="flex items-center gap-2 mb-3">
             <Filter size={14} className="text-blue-400" />
             <span className="text-[10px] uppercase tracking-widest font-bold text-slate-500">
               Фильтры
             </span>
           </div>
           <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-2">
             <div className="flex items-center justify-between gap-3 bg-[#030712] rounded-xl px-3 py-2 border border-white/[0.05]">
               <span className="text-[10px] text-slate-500 font-bold uppercase tracking-widest shrink-0">
                 Статус
               </span>
               <select
                 value={status}
                 onChange={(e) => setStatus(e.target.value as HistoryStatusFilter)}
                 className="bg-transparent text-white text-xs md:text-sm font-bold outline-none cursor-pointer appearance-none text-right truncate w-full"
               >
                 <option value="ALL" className="bg-slate-900">Все</option>
                 <option value="placed" className="bg-slate-900">Placed</option>
                 <option value="settled" className="bg-slate-900">Settled</option>
                 <option value="skipped" className="bg-slate-900">Skipped</option>
               </select>
             </div>

             <div className="flex items-center justify-between gap-3 bg-[#030712] rounded-xl px-3 py-2 border border-white/[0.05]">
               <span className="text-[10px] text-slate-500 font-bold uppercase tracking-widest flex items-center gap-1 shrink-0">
                 <Trophy size={11} /> Лига
               </span>
               <select
                 value={league}
                 onChange={(e) => setLeague(e.target.value)}
                 className="bg-transparent text-white text-xs md:text-sm font-bold outline-none cursor-pointer appearance-none text-right truncate w-full"
               >
                 <option value="ALL" className="bg-slate-900">Все лиги</option>
                 {leagueOptions.map((leagueName) => (
                   <option key={leagueName} value={leagueName} className="bg-slate-900">
                     {leagueName}
                   </option>
                 ))}
               </select>
             </div>

             <div className="flex items-center gap-2 bg-[#030712] rounded-xl px-3 py-2 border border-white/[0.05]">
               <Calendar size={12} className="text-slate-500 shrink-0" />
               <input
                 type="date"
                 value={dateFrom}
                 onChange={(e) => setDateFrom(e.target.value)}
                 className="w-full bg-transparent text-white text-xs md:text-sm font-bold outline-none"
               />
             </div>

             <div className="flex items-center gap-2 bg-[#030712] rounded-xl px-3 py-2 border border-white/[0.05]">
               <Calendar size={12} className="text-slate-500 shrink-0" />
               <input
                 type="date"
                 value={dateTo}
                 onChange={(e) => setDateTo(e.target.value)}
                 className="w-full bg-transparent text-white text-xs md:text-sm font-bold outline-none"
               />
             </div>
           </div>
         </div>
       </div>
     </PageHeader>

     {error && <ErrorState message={error} />}

     {loading && !loadingMore ? (
       <LoadingSkeleton variant="table" />
     ) : history.length === 0 ? (
       <EmptyState
         icon={<ArchiveRestore />}
         title="Отсутствуют транзакции"
         description="Система еще не сформировала и не рассчитала ордера. Данные появятся после обработки первых матчей."
       />
     ) : (
       <>
         <div className="glass rounded-[1.5rem] md:rounded-[2rem] overflow-hidden border border-white/[0.05] shadow-2xl">
           <div className="hidden lg:block overflow-x-auto">
             <table className="w-full text-left text-sm whitespace-nowrap">
               <thead className="bg-white/[0.02] border-b border-white/[0.05]">
                 <tr>
                   <th className="p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Дата (UTC)</th>
                   <th className="p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Лига</th>
                   <th className="p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Матч</th>
                   <th className="p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-center">Исход</th>
                   <th className="p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">Сайз (₽)</th>
                   <th className="p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-center">Статус</th>
                   <th className="p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">PnL (₽)</th>
                   <th className="p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">Детали</th>
                 </tr>
               </thead>
               <tbody className="divide-y divide-white/[0.02]">
                 {history.map((item) => (
                   <tr key={item.bet_id} className="hover:bg-white/[0.02] transition-colors even:bg-black/20">
                     <td className="p-6 text-slate-400 font-medium">
                       {item.placed_at !== 'N/A' ? new Date(item.placed_at).toLocaleString() : 'Нет данных'}
                     </td>
                     <td className="p-6">
                       <span className="inline-flex items-center gap-1.5 bg-blue-500/10 px-3 py-1.5 rounded-lg border border-blue-500/20 text-blue-400 font-black text-[10px] uppercase tracking-widest">
                         <Trophy size={11} />
                         {item.league_name || '—'}
                       </span>
                     </td>
                     <td className="p-6 font-bold text-white text-base truncate max-w-[260px]">{item.match_name}</td>
                     <td className="p-6 text-center">
                       <span className="bg-white/[0.05] px-3 py-1.5 rounded-lg border border-white/[0.05] text-white font-black text-xs">
                         {item.bet_type}
                       </span>
                     </td>
                     <td className="p-6 text-right font-mono text-slate-300 font-medium text-base">
                       {Number(item.stake_amount || 0).toFixed(0)}
                     </td>
                     <td className="p-6 text-center">
                       <span className={`inline-block px-4 py-1.5 rounded-full text-[10px] font-black uppercase tracking-widest ${getStatusClass(item.status)}`}>
                         {getStatusLabel(item.status)}
                       </span>
                     </td>
                     <td
                       className={`p-6 text-right font-black text-lg tracking-tighter ${
                         item.pnl > 0
                           ? 'text-emerald-400 drop-shadow-[0_0_10px_rgba(52,211,153,0.2)]'
                           : item.pnl < 0
                             ? 'text-red-400'
                             : 'text-slate-500'
                       }`}
                     >
                       {item.pnl !== null
                         ? item.pnl > 0
                           ? `+${item.pnl.toFixed(0)}`
                           : item.pnl.toFixed(0)
                         : 'Ожидание'}
                     </td>
                     <td className="p-6 text-right">
                       <Link
                         href={`/dashboard/analytics`}
                         className="inline-flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-bold text-blue-400 bg-blue-500/10 border border-blue-500/20 hover:bg-blue-500/20 transition-colors"
                       >
                         <Search size={14} />
                         Match analysis
                       </Link>
                     </td>
                   </tr>
                 ))}
               </tbody>
             </table>
           </div>

           {/* Мобильный вид таблицы */}
           <div className="block lg:hidden divide-y divide-white/[0.05]">
             {history.map((item) => (
               <div key={item.bet_id} className="p-5 space-y-4 hover:bg-white/[0.02] transition-colors">
                 <div className="flex items-start justify-between gap-3">
                   <div className="space-y-2">
                     <div className="flex flex-wrap items-center gap-2">
                       <span className="inline-flex items-center gap-1.5 bg-blue-500/10 px-2.5 py-1 rounded-md border border-blue-500/20 text-blue-400 font-black text-[10px] uppercase tracking-widest">
                         <Trophy size={10} />
                         {item.league_name || '—'}
                       </span>
                       <span className={`px-2.5 py-1 rounded-full font-black uppercase tracking-widest text-[8px] ${getStatusClass(item.status)}`}>
                         {getStatusLabel(item.status)}
                       </span>
                     </div>
                     <div className="font-bold text-white text-sm line-clamp-2">{item.match_name}</div>
                   </div>
                   <div
                     className={`font-black text-lg tracking-tighter shrink-0 ${
                       item.pnl > 0 ? 'text-emerald-400' : item.pnl < 0 ? 'text-red-400' : 'text-slate-500'
                     }`}
                   >
                     {item.pnl !== null ? (item.pnl > 0 ? `+${item.pnl.toFixed(0)}` : item.pnl.toFixed(0)) : 'Ожид.'}
                   </div>
                 </div>
                 <div className="flex justify-between items-center">
                   <span className="bg-white/[0.05] px-2 py-1 rounded-md border border-white/[0.05] text-white font-black text-xs">
                     {item.bet_type}
                   </span>
                   <span className="text-xs text-slate-400 font-mono">
                     {Number(item.stake_amount || 0).toFixed(0)} ₽
                   </span>
                 </div>
                 <div className="flex justify-between items-center text-[10px]">
                   <span className="text-slate-500">
                     {item.placed_at !== 'N/A' ? new Date(item.placed_at).toLocaleDateString() : 'N/A'}
                   </span>
                   <Link
                     href="/dashboard/analytics"
                     className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-blue-400 bg-blue-500/10 border border-blue-500/20 font-bold uppercase tracking-widest"
                   >
                     <Search size={11} />
                     Analysis
                   </Link>
                 </div>
               </div>
             ))}
           </div>
         </div>

         {hasMore && (
           <div className="flex justify-center mt-8 md:mt-10">
             <Button
               onClick={handleLoadMore}
               isLoading={loadingMore}
               variant="ghost"
               className="w-full sm:w-auto text-sm md:text-base"
             >
               Загрузить более старые
             </Button>
           </div>
         )}
       </>
     )}
   </div>
 );
}