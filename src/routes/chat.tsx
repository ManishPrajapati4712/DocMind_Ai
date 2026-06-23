import { createFileRoute } from "@tanstack/react-router";
import { useState, useRef, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Send, Mic, MicOff, Volume2, VolumeX, Copy, RefreshCw, Plus,
  MessageSquare, Sparkles, Trash2, Download, ExternalLink, FileText,
} from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { chatApi, type ChatSession, type ChatMessage, type Source } from "@/lib/api";
import { useLanguage } from "@/providers/language-provider";
import { toast } from "sonner";

export const Route = createFileRoute("/chat")({
  head: () => ({ meta: [{ title: "AI Chat — DocMind AI" }] }),
  component: ChatPage,
});

// ── Voice Hooks ────────────────────────────────────────────────────────────────
function useSpeechToText(onResult: (text: string) => void) {
  const [listening, setListening] = useState(false);
  const recRef = useRef<SpeechRecognition | null>(null);

  const start = useCallback(() => {
    const SR = window.SpeechRecognition || (window as unknown as { webkitSpeechRecognition: typeof SpeechRecognition }).webkitSpeechRecognition;
    if (!SR) { toast.error("Voice input not supported in this browser (use Chrome/Edge)"); return; }
    const rec = new SR();
    rec.continuous = false;
    rec.interimResults = false;
    rec.onresult = (e) => { onResult(e.results[0][0].transcript); setListening(false); };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    recRef.current = rec;
    rec.start();
    setListening(true);
  }, [onResult]);

  const stop = useCallback(() => {
    recRef.current?.stop();
    setListening(false);
  }, []);

  return { listening, start, stop };
}

function useTTS() {
  const [speaking, setSpeaking] = useState(false);
  const speak = useCallback((text: string) => {
    if (!window.speechSynthesis) { toast.error("Text-to-speech not supported"); return; }
    window.speechSynthesis.cancel();
    const utt = new SpeechSynthesisUtterance(text);
    utt.onstart = () => setSpeaking(true);
    utt.onend = () => setSpeaking(false);
    utt.onerror = () => setSpeaking(false);
    window.speechSynthesis.speak(utt);
  }, []);
  const stop = useCallback(() => { window.speechSynthesis?.cancel(); setSpeaking(false); }, []);
  return { speaking, speak, stop };
}

// ── Source Citation Card ────────────────────────────────────────────────────────
function SourceCard({ source }: { source: Source }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div className="rounded-xl border border-border/60 bg-primary/5 p-3 text-xs">
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex w-full items-center justify-between gap-2 text-left"
      >
        <div className="flex items-center gap-2 min-w-0">
          <FileText className="h-3.5 w-3.5 shrink-0 text-primary" />
          <span className="truncate font-medium text-primary">{source.document_name}</span>
          {source.paragraph && (
            <span className="shrink-0 rounded-full bg-primary/15 px-1.5 py-0.5 text-[10px] text-primary">
              Para {source.paragraph}
            </span>
          )}
          {source.page && !source.paragraph && (
            <span className="shrink-0 rounded-full bg-primary/15 px-1.5 py-0.5 text-[10px] text-primary">
              Page {source.page}
            </span>
          )}
        </div>
        <span className="shrink-0 text-muted-foreground">{Math.round(source.score * 100)}% match</span>
      </button>
      {expanded && (
        <p className="mt-2 leading-relaxed text-muted-foreground border-t border-border/40 pt-2">
          {source.excerpt}
        </p>
      )}
    </div>
  );
}

