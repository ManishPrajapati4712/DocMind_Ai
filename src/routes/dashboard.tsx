import { createFileRoute } from "@tanstack/react-router";
import { motion } from "framer-motion";
import { FileText, MessageSquare, HelpCircle, HardDrive, Sparkles, TrendingUp } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { analyticsApi } from "@/lib/api";
import { authStore } from "@/lib/auth-store";
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis } from "recharts";
import { useState, useEffect } from "react";

export const Route = createFileRoute("/dashboard")({
  head: () => ({ meta: [{ title: "Dashboard — DocMind AI" }] }),
  component: DashboardPage,
});

interface Stats {
  totalDocuments: number;
  totalChats: number;
  questionsAsked: number;
  storageUsedMb: number;
  storageLimitMb: number;
}

interface UploadPoint {
  day: string;
  uploads: number;
}

interface ActivityItem {
  id: string;
  event_type: string;
  event_payload: Record<string, unknown>;
  created_at: string;
}

function DashboardPage() {
  const user = authStore.getUser();
  const userName = user?.full_name?.split(" ")[0] ?? "there";

  const [stats, setStats] = useState<Stats>({
    totalDocuments: 0,
    totalChats: 0,
    questionsAsked: 0,
    storageUsedMb: 0,
    storageLimitMb: 2048,
  });
  const [uploadTrend, setUploadTrend] = useState<UploadPoint[]>([]);
  const [recentActivity, setRecentActivity] = useState<ActivityItem[]>([]);

  useEffect(() => {
    analyticsApi.dashboard().then(setStats).catch(() => {});
    analyticsApi.uploadTrend().then(setUploadTrend).catch(() => {});
    analyticsApi.recentActivity(6).then((events) => setRecentActivity(events as ActivityItem[])).catch(() => {});
  }, []);

  const cards = [
    { icon: FileText, label: "Total Documents", value: stats.totalDocuments, accent: "from-cyan-500/20" },
    { icon: MessageSquare, label: "Total Chats", value: stats.totalChats, accent: "from-violet-500/20" },
    { icon: HelpCircle, label: "Questions Asked", value: stats.questionsAsked.toLocaleString(), accent: "from-emerald-500/20" },
    {
      icon: HardDrive, label: "Storage Used",
      value: `${stats.storageUsedMb} MB`,
      sub: `of ${stats.storageLimitMb} MB`,
      accent: "from-amber-500/20",
    },
  ];

  const getHour = () => {
    const h = new Date().getHours();
    if (h < 12) return "morning";
    if (h < 17) return "afternoon";
    return "evening";
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="font-display text-3xl font-bold tracking-tight">
            Good {getHour()}, {userName} 👋
          </h1>
          <p className="mt-1 text-muted-foreground">Here's what's happening in your workspace today.</p>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {cards.map((c, i) => (
            <motion.div
              key={c.label}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.05 }}
              className="relative overflow-hidden glass rounded-2xl p-5"
            >
              <div className={`absolute inset-0 -z-10 bg-gradient-to-br ${c.accent} to-transparent opacity-60`} />
              <c.icon className="h-5 w-5 text-primary" />
              <p className="mt-4 text-2xl font-bold font-display">{c.value}</p>
              <p className="text-sm text-muted-foreground">{c.label}</p>
              {c.sub && <p className="mt-1 text-xs text-muted-foreground">{c.sub}</p>}
            </motion.div>
          ))}
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {/* Upload trend chart */}
          <div className="glass rounded-2xl p-6 lg:col-span-2">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="font-display text-lg font-semibold">Upload trend</h2>
                <p className="text-sm text-muted-foreground">Past 7 days</p>
              </div>
              <TrendingUp className="h-5 w-5 text-success" />
            </div>
            <div className="mt-4 h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={uploadTrend}>
                  <defs>
                    <linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="oklch(0.72 0.16 195)" stopOpacity={0.6} />
                      <stop offset="100%" stopColor="oklch(0.72 0.16 195)" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="day" stroke="currentColor" opacity={0.5} fontSize={12} tickLine={false} axisLine={false} />
                  <Tooltip contentStyle={{ background: "var(--color-popover)", border: "1px solid var(--color-border)", borderRadius: 12 }} />
                  <Area type="monotone" dataKey="uploads" stroke="oklch(0.72 0.16 195)" strokeWidth={2} fill="url(#g)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Recent activity */}
          <div className="glass rounded-2xl p-6">
            <h2 className="font-display text-lg font-semibold">Recent activity</h2>
            {recentActivity.length === 0 ? (
              <p className="mt-4 text-sm text-muted-foreground">No activity yet. Upload a document to get started!</p>
            ) : (
              <ul className="mt-4 space-y-4">
                {recentActivity.map((a) => (
                  <li key={a.id} className="flex items-start gap-3">
                    <div className="mt-1 h-2 w-2 rounded-full bg-primary" />
                    <div className="flex-1 text-sm">
                      <p>
                        <span className="text-muted-foreground capitalize">{a.event_type}</span>{" "}
                        <span className="font-medium">
                          {(a.event_payload?.name as string) || (a.event_payload?.document_id as string)?.slice(0, 8) || ""}
                        </span>
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {new Date(a.created_at).toLocaleTimeString()}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* AI Insights */}
        <div className="glass rounded-2xl p-6">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-primary" />
            <h2 className="font-display text-lg font-semibold">AI workspace overview</h2>
          </div>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
            {[
              stats.totalDocuments === 0
                ? "Upload your first document to start chatting with AI."
                : `You have ${stats.totalDocuments} document${stats.totalDocuments !== 1 ? "s" : ""} indexed and ready for AI queries.`,
              stats.questionsAsked === 0
                ? "Head to AI Chat to ask questions about your documents."
                : `You've asked ${stats.questionsAsked} question${stats.questionsAsked !== 1 ? "s" : ""} across all chats.`,
              `${stats.storageUsedMb} MB used of ${stats.storageLimitMb} MB. ${Math.round((stats.storageUsedMb / stats.storageLimitMb) * 100)}% capacity.`,
            ].map((t, i) => (
              <div key={i} className="rounded-xl bg-gradient-to-br from-primary/10 to-transparent p-4 text-sm">
                {t}
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
