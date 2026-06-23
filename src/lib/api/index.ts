/**
 * API Layer — wired to FastAPI backend at /api/v1
 *
 * All signatures match the original placeholder layer so existing
 * pages work without modification.
 */
import { authStore } from "@/lib/auth-store";
import { toast } from "sonner";

const BASE = "http://localhost:8000/api/v1";

// ── HTTP Helpers ──────────────────────────────────────────────────────────────

async function request<T>(
  path: string,
  options: RequestInit = {},
  authenticated = true,
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };

  if (authenticated) {
    const token = authStore.getToken();
    if (token) headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${BASE}${path}`, { ...options, headers });

  if (res.status === 401) {
    // Try refresh
    const refreshed = await tryRefresh();
    if (refreshed) {
      headers["Authorization"] = `Bearer ${authStore.getToken()}`;
      const retry = await fetch(`${BASE}${path}`, { ...options, headers });
      if (retry.ok) return retry.json() as Promise<T>;
    }
    authStore.clear();
    if (typeof window !== "undefined") window.location.href = "/login";
    throw new Error("Session expired");
  }

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      if (err.detail) {
        if (Array.isArray(err.detail)) {
          // FastAPI 422 Unprocessable Entity — detail is an array of validation errors
          detail = err.detail.map((d: { msg?: string }) => d.msg ?? String(d)).join("; ");
        } else {
          detail = String(err.detail);
        }
      }
    } catch {}
    throw new Error(detail);
  }

  const text = await res.text();
  if (!text) return {} as T;
  return JSON.parse(text) as T;
}

async function tryRefresh(): Promise<boolean> {
  const refresh = authStore.getRefreshToken();
  if (!refresh) return false;
  try {
    const res = await fetch(`${BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (res.ok) {
      const data = await res.json();
      authStore.setToken(data.access_token);
      authStore.setRefreshToken(data.refresh_token);
      return true;
    }
  } catch {}
  return false;
}

// ── Auth ──────────────────────────────────────────────────────────────────────

export const authApi = {
  async login(email: string, password: string) {
    const data = await request<{
      access_token: string;
      refresh_token: string;
      user: import("@/lib/auth-store").AuthUser;
    }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }, false);
    authStore.setToken(data.access_token);
    authStore.setRefreshToken(data.refresh_token);
    authStore.setUser(data.user);
    return data;
  },

  async register(fullName: string, email: string, password: string) {
    const data = await request<{
      access_token: string;
      refresh_token: string;
      user: import("@/lib/auth-store").AuthUser;
    }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ full_name: fullName, email, password }),
    }, false);
    authStore.setToken(data.access_token);
    authStore.setRefreshToken(data.refresh_token);
    authStore.setUser(data.user);
    return data;
  },

  async forgotPassword(email: string) {
    return request("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    }, false);
  },

  async resetPassword(token: string, newPassword: string) {
    return request("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, new_password: newPassword }),
    }, false);
  },

  async logout() {
    try { await request("/auth/logout", { method: "POST" }); } catch {}
    authStore.clear();
    return { ok: true };
  },

  async me() {
    const data = await request<{ user: import("@/lib/auth-store").AuthUser }>("/auth/me");
    authStore.setUser(data.user);
    return data.user;
  },
};

// ── Documents ─────────────────────────────────────────────────────────────────

export interface Document {
  id: string;
  name: string;
  original_name: string;
  file_type: string;
  size_bytes: number;
  size: string;
  status: "processing" | "indexed" | "error";
  language: string;
  chunk_count: number;
  uploaded: string;
}

export const documentsApi = {
  async list(q?: string): Promise<Document[]> {
    const url = q ? `/documents?q=${encodeURIComponent(q)}` : "/documents";
    const data = await request<{ documents: Document[] }>(url);
    return data.documents;
  },

  async upload(files: File[]): Promise<{ results: Array<{ name: string; status: string; document?: Document }> }> {
    const token = authStore.getToken();
    const formData = new FormData();
    files.forEach((f) => formData.append("files", f));

    const res = await fetch(`${BASE}/documents/upload`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Upload failed");
    }
    return res.json();
  },

  async rename(id: string, name: string) {
    return request(`/documents/${id}/rename`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    });
  },

  async remove(id: string) {
    return request(`/documents/${id}`, { method: "DELETE" });
  },

  async download(id: string) {
    const token = authStore.getToken();
    const url = `${BASE}/documents/${id}/download`;
    const link = document.createElement("a");
    link.href = url;
    if (token) {
      // Fetch and create blob URL for authenticated download
      const res = await fetch(url, { headers: { Authorization: `Bearer ${token}` } });
      const blob = await res.blob();
      const cd = res.headers.get("content-disposition");
      const filename = cd?.match(/filename="?([^"]+)"?/)?.[1] || "document";
      const blobUrl = URL.createObjectURL(blob);
      link.href = blobUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(blobUrl);
    }
    return { ok: true };
  },

  async preview(id: string) {
    return request<{ document: Document; preview: string }>(`/documents/${id}/preview`);
  },

  async status(id: string) {
    return request<{ status: string; chunk_count: number; error?: string }>(`/documents/${id}/status`);
  },
};

// ── Chat ──────────────────────────────────────────────────────────────────────

export interface ChatSession {
  id: string;
  title: string;
  created_at: string;
}

