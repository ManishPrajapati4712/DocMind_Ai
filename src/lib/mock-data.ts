// Mock data used across the UI. Replace with real API calls in Phase 2.

export const mockUser = {
  id: "u_1",
  name: "Aarav Patel",
  email: "aarav@docmind.ai",
  avatar: "",
  joined: "2025-01-15",
  plan: "Pro",
};

export const mockStats = {
  totalDocuments: 142,
  totalChats: 89,
  questionsAsked: 1247,
  storageUsedMb: 384,
  storageLimitMb: 2048,
};

export const mockDocuments = [
  { id: "d1", name: "Q4 Financial Report.pdf", type: "PDF", size: "2.4 MB", uploaded: "2 hours ago", status: "indexed" },
  { id: "d2", name: "Product Roadmap 2026.docx", type: "DOCX", size: "812 KB", uploaded: "1 day ago", status: "indexed" },
  { id: "d3", name: "Team Meeting Notes.txt", type: "TXT", size: "44 KB", uploaded: "3 days ago", status: "indexed" },
  { id: "d4", name: "Engineering Handbook.pdf", type: "PDF", size: "5.1 MB", uploaded: "1 week ago", status: "processing" },
  { id: "d5", name: "Marketing Strategy.pdf", type: "PDF", size: "1.8 MB", uploaded: "2 weeks ago", status: "indexed" },
];

export const mockActivity = [
  { id: 1, action: "Uploaded", target: "Q4 Financial Report.pdf", time: "2h ago" },
  { id: 2, action: "Asked", target: "What were the Q4 highlights?", time: "3h ago" },
  { id: 3, action: "Chatted with", target: "Product Roadmap 2026", time: "1d ago" },
  { id: 4, action: "Deleted", target: "Old Draft v1.docx", time: "2d ago" },
];

export const mockChats = [
  { id: "c1", title: "Q4 Report Insights", lastMessage: "Summarize key revenue drivers...", time: "2h ago" },
  { id: "c2", title: "Roadmap Questions", lastMessage: "What ships in Q2?", time: "1d ago" },
  { id: "c3", title: "Handbook Review", lastMessage: "Onboarding policy...", time: "3d ago" },
];

export const mockMessages = [
  { id: "m1", role: "user" as const, content: "Summarize the key findings from the Q4 financial report." },
  { id: "m2", role: "assistant" as const, content: "Based on the Q4 report, three key findings stand out:\n\n1. Revenue grew 24% YoY driven by enterprise adoption\n2. Customer retention reached 96%, the highest in company history\n3. Operating margin expanded to 18% from 12% last year\n\nWould you like me to dive deeper into any of these areas?" },
  { id: "m3", role: "user" as const, content: "Tell me more about the enterprise adoption." },
];

export const mockSuggestions = [
  "Summarize the latest uploaded document",
  "What are the top action items from this week?",
  "Compare Q3 and Q4 performance",
  "Find all mentions of pricing strategy",
];

export const mockUploadTrend = [
  { day: "Mon", uploads: 4 }, { day: "Tue", uploads: 7 }, { day: "Wed", uploads: 12 },
  { day: "Thu", uploads: 9 }, { day: "Fri", uploads: 15 }, { day: "Sat", uploads: 6 }, { day: "Sun", uploads: 3 },
];

export const mockActivityTrend = [
  { week: "W1", chats: 22, questions: 88 }, { week: "W2", chats: 31, questions: 124 },
  { week: "W3", chats: 28, questions: 142 }, { week: "W4", chats: 42, questions: 198 },
];

export const mockTopics = [
  { name: "Finance", value: 38 }, { name: "Product", value: 27 },
  { name: "Engineering", value: 18 }, { name: "Marketing", value: 11 }, { name: "Legal", value: 6 },
];

export const mockLanguages = [
  { name: "English", value: 72 }, { name: "Hindi", value: 18 }, { name: "Gujarati", value: 10 },
];