// ── Message Bubble ──────────────────────────────────────────────────────────────
function MessageBubble({
  msg,
  onCopy,
  onSpeak,
  onRegenerate,
  speaking,
}: {
  msg: ChatMessage & { streaming?: boolean };
  onCopy: (text: string) => void;
  onSpeak: (text: string) => void;
  onRegenerate?: () => void;
  speaking: boolean;
}) {
  if (msg.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[80%] rounded-2xl bg-primary px-4 py-2.5 text-sm text-primary-foreground">
          {msg.content}
        </div>
      </div>
    );
  }

  return (
    <div className="flex justify-start">
      <div className="max-w-[85%] space-y-2">
        <div className="whitespace-pre-wrap rounded-2xl text-sm text-foreground/95 leading-relaxed">
          {msg.content}
          {msg.streaming && (
            <motion.span
              animate={{ opacity: [1, 0] }}
              transition={{ duration: 0.5, repeat: Infinity }}
              className="ml-0.5 inline-block h-4 w-0.5 bg-primary align-middle"
            />
          )}
        </div>

        {msg.sources && msg.sources.length > 0 && (
          <div className="space-y-1.5">
            <p className="text-xs font-medium text-muted-foreground">📚 Sources</p>
            {msg.sources.map((s, i) => (
              <SourceCard key={i} source={s} />
            ))}
          </div>
        )}

        {!msg.streaming && (
          <div className="flex gap-1">
            <Button
              size="icon" variant="ghost" className="h-7 w-7"
              onClick={() => onCopy(msg.content)}
              title="Copy"
            >
              <Copy className="h-3.5 w-3.5" />
            </Button>
            <Button
              size="icon" variant="ghost" className="h-7 w-7"
              onClick={() => onSpeak(msg.content)}
              title={speaking ? "Stop" : "Read aloud"}
            >
              {speaking ? <VolumeX className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
            </Button>
            {onRegenerate && (
              <Button size="icon" variant="ghost" className="h-7 w-7" onClick={onRegenerate} title="Regenerate">
                <RefreshCw className="h-3.5 w-3.5" />
              </Button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// ── Main Page ────────────────────────────────────────────────────────────────────
function ChatPage() {
  const { language } = useLanguage();
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<(ChatMessage & { streaming?: boolean })[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const { speaking, speak, stop: stopTTS } = useTTS();
  const { listening, start: startSTT, stop: stopSTT } = useSpeechToText((text) => {
    setInput((prev) => prev + text);
  });

  // Load sessions
  useEffect(() => {
    chatApi.listChats().then(setSessions).catch(() => {});
    chatApi.getSuggestions().then(setSuggestions).catch(() => {
      setSuggestions([
        "Summarize the latest uploaded document",
        "What are the key findings?",
        "Find all action items",
        "Compare documents I have uploaded",
      ]);
    });
  }, []);

  // Load messages when session changes
  useEffect(() => {
    if (!activeId) return;
    chatApi.getMessages(activeId).then(setMessages).catch(() => {});
  }, [activeId]);

  // Auto-scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleNewChat = async () => {
    try {
      const session = await chatApi.createChat();
      setSessions((prev) => [session, ...prev]);
      setActiveId(session.id);
      setMessages([]);
    } catch {
      toast.error("Failed to create chat");
    }
  };

  const handleDeleteSession = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await chatApi.deleteChat(id);
      setSessions((prev) => prev.filter((s) => s.id !== id));
      if (activeId === id) { setActiveId(null); setMessages([]); }
    } catch {
      toast.error("Failed to delete chat");
    }
  };

  const send = async (text: string) => {
    if (!text.trim() || loading) return;

    let sessionId = activeId;
    if (!sessionId) {
      try {
        const session = await chatApi.createChat(text.slice(0, 60));
        setSessions((prev) => [session, ...prev]);
        setActiveId(session.id);
        sessionId = session.id;
        setMessages([]);
      } catch {
        toast.error("Failed to create chat session");
        return;
      }
    }

    const userMsg: ChatMessage = {
      id: crypto.randomUUID(),
      chat_id: sessionId,
      role: "user",
      content: text,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    // Streaming assistant message
    const assistantId = crypto.randomUUID();
    const assistantMsg: ChatMessage & { streaming: boolean } = {
      id: assistantId,
      chat_id: sessionId,
      role: "assistant",
      content: "",
      streaming: true,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, assistantMsg]);

    try {
      const stream = chatApi.streamMessage(sessionId, text, language);
      let fullText = "";
      let sources: Source[] = [];

      for await (const chunk of stream) {
        if (chunk.type === "sources") {
          sources = chunk.content as Source[];
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, sources } : m
            )
          );
        } else if (chunk.type === "token") {
          fullText += chunk.content as string;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, content: fullText } : m
            )
          );
        } else if (chunk.type === "error") {
          toast.error(chunk.content as string);
          fullText = chunk.content as string;
        }
      }

      // Mark done
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId ? { ...m, streaming: false, content: fullText, sources } : m
        )
      );

      // Update session title in sidebar
      setSessions((prev) =>
        prev.map((s) =>
          s.id === sessionId
            ? { ...s, title: s.title === "New chat" ? text.slice(0, 50) : s.title }
            : s
        )
      );
    } catch (e) {
      toast.error("Chat error. Is the backend running?");
      setMessages((prev) => prev.filter((m) => m.id !== assistantId));
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async () => {
    if (!activeId) return;
    try {
      const { content, filename } = await chatApi.exportChat(activeId);
      const blob = new Blob([content], { type: "text/markdown" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.click();
      URL.revokeObjectURL(url);
      toast.success("Chat exported");
    } catch {
      toast.error("Export failed");
    }
  };

  const activeSession = sessions.find((s) => s.id === activeId);

  return (
    <AppShell>
      <div className="grid h-[calc(100vh-8rem)] grid-cols-1 gap-4 lg:grid-cols-[280px_1fr]">
        {/* Sidebar */}
        <aside className="hidden lg:flex flex-col glass rounded-2xl p-4 gap-3">
          <Button className="w-full justify-start gap-2" variant="outline" onClick={handleNewChat}>
            <Plus className="h-4 w-4" /> New chat
          </Button>
          <div className="flex-1 space-y-1 overflow-y-auto">
            {sessions.length === 0 && (
              <p className="px-3 py-8 text-center text-xs text-muted-foreground">
                No chats yet. Start a new one!
              </p>
            )}
            {sessions.map((s) => (
              <button
                key={s.id}
                onClick={() => setActiveId(s.id)}
                className={`group flex w-full items-start gap-2 rounded-xl p-3 text-left text-sm transition-colors ${
                  activeId === s.id
                    ? "bg-accent text-accent-foreground"
                    : "hover:bg-accent/50"
                }`}
              >
                <MessageSquare className="mt-0.5 h-4 w-4 shrink-0" />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium">{s.title}</p>
                  <p className="text-xs text-muted-foreground">
                    {new Date(s.created_at).toLocaleDateString()}
                  </p>
                </div>
                <Button
                  size="icon" variant="ghost"
                  className="h-6 w-6 opacity-0 group-hover:opacity-100 text-destructive hover:text-destructive"
                  onClick={(e) => handleDeleteSession(s.id, e)}
                >
                  <Trash2 className="h-3 w-3" />
                </Button>
              </button>
            ))}
          </div>
        </aside>

        {/* Chat Panel */}
        <section className="flex min-h-0 flex-col glass rounded-2xl">
          {/* Header */}
          <div className="flex items-center justify-between border-b border-border p-4">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-primary" />
              <span className="font-medium">{activeSession?.title || "Select or start a chat"}</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground">qwen3:8b · FAISS RAG</span>
              {activeId && (
                <Button size="icon" variant="ghost" className="h-7 w-7" onClick={handleExport} title="Export">
                  <Download className="h-3.5 w-3.5" />
                </Button>
              )}
            </div>
          </div>

          {/* Messages */}
          <div className="flex-1 space-y-4 overflow-y-auto p-6">
            {messages.length === 0 && !loading && (
              <div className="flex flex-col items-center justify-center h-full gap-4 text-center">
                <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-primary to-primary/60 shadow-glow">
                  <Sparkles className="h-8 w-8 text-primary-foreground" />
                </div>
                <div>
                  <p className="font-display text-lg font-semibold">Ask anything about your documents</p>
                  <p className="mt-1 text-sm text-muted-foreground">Powered by qwen3:8b with FAISS retrieval</p>
                </div>
              </div>
            )}

            {messages.map((m) => (
              <motion.div key={m.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
                <MessageBubble
                  msg={m}
                  speaking={speaking}
                  onCopy={(text) => {
                    navigator.clipboard?.writeText(text);
                    toast.success("Copied to clipboard");
                  }}
                  onSpeak={(text) => speaking ? stopTTS() : speak(text)}
                  onRegenerate={
                    m.role === "assistant" && !m.streaming
                      ? () => {
                          const lastUser = [...messages].reverse().find((x) => x.role === "user");
                          if (lastUser) send(lastUser.content);
                        }
                      : undefined
                  }
                />
              </motion.div>
            ))}

            {/* Typing indicator */}
            <AnimatePresence>
              {loading && messages[messages.length - 1]?.role !== "assistant" && (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="flex gap-1.5">
                  {[0, 1, 2].map((i) => (
                    <motion.span key={i} className="h-2 w-2 rounded-full bg-primary"
                      animate={{ y: [0, -4, 0] }} transition={{ duration: 0.8, repeat: Infinity, delay: i * 0.15 }}
                    />
                  ))}
                </motion.div>
              )}
            </AnimatePresence>
            <div ref={bottomRef} />
          </div>

          {/* Suggestions */}
          {messages.length === 0 && suggestions.length > 0 && (
            <div className="border-t border-border p-4">
              <p className="mb-2 text-xs font-medium text-muted-foreground">Suggested</p>
              <div className="flex flex-wrap gap-2">
                {suggestions.map((s) => (
                  <button key={s} onClick={() => send(s)}
                    className="rounded-full border border-border bg-secondary/40 px-3 py-1.5 text-xs hover:bg-accent transition-colors">
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Input */}
          <form
            onSubmit={(e) => { e.preventDefault(); send(input); }}
            className="flex items-end gap-2 border-t border-border p-4"
          >
            <Button
              type="button" size="icon" variant="ghost"
              aria-label={listening ? "Stop recording" : "Voice input"}
              onClick={listening ? stopSTT : startSTT}
              className={listening ? "text-destructive" : ""}
            >
              {listening ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
            </Button>
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); }
              }}
              placeholder="Ask anything about your documents..."
              rows={1}
              disabled={loading}
              className="min-h-10 max-h-32 flex-1 resize-none rounded-xl border border-input bg-background px-4 py-2.5 text-sm outline-none focus:border-primary disabled:opacity-50"
            />
            {listening && (
              <div className="flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-destructive animate-pulse" />
                <span className="text-xs text-destructive">Listening...</span>
              </div>
            )}
            <Button type="submit" size="icon" className="shadow-glow" aria-label="Send" disabled={loading || !input.trim()}>
              <Send className="h-4 w-4" />
            </Button>
          </form>
        </section>
      </div>
    </AppShell>
  );
}
