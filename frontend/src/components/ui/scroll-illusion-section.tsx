"use client";
import { Target } from "lucide-react";
import { FadeIn } from "./fade-in";
import { HorizontalScrollIllusion } from "./horizontal-scroll-illusion";
import { MarketFragmentCard } from "./market-fragment-card";

export function ScrollIllusionSection() {
  const foregroundCards = [
    <div key="fg1"><MarketFragmentCard type="CLV" label="Closing Line Value" value="+12.4%" highlight /></div>,
    <div key="fg2"><MarketFragmentCard type="AI" label="AI Context" value="Elevated volatility" /></div>,
    <div key="fg3"><MarketFragmentCard type="match" label="Top Fixture" value="Arsenal vs Liverpool" highlight /></div>,
    <div key="fg4"><MarketFragmentCard type="metric" label="Calculated Edge" value="+4.1%" /></div>,
    <div key="fg5"><MarketFragmentCard type="risk" label="Risk Manager" value="Stake Compression" highlight /></div>,
    <div key="fg6"><MarketFragmentCard type="market" label="Live Tracking" value="Odds Shift: -0.25" /></div>,
    <div key="fg7"><MarketFragmentCard type="CLV" label="Closing Line Value" value="+8.7%" highlight /></div>,
    <div key="fg8"><MarketFragmentCard type="metric" label="Expected Value Engine" value="+5.3% EV" highlight /></div>,
    <div key="fg9"><MarketFragmentCard type="metric" label="Market Efficiency Gap" value="3.8% mispriced" /></div>,
    <div key="fg10"><MarketFragmentCard type="risk" label="Portfolio Risk Gate" value="Exposure 11.2%" highlight /></div>,
    <div key="fg11"><MarketFragmentCard type="market" label="Live Shift" value="Sharp Money" /></div>,
    <div key="fg12"><MarketFragmentCard type="AI" label="Chaos Alert" value="Coach Fired" /></div>,
    <div key="fg13"><MarketFragmentCard type="CLV" label="Closing Edge" value="+5.8%" highlight /></div>,
    <div key="fg14"><MarketFragmentCard type="metric" label="Kelly Criterion" value="0.25x Active" /></div>,
    <div key="fg15"><MarketFragmentCard type="risk" label="Block Active" value="Uncertainty 0.82" /></div>,
    <div key="fg16"><MarketFragmentCard type="match" label="Derby Day" value="High Volatility" highlight /></div>,
    <div key="fg17"><MarketFragmentCard type="metric" label="Poisson xG" value="3.1 vs 0.9" /></div>,
    <div key="fg18"><MarketFragmentCard type="CLV" label="Beat the line" value="Closing +9.1%" highlight /></div>,
    <div key="fg19"><MarketFragmentCard type="AI" label="Market Drift" value="Late money detected" /></div>,
    <div key="fg20"><MarketFragmentCard type="risk" label="Variance Shield" value="Bankroll Guard ON" highlight /></div>,
  ];

  const midCards = [
    <div key="mid1"><MarketFragmentCard type="market" label="Draw Inflation Check" value="Draw overpriced" /></div>,
    <div key="mid2"><MarketFragmentCard type="metric" label="Home Pressure Index" value="72 / 100" /></div>,
    <div key="mid3"><MarketFragmentCard type="AI" label="Away Fatigue Signal" value="Compressed recovery" /></div>,
    <div key="mid4"><MarketFragmentCard type="market" label="Pre-Kick Drift" value="-0.18 before KO" /></div>,
    <div key="mid5"><MarketFragmentCard type="market" label="Line Compression" value="Spread tightening" /></div>,
    <div key="mid6"><MarketFragmentCard type="metric" label="Bookmaker Margin" value="4.6% removed" /></div>,
    <div key="mid7"><MarketFragmentCard type="match" label="Bundesliga Clash" value="Bayern vs BVB" /></div>,
    <div key="mid8"><MarketFragmentCard type="AI" label="Weather Impact" value="Heavy Rain Alert" /></div>,
    <div key="mid9"><MarketFragmentCard type="CLV" label="Trend Projection" value="Closing Line Gap" /></div>,
    <div key="mid10"><MarketFragmentCard type="risk" label="Max Exposure" value="Limit 15%" /></div>,
    <div key="mid11"><MarketFragmentCard type="market" label="Volume Spike" value="Asian Syndicate" /></div>,
    <div key="mid12"><MarketFragmentCard type="metric" label="Power Rating" value="Home +1.4" /></div>,
    <div key="mid13"><MarketFragmentCard type="AI" label="Motivation Factor" value="Relegation battle" /></div>,
    <div key="mid14"><MarketFragmentCard type="market" label="Odds Movement" value="Home drop 0.15" /></div>,
    <div key="mid15"><MarketFragmentCard type="metric" label="Poisson Grid" value="2-1 Most Probable" /></div>,
  ];

  const backgroundCards = [
    <div key="bg1"><MarketFragmentCard type="market" label="Market Behavior" value="Market Drift" /></div>,
    <div key="bg2"><MarketFragmentCard type="CLV" label="Trend Analysis" value="Closing Pressure" /></div>,
    <div key="bg3"><MarketFragmentCard type="market" label="Smart Money" value="Sharp Action" /></div>,
    <div key="bg4"><MarketFragmentCard type="risk" label="Portfolio Protection" value="Cap Active" /></div>,
    <div key="bg5"><MarketFragmentCard type="metric" label="Poisson Distribution" value="xG 2.4 - 1.1" /></div>,
    <div key="bg6"><MarketFragmentCard type="AI" label="News Sentiment" value="Player Injury" /></div>,
    <div key="bg7"><MarketFragmentCard type="metric" label="Volume Spike" value="High Liquidity" /></div>,
    <div key="bg8"><MarketFragmentCard type="AI" label="News Volatility Layer" value="Headline risk" /></div>,
    <div key="bg9"><MarketFragmentCard type="market" label="Margin Cleaned" value="True odds restored" /></div>,
    <div key="bg10"><MarketFragmentCard type="market" label="Line Compression" value="Late squeeze" /></div>,
    <div key="bg11"><MarketFragmentCard type="AI" label="Sentiment Shift" value="Positive" /></div>,
    <div key="bg12"><MarketFragmentCard type="metric" label="Features" value="Dixon-Coles Init" /></div>,
    <div key="bg13"><MarketFragmentCard type="risk" label="Kelly Fraction" value="0.25 Base" /></div>,
    <div key="bg14"><MarketFragmentCard type="CLV" label="DB Sync" value="Writing closing line" /></div>,
    <div key="bg15"><MarketFragmentCard type="AI" label="Inference" value="CatBoost Predict" /></div>,
  ];

  const customTitle = (
    <FadeIn direction="up" className="w-full max-w-4xl mx-auto">
      <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-[10px] md:text-xs font-black uppercase tracking-widest mb-4 md:mb-6 shadow-[0_0_15px_rgba(59,130,246,0.15)]">
        <Target size={14} /> Live Data Scene
      </div>
      <h2 className="text-4xl md:text-6xl font-black text-white tracking-tighter mb-4 drop-shadow-md">
        Нейросетевой поток данных
      </h2>
      <p className="text-slate-400 font-light text-base md:text-xl leading-relaxed max-w-2xl mx-auto">
        Синхронизация с рынком в реальном времени. Оценка вероятностей, анализ хаоса и фиксация неэффективностей.
      </p>
    </FadeIn>
  );

  return (
    <section className="relative w-full bg-[#030712] overflow-hidden">
      <div className="absolute top-0 left-0 w-full h-full pointer-events-none z-0">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] md:w-[1000px] h-[600px] md:h-[1000px] bg-blue-600/10 blur-[120px] md:blur-[150px] rounded-full mix-blend-screen transform-gpu backface-hidden"></div>
      </div>

      <HorizontalScrollIllusion
        title={customTitle}
        foregroundItems={foregroundCards}
        midItems={midCards}
        backgroundItems={backgroundCards}
        className="z-10 relative"
      />
    </section>
  );
}