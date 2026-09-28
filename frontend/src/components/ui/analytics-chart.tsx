'use client';
import React from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';

interface ChartPoint {
  date: string;
  value: number;
}

interface AnalyticsChartProps {
  data: ChartPoint[];
  color?: string;
  height?: number;
  valuePrefix?: string;
  valueSuffix?: string;
  isNegative?: boolean;
}

export function AnalyticsChart({
  data,
  color = '#3b82f6',
  height = 300,
  valuePrefix = '',
  valueSuffix = '',
  isNegative = false,
}: AnalyticsChartProps) {
  if (!data || data.length === 0) {
    return (
      <div
        className="w-full flex items-center justify-center text-slate-500 font-light border border-dashed border-white/[0.1] rounded-2xl text-sm px-4 text-center"
        style={{ height }}
      >
        Нет данных для отображения
      </div>
    );
  }

  const gradientId = `color-${color.replace('#', '')}`;

  return (
    <div className="w-full min-w-0" style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 10, right: 6, left: -24, bottom: 0 }}>
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={color} stopOpacity={0.3} />
              <stop offset="95%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>

          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />

          <XAxis
            dataKey="date"
            stroke="rgba(255,255,255,0.2)"
            fontSize={10}
            tickMargin={10}
            minTickGap={20}
          />

          <YAxis
            stroke="rgba(255,255,255,0.2)"
            fontSize={10}
            width={46}
            tickFormatter={(val) => `${valuePrefix}${val}${valueSuffix}`}
            domain={isNegative ? ['auto', 0] : ['auto', 'auto']}
          />

          <Tooltip
            contentStyle={{
              backgroundColor: '#0a0f1a',
              borderColor: 'rgba(255,255,255,0.1)',
              borderRadius: '12px',
              boxShadow: '0 10px 30px rgba(0,0,0,0.5)',
              color: '#fff',
              maxWidth: '240px',
            }}
            itemStyle={{ color: '#fff', fontWeight: 'bold' }}
            formatter={(value) => {
              const num = typeof value === 'number' ? value : Number(value ?? 0);
              return [`${valuePrefix}${num.toFixed(2)}${valueSuffix}`, 'Значение'];
            }}   
            labelStyle={{ color: '#64748b', fontSize: '12px', marginBottom: '4px' }}
          />

          <Area
            type="monotone"
            dataKey="value"
            stroke={color}
            strokeWidth={3}
            fillOpacity={1}
            fill={`url(#${gradientId})`}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}