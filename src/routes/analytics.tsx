import { createFileRoute } from "@tanstack/react-router";
import { AppShell } from "@/components/layout/app-shell";
import { analyticsApi } from "@/lib/api";
import { useState, useEffect } from "react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart,
  Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";

export const Route = createFileRoute("/analytics")({
  head: () => ({ meta: [{ title: "Analytics — DocMind AI" }] }),
  component: AnalyticsPage,
});

const COLORS = [
  "oklch(0.72 0.16 195)",
  "oklch(0.6 0.2 280)",
  "oklch(0.72 0.16 160)",
  "oklch(0.78 0.15 80)",
  "oklch(0.65 0.22 25)",
];

function Card({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <div className="glass rounded-2xl p-6">
      <h2 className="font-display text-lg font-semibold">{title}</h2>
      {subtitle && <p className="text-sm text-muted-foreground">{subtitle}</p>}
      <div className="mt-4 h-64">{children}</div>
    </div>
  );
}

function AnalyticsPage() {
  const [uploadTrend, setUploadTrend] = useState<Array<{ day: string; uploads: number }>>([]);
  const [activityTrend, setActivityTrend] = useState<Array<{ week: string; chats: number; questions: number }>>([]);
  const [languages, setLanguages] = useState<Array<{ name: string; value: number }>>([]);

  useEffect(() => {
    analyticsApi.uploadTrend().then(setUploadTrend).catch(() => {});
    analyticsApi.activityTrend().then(setActivityTrend).catch(() => {});
    analyticsApi.languageDistribution().then(setLanguages).catch(() => {});
  }, []);

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="font-display text-3xl font-bold tracking-tight">Analytics</h1>
          <p className="mt-1 text-muted-foreground">Live metrics from your workspace.</p>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Card title="Upload trends" subtitle="Documents added per day">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={uploadTrend}>
                <defs>
                  <linearGradient id="ga" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={COLORS[0]} stopOpacity={0.5} />
                    <stop offset="100%" stopColor={COLORS[0]} stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeOpacity={0.1} />
                <XAxis dataKey="day" fontSize={12} stroke="currentColor" opacity={0.6} />
                <YAxis fontSize={12} stroke="currentColor" opacity={0.6} />
                <Tooltip contentStyle={{ background: "var(--color-popover)", border: "1px solid var(--color-border)", borderRadius: 12 }} />
                <Area dataKey="uploads" stroke={COLORS[0]} strokeWidth={2} fill="url(#ga)" />
              </AreaChart>
            </ResponsiveContainer>
          </Card>

          <Card title="User activity" subtitle="Chats and questions weekly">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={activityTrend}>
                <CartesianGrid strokeOpacity={0.1} />
                <XAxis dataKey="week" fontSize={12} stroke="currentColor" opacity={0.6} />
                <YAxis fontSize={12} stroke="currentColor" opacity={0.6} />
                <Tooltip contentStyle={{ background: "var(--color-popover)", border: "1px solid var(--color-border)", borderRadius: 12 }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line dataKey="chats" stroke={COLORS[0]} strokeWidth={2} />
                <Line dataKey="questions" stroke={COLORS[1]} strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </Card>

          <Card title="Language distribution" subtitle="By document language">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={languages} dataKey="value" nameKey="name" innerRadius={60} outerRadius={90} paddingAngle={4}>
                  {languages.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Tooltip contentStyle={{ background: "var(--color-popover)", border: "1px solid var(--color-border)", borderRadius: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </Card>

          <Card title="Storage growth" subtitle="Cumulative upload trend">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={uploadTrend}>
                <CartesianGrid strokeOpacity={0.1} />
                <XAxis dataKey="day" fontSize={12} stroke="currentColor" opacity={0.6} />
                <YAxis fontSize={12} stroke="currentColor" opacity={0.6} />
                <Tooltip contentStyle={{ background: "var(--color-popover)", border: "1px solid var(--color-border)", borderRadius: 12 }} />
                <Bar dataKey="uploads" radius={[8, 8, 0, 0]}>
                  {uploadTrend.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
