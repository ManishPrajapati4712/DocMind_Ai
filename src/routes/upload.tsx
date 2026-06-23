import { createFileRoute } from "@tanstack/react-router";
import { useState, useRef, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  UploadCloud, FileText, Search, Trash2, Pencil, Download, Eye,
  CheckCircle2, Clock, AlertCircle, X, RefreshCw,
} from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { documentsApi, type Document } from "@/lib/api";
import { toast } from "sonner";

export const Route = createFileRoute("/upload")({
  head: () => ({ meta: [{ title: "Upload — DocMind AI" }] }),
  component: UploadPage,
});

function StatusBadge({ status }: { status: Document["status"] }) {
  if (status === "indexed") {
    return (
      <span className="hidden items-center gap-1 rounded-full bg-success/15 px-2.5 py-0.5 text-xs font-medium text-success md:inline-flex">
        <CheckCircle2 className="h-3 w-3" /> Indexed
      </span>
    );
  }
  if (status === "processing") {
    return (
      <span className="hidden items-center gap-1 rounded-full bg-warning/15 px-2.5 py-0.5 text-xs font-medium text-warning md:inline-flex">
        <Clock className="h-3 w-3 animate-pulse" /> Processing
      </span>
    );
  }
  return (
    <span className="hidden items-center gap-1 rounded-full bg-destructive/15 px-2.5 py-0.5 text-xs font-medium text-destructive md:inline-flex">
      <AlertCircle className="h-3 w-3" /> Error
    </span>
  );
}

function PreviewModal({
  doc,
  onClose,
}: {
  doc: { document: Document; preview: string } | null;
  onClose: () => void;
}) {
  if (!doc) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80 backdrop-blur-sm p-4">
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="glass w-full max-w-3xl rounded-2xl p-6 shadow-elegant max-h-[80vh] flex flex-col"
      >
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="font-display font-semibold">{doc.document.name}</h2>
            <p className="text-xs text-muted-foreground mt-0.5">
              {doc.document.file_type} · {doc.document.size} · {doc.document.chunk_count} chunks
            </p>
          </div>
          <Button size="icon" variant="ghost" onClick={onClose}><X className="h-4 w-4" /></Button>
        </div>
        <div className="flex-1 overflow-y-auto rounded-xl border border-border/60 bg-secondary/20 p-4">
          <pre className="text-xs leading-relaxed whitespace-pre-wrap font-mono text-foreground/80">
            {doc.preview || "No preview available"}
          </pre>
        </div>
      </motion.div>
    </div>
  );
}

function RenameModal({
  doc,
  onClose,
  onSave,
}: {
  doc: Document | null;
  onClose: () => void;
  onSave: (name: string) => void;
}) {
  const [name, setName] = useState(doc?.name || "");
  useEffect(() => setName(doc?.name || ""), [doc]);
  if (!doc) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80 backdrop-blur-sm p-4">
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="glass w-full max-w-md rounded-2xl p-6 shadow-elegant"
      >
        <h2 className="font-display font-semibold mb-4">Rename Document</h2>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && onSave(name)}
          className="w-full rounded-xl border border-input bg-background px-4 py-2.5 text-sm outline-none focus:border-primary"
          autoFocus
        />
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button onClick={() => onSave(name)}>Save</Button>
        </div>
      </motion.div>
    </div>
  );
}

