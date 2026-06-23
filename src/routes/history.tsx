import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { AppShell } from "@/components/layout/app-shell";
import { chatApi, analyticsApi, type ChatSession } from "@/lib/api";
import { MessageSquare, Clock, Trash2 } from "lucide-react";
import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { motion, AnimatePresence } from "framer-motion";

export const Route = createFileRoute("/history")({
  head: () => ({ meta: [{ title: "History — DocMind AI" }] }),
  component: HistoryPage,
});

function HistoryPage() {
  const nav = useNavigate();
  const [chats, setChats] = useState<ChatSession[]>([]);
  const [activity, setActivity] = useState<Array<Record<string, unknown>>>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      chatApi.listChats(),
      analyticsApi.recentActivity(20),
    ]).then(([c, a]) => {
      setChats(c);
      setActivity(a);
    }).catch(() => {}).finally(() => setLoading(false));
  }, []);

  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await chatApi.deleteChat(id);
      setChats((prev) => prev.filter((c) => c.id !== id));
      toast.success("Chat deleted");
    } catch {
      toast.error("Failed to delete");
    }
  };

  const activityLabel = (type: string) => {
    const map: Record<string, string> = {
      upload: "Uploaded",
      delete: "Deleted",
      download: "Downloaded",
      question: "Asked a question in",
      login: "Logged in",
    };
    return map[type] ?? type;
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="font-display text-3xl font-bold tracking-tight">History</h1>
          <p className="mt-1 text-muted-foreground">Your past conversations and activity.</p>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {/* Recent chats */}
          <div className="glass rounded-2xl p-6">
            <h2 className="font-display text-lg font-semibold">Recent chats</h2>
            {loading && (
              <p className="mt-4 text-sm text-muted-foreground animate-pulse">Loading...</p>
            )}
            {!loading && chats.length === 0 && (
              <p className="mt-4 text-sm text-muted-foreground">
                No chats yet. <button onClick={() => nav({ to: "/chat" })} className="text-primary hover:underline">Start chatting →</button>
              </p>
            )}
            <ul className="mt-4 divide-y divide-border">
              <AnimatePresence>
                {chats.map((c) => (
                  <motion.li
                    key={c.id}
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="group flex items-start gap-3 py-3"
                  >
                    <div className="mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
                      <MessageSquare className="h-4 w-4" />
                    </div>
                    <button
                      className="flex-1 text-left min-w-0"
                      onClick={() => nav({ to: "/chat" })}
                    >
                      <p className="truncate text-sm font-medium">{c.title}</p>
                      <p className="text-xs text-muted-foreground">
                        {new Date(c.created_at).toLocaleDateString(undefined, {
                          month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
                        })}
                      </p>
                    </button>
                    <Button
                      size="icon" variant="ghost"
                      className="h-7 w-7 opacity-0 group-hover:opacity-100 text-destructive hover:text-destructive shrink-0"
                      onClick={(e) => handleDelete(c.id, e)}
                      aria-label="Delete chat"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </motion.li>
                ))}
              </AnimatePresence>
            </ul>
          </div>

          {/* Activity log */}
          <div className="glass rounded-2xl p-6">
            <h2 className="font-display text-lg font-semibold">Activity log</h2>
            {loading && (
              <p className="mt-4 text-sm text-muted-foreground animate-pulse">Loading...</p>
            )}
            {!loading && activity.length === 0 && (
              <p className="mt-4 text-sm text-muted-foreground">No activity recorded yet.</p>
            )}
            <ul className="mt-4 space-y-4">
              {activity.map((a) => {
                const payload = (a.event_payload ?? {}) as Record<string, unknown>;
                const target = (payload.name as string) ??
                  (payload.document_id ? String(payload.document_id).slice(0, 8) + "…" : "");
                return (
                  <li key={a.id as string} className="flex items-start gap-3">
                    <Clock className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
                    <div className="flex-1 text-sm min-w-0">
                      <p>
                        <span className="text-muted-foreground">{activityLabel(a.event_type as string)}</span>
                        {target && <> <span className="font-medium truncate">{target}</span></>}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {new Date(a.created_at as string).toLocaleString(undefined, {
                          month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
                        })}
                      </p>
                    </div>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