export interface ChatMessage {
  id: string;
  chat_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  sources?: Source[] | null;
  created_at: string;
}

export interface Source {
  document_id: string;
  document_name: string;
  paragraph?: number;
  page?: number;
  excerpt: string;
  score: number;
  timestamp: string;
}

export const chatApi = {
  async listChats(): Promise<ChatSession[]> {
    const data = await request<{ sessions: ChatSession[] }>("/chat/sessions");
    return data.sessions;
  },

  async createChat(title = "New chat"): Promise<ChatSession> {
    const data = await request<{ session: ChatSession }>("/chat/sessions", {
      method: "POST",
      body: JSON.stringify({ title }),
    });
    return data.session;
  },

  async deleteChat(id: string) {
    return request(`/chat/sessions/${id}`, { method: "DELETE" });
  },

  async getMessages(chatId: string): Promise<ChatMessage[]> {
    const data = await request<{ messages: ChatMessage[] }>(`/chat/sessions/${chatId}/messages`);
    return data.messages;
  },

  /**
   * Streaming ask — returns an EventSource-like async generator.
   * Yields objects: { type: "token"|"sources"|"done"|"error", content: any }
   */
  async *streamMessage(
    chatId: string,
    question: string,
    language = "en",
  ): AsyncGenerator<{ type: string; content: unknown }> {
    const token = authStore.getToken();
    const res = await fetch(`${BASE}/chat/sessions/${chatId}/ask`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ question, language }),
    });

    if (!res.ok || !res.body) {
      const err = await res.json().catch(() => ({}));
      yield { type: "error", content: err.detail || "Request failed" };
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";

      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;
        const raw = line.slice(6).trim();
        if (!raw) continue;
        try {
          yield JSON.parse(raw);
        } catch {}
      }
    }
  },

  async regenerate(chatId: string, question: string, language = "en") {
    return chatApi.streamMessage(chatId, question, language);
  },

  async exportChat(chatId: string) {
    return request<{ content: string; filename: string }>(`/chat/sessions/${chatId}/export`);
  },

  async getSuggestions(): Promise<string[]> {
    const data = await request<{ suggestions: string[] }>("/chat/suggestions");
    return data.suggestions;
  },
};

// ── Analytics ─────────────────────────────────────────────────────────────────

export const analyticsApi = {
  async dashboard() {
    return request<{
      totalDocuments: number;
      totalChats: number;
      questionsAsked: number;
      storageUsedMb: number;
      storageLimitMb: number;
    }>("/analytics/dashboard");
  },

  async uploadTrend(days = 7) {
    const data = await request<{ trend: Array<{ day: string; uploads: number }> }>(
      `/analytics/trends/uploads?days=${days}`
    );
    return data.trend;
  },

  async activityTrend(weeks = 4) {
    const data = await request<{ trend: Array<{ week: string; chats: number; questions: number }> }>(
      `/analytics/trends/activity?weeks=${weeks}`
    );
    return data.trend;
  },

  async languageDistribution() {
    const data = await request<{ distribution: Array<{ name: string; value: number }> }>(
      "/analytics/languages"
    );
    return data.distribution;
  },

  async recentActivity(limit = 10) {
    const data = await request<{ events: Array<Record<string, unknown>> }>(
      `/analytics/activity/recent?limit=${limit}`
    );
    return data.events;
  },
};

// ── Profile ───────────────────────────────────────────────────────────────────

export const profileApi = {
  async get() {
    return request<{ user: import("@/lib/auth-store").AuthUser }>("/profile");
  },

  async update(patch: { full_name?: string; email?: string }) {
    const data = await request<{ user: import("@/lib/auth-store").AuthUser }>("/profile", {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
    authStore.setUser(data.user);
    return data;
  },

  async uploadAvatar(file: File) {
    const token = authStore.getToken();
    const formData = new FormData();
    formData.append("file", file);
    const res = await fetch(`${BASE}/profile/avatar`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });
    if (!res.ok) throw new Error("Avatar upload failed");
    return res.json() as Promise<{ avatar_url: string }>;
  },

  async changePassword(currentPassword: string, newPassword: string) {
    return request("/profile/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
  },

  async deleteAccount(password: string) {
    return request("/profile", {
      method: "DELETE",
      body: JSON.stringify({ password }),
    });
  },
};

// ── Settings ──────────────────────────────────────────────────────────────────

export const settingsApi = {
  async get() {
    return request<{
      theme: string;
      language: string;
      voice_enabled: boolean;
      notifications: { email: boolean; push: boolean };
      privacy: { share_data: boolean; analytics: boolean };
    }>("/settings");
  },

  async update(patch: Record<string, unknown>) {
    return request("/settings", {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
  },
};

// ── Notifications ─────────────────────────────────────────────────────────────

export const notificationsApi = {
  async list() {
    return request<{
      notifications: Array<{
        id: string;
        type: string;
        title: string;
        message: string;
        read: boolean;
        created_at: string;
      }>;
      unread: number;
    }>("/notifications");
  },

  async markRead(id: string) {
    return request(`/notifications/${id}/read`, { method: "POST" });
  },

  async markAllRead() {
    return request("/notifications/read-all", { method: "POST" });
  },
};

// ── System ────────────────────────────────────────────────────────────────────

export const systemApi = {
  async health() {
    const res = await fetch("http://localhost:8000/api/health");
    return res.json();
  },
};