function UploadPage() {
  const [dragOver, setDragOver] = useState(false);
  const [query, setQuery] = useState("");
  const [docs, setDocs] = useState<Document[]>([]);
  const [uploading, setUploading] = useState(false);
  const [previewData, setPreviewData] = useState<{ document: Document; preview: string } | null>(null);
  const [renameDoc, setRenameDoc] = useState<Document | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const loadDocs = useCallback(async () => {
    try {
      const list = await documentsApi.list(query);
      setDocs(list);
    } catch {
      // Backend not connected yet — silent fail
    }
  }, [query]);

  useEffect(() => { loadDocs(); }, [loadDocs]);

  // Poll processing documents
  useEffect(() => {
    const hasProcessing = docs.some((d) => d.status === "processing");
    if (hasProcessing && !pollRef.current) {
      pollRef.current = setInterval(loadDocs, 3000);
    } else if (!hasProcessing && pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [docs, loadDocs]);

  const onFiles = async (files: FileList | null) => {
    if (!files?.length) return;
    const fileArr = Array.from(files);
    setUploading(true);
    try {
      const { results } = await documentsApi.upload(fileArr);
      const successes = results.filter((r) => r.status === "processing" || r.status === "indexed");
      const duplicates = results.filter((r) => r.status === "duplicate");
      const errors = results.filter((r) => r.status === "error");

      if (successes.length > 0) toast.success(`${successes.length} file(s) uploading and indexing...`);
      if (duplicates.length > 0) toast.warning(`${duplicates.length} duplicate(s) skipped`);
      if (errors.length > 0) toast.error(`${errors.length} file(s) failed to upload`);

      await loadDocs();
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Upload failed";
      toast.error(msg);
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const handleDelete = async (id: string, name: string) => {
    if (!confirm(`Delete "${name}"? This will remove it from the AI index.`)) return;
    try {
      await documentsApi.remove(id);
      setDocs((prev) => prev.filter((d) => d.id !== id));
      toast.success("Document deleted");
    } catch {
      toast.error("Failed to delete");
    }
  };

  const handleRename = async (name: string) => {
    if (!renameDoc || !name.trim()) return;
    try {
      await documentsApi.rename(renameDoc.id, name);
      setDocs((prev) => prev.map((d) => (d.id === renameDoc.id ? { ...d, name } : d)));
      toast.success("Renamed");
    } catch {
      toast.error("Rename failed");
    } finally {
      setRenameDoc(null);
    }
  };

  const handlePreview = async (id: string) => {
    try {
      const data = await documentsApi.preview(id);
      setPreviewData(data);
    } catch {
      toast.error("Preview unavailable");
    }
  };

  const filtered = docs.filter((d) => d.name.toLowerCase().includes(query.toLowerCase()));

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="font-display text-3xl font-bold tracking-tight">Documents</h1>
            <p className="mt-1 text-muted-foreground">
              PDF, DOCX, and TXT files up to 20 MB each.{" "}
              {docs.length > 0 && (
                <span className="text-primary">{docs.length} document{docs.length !== 1 ? "s" : ""} uploaded.</span>
              )}
            </p>
          </div>
          <Button onClick={loadDocs} variant="outline" size="sm" className="gap-2">
            <RefreshCw className="h-4 w-4" /> Refresh
          </Button>
        </div>

        {/* Drop Zone */}
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => { e.preventDefault(); setDragOver(false); onFiles(e.dataTransfer.files); }}
          className={`glass rounded-3xl border-2 border-dashed p-12 text-center transition-all ${
            dragOver ? "border-primary bg-primary/5" : uploading ? "border-warning" : "border-border"
          }`}
        >
          <div className={`mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-primary to-primary/60 shadow-glow ${uploading ? "animate-pulse" : ""}`}>
            <UploadCloud className="h-7 w-7 text-primary-foreground" />
          </div>
          <h2 className="mt-5 font-display text-xl font-semibold">
            {uploading ? "Uploading and indexing..." : "Drop files here, or click to browse"}
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">Multiple files supported · PDF · DOCX · TXT · Max 20 MB each</p>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept=".pdf,.docx,.txt"
            hidden
            onChange={(e) => onFiles(e.target.files)}
          />
          <Button
            onClick={() => inputRef.current?.click()}
            className="mt-5 shadow-glow"
            disabled={uploading}
          >
            {uploading ? "Uploading..." : "Choose files"}
          </Button>
        </motion.div>

        {/* Document list */}
        <div className="glass rounded-2xl p-6">
          <div className="mb-4 flex items-center gap-3">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search your documents..."
                className="h-10 w-full rounded-xl border border-input bg-background pl-10 pr-4 text-sm outline-none focus:border-primary"
              />
            </div>
          </div>

          <div className="divide-y divide-border">
            <AnimatePresence>
              {filtered.map((d) => (
                <motion.div
                  key={d.id}
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: 8 }}
                  className="flex items-center gap-4 py-3"
                >
                  <div className={`flex h-10 w-10 items-center justify-center rounded-xl text-primary ${
                    d.file_type === "PDF" ? "bg-red-500/10" :
                    d.file_type === "DOCX" ? "bg-blue-500/10" : "bg-green-500/10"
                  }`}>
                    <FileText className="h-5 w-5" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">{d.name}</p>
                    <p className="text-xs text-muted-foreground">
                      {d.file_type} · {d.size} ·{" "}
                      {d.chunk_count > 0 ? `${d.chunk_count} chunks · ` : ""}
                      {new Date(d.uploaded).toLocaleDateString()}
                    </p>
                  </div>
                  <StatusBadge status={d.status} />
                  <div className="flex items-center gap-1">
                    <Button size="icon" variant="ghost" aria-label="Preview" onClick={() => handlePreview(d.id)}>
                      <Eye className="h-4 w-4" />
                    </Button>
                    <Button size="icon" variant="ghost" aria-label="Rename" onClick={() => setRenameDoc(d)}>
                      <Pencil className="h-4 w-4" />
                    </Button>
                    <Button size="icon" variant="ghost" aria-label="Download" onClick={() => documentsApi.download(d.id)}>
                      <Download className="h-4 w-4" />
                    </Button>
                    <Button
                      size="icon" variant="ghost" aria-label="Delete"
                      className="text-destructive hover:text-destructive"
                      onClick={() => handleDelete(d.id, d.name)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
            {filtered.length === 0 && (
              <p className="py-8 text-center text-sm text-muted-foreground">
                {docs.length === 0
                  ? "No documents yet. Upload your first file above!"
                  : "No matching documents."}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Modals */}
      <PreviewModal doc={previewData} onClose={() => setPreviewData(null)} />
      <RenameModal doc={renameDoc} onClose={() => setRenameDoc(null)} onSave={handleRename} />
    </AppShell>
  );
}
