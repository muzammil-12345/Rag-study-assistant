"use client";

import { AnimatePresence, motion } from "framer-motion";
import { BookOpen, Copy, FileText, Menu, RotateCcw, Send, Trash2, Upload, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const SUGGESTIONS = ["Summarize the main ideas", "What are the key terms?", "Explain the hardest concept simply"];

const TOOLS: Record<string, string> = { "Make a summary": "summary", "Generate MCQs": "mcqs", "Create flashcards": "flashcards" };

type Doc = { id: string; name: string; size: number; chunks: number };
type Source = { page: number; text: string };
type Message = { role: "user" | "assistant"; text: string; sources?: Source[] };

function sessionId() {
  let id = localStorage.getItem("safha-session");
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem("safha-session", id);
  }
  return id;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = { ...init?.headers, "X-Session-Id": sessionId() };
  const response = await fetch(API + path, { ...init, headers }).catch(() => {
    throw new Error("Cannot reach the server. It may be waking up, try again in a minute.");
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed.");
  return data as T;
}

function citedPages(message: Message) {
  const found = [...new Set(message.sources?.map((s) => s.page))].sort((a, b) => a - b);
  const cited = new Set(
    [...message.text.matchAll(/pages?\s*(\d+(?:\s*(?:,|and|&)\s*\d+)*)/gi)].flatMap((m) => m[1].match(/\d+/g)!.map(Number)),
  );
  return found.filter((page) => cited.has(page));
}

function Logo() {
  return (
    <svg viewBox="40 40 176 176" className="h-8 w-8" aria-hidden>
      <path d="M52 66L104 46V190L52 210Z" fill="#b79cff" />
      <path d="M104 46L152 66V210L104 190Z" fill="#4f2ee0" />
      <path d="M152 66L204 46V190L152 210Z" fill="#8b6cf6" />
    </svg>
  );
}

export default function Home() {
  const [docs, setDocs] = useState<Doc[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [chats, setChats] = useState<Record<string, Message[]>>({});
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [toast, setToast] = useState("");
  const [menu, setMenu] = useState(false);
  const [search, setSearch] = useState("");
  const [panel, setPanel] = useState<{ sources: Source[]; page: number } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const endRef = useRef<HTMLDivElement>(null);

  const active = docs.find((d) => d.id === activeId);
  const unit = !active || active.name.toLowerCase().endsWith(".pdf") ? "Page" : "Section";
  const messages = activeId ? (chats[activeId] ?? []) : [];
  const fail = (error: unknown) => setToast(error instanceof Error ? error.message : "Something went wrong.");

  useEffect(() => {
    try {
      setChats(JSON.parse(localStorage.getItem("safha-chats") ?? "{}"));
    } catch {}
    request<Doc[]>("/documents").then(setDocs).catch(fail);
  }, []);

  useEffect(() => {
    if (Object.keys(chats).length) localStorage.setItem("safha-chats", JSON.stringify(chats));
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chats, busy]);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(""), 3500);
    return () => clearTimeout(timer);
  }, [toast]);

  function open(id: string) {
    setActiveId(id);
    setPanel(null);
    setMenu(false);
  }

  async function upload(file?: File) {
    if (!file || uploading) return;
    setUploading(true);
    const body = new FormData();
    body.append("file", file);
    try {
      const doc = await request<Doc>("/documents", { method: "POST", body });
      setDocs((list) => [doc, ...list]);
      open(doc.id);
      setToast("Document is ready.");
    } catch (error) {
      fail(error);
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function remove(id: string) {
    try {
      await request(`/documents/${id}`, { method: "DELETE" });
      setDocs((list) => list.filter((d) => d.id !== id));
      setChats((all) => ({ ...all, [id]: [] }));
      if (id === activeId) {
        setActiveId(null);
        setPanel(null);
      }
    } catch (error) {
      fail(error);
    }
  }

  async function ask(question: string, history = messages) {
    const id = activeId;
    if (!id) return setToast("Upload or select a document first.");
    if (!question.trim() || busy) return;
    setInput("");
    setBusy(id);
    const next: Message[] = [...history, { role: "user", text: question }];
    setChats((all) => ({ ...all, [id]: next }));
    try {
      const data = await request<{ answer: string; sources: Source[] }>(TOOLS[question] ? "/study" : "/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ document_id: id, question, tool: TOOLS[question] }),
      });
      setChats((all) => ({ ...all, [id]: [...next, { role: "assistant", text: data.answer, sources: data.sources }] }));
    } catch (error) {
      setChats((all) => ({ ...all, [id]: history }));
      if (!TOOLS[question]) setInput(question);
      fail(error);
    } finally {
      setBusy(null);
    }
  }

  const iconButton = "rounded-lg p-1.5 text-zinc-400 transition hover:bg-white/10 hover:text-white";

  return (
    <main
      className="flex h-dvh bg-[#0b0b10] font-sans text-zinc-100"
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => {
        e.preventDefault();
        upload(e.dataTransfer.files[0]);
      }}
    >
      <input ref={fileRef} type="file" accept=".pdf,.docx,.txt" hidden onChange={(e) => upload(e.target.files?.[0])} />

      <aside className={`${menu ? "flex" : "hidden"} fixed inset-y-0 left-0 z-20 w-72 flex-col border-r border-white/10 bg-[#111118] p-4 md:static md:flex`}>
        <div className="mb-5 flex items-center gap-2 text-xl font-bold">
          <Logo /> Safha <span className="text-violet-400">AI</span>
          <button className={`${iconButton} ml-auto md:hidden`} onClick={() => setMenu(false)} aria-label="Close menu">
            <X size={18} />
          </button>
        </div>
        <button onClick={() => fileRef.current?.click()} disabled={uploading} className="flex items-center justify-center gap-2 rounded-xl bg-violet-600 py-2.5 font-medium transition hover:bg-violet-500 disabled:opacity-60">
          <Upload size={16} /> {uploading ? "Processing..." : "Upload file"}
        </button>
        <p className="mb-2 mt-6 text-xs uppercase tracking-wider text-zinc-500">My documents</p>
        <div className="flex-1 space-y-1 overflow-y-auto">
          {uploading && <div className="h-12 animate-pulse rounded-lg bg-white/5" />}
          {docs.length > 0 && (
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search documents" aria-label="Search documents" className="mb-2 w-full rounded-lg border border-white/10 bg-transparent px-3 py-1.5 text-sm outline-none focus:border-violet-500" />
          )}
          {docs.filter((d) => d.name.toLowerCase().includes(search.toLowerCase())).map((doc) => (
            <div key={doc.id} className={`flex items-center gap-2 rounded-lg border px-2 py-2 ${doc.id === activeId ? "border-violet-500/50 bg-violet-500/10" : "border-transparent hover:bg-white/5"}`}>
              <button onClick={() => open(doc.id)} className="flex min-w-0 flex-1 items-center gap-2 text-left">
                <FileText size={16} className="shrink-0 text-violet-400" />
                <span className="min-w-0">
                  <span className="block truncate text-sm">{doc.name}</span>
                  <span className="block text-xs text-zinc-500">{(doc.size / 1024).toFixed(0)} KB, ready</span>
                </span>
              </button>
              <button onClick={() => remove(doc.id)} className={iconButton} aria-label={`Delete ${doc.name}`}>
                <Trash2 size={14} />
              </button>
            </div>
          ))}
        </div>
        {active && (
          <button onClick={() => setChats((all) => ({ ...all, [active.id]: [] }))} className="rounded-lg border border-white/10 py-2 text-sm hover:bg-white/5">
            New chat
          </button>
        )}
      </aside>

      <section className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-white/10 px-4 py-3">
          <button className={`${iconButton} md:hidden`} onClick={() => setMenu(true)} aria-label="Open menu">
            <Menu size={20} />
          </button>
          <p className="truncate text-sm text-zinc-400">{active?.name ?? "No document selected"}</p>
        </header>

        <div className="flex-1 overflow-y-auto px-4 py-6">
          <div className="mx-auto max-w-2xl space-y-6">
            {messages.length === 0 && (
              <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="pt-16 text-center">
                <BookOpen className="mx-auto mb-4 text-violet-400" size={40} />
                <h1 className="text-3xl font-semibold">Your Personal AI Study Companion</h1>
                <p className="mt-3 text-zinc-400">Upload your study materials. Ask questions. Understand concepts. Learn smarter.</p>
                <div className="mt-8 flex flex-wrap justify-center gap-2">
                  {active ? (
                    SUGGESTIONS.map((s) => (
                      <button key={s} onClick={() => ask(s)} className="rounded-full border border-white/10 px-4 py-2 text-sm hover:border-violet-500">{s}</button>
                    ))
                  ) : (
                    <button onClick={() => fileRef.current?.click()} className="rounded-xl border border-dashed border-white/20 px-8 py-5 text-sm text-zinc-300 hover:border-violet-500">
                      Drop a PDF, DOCX or TXT here, or click to upload
                    </button>
                  )}
                </div>
              </motion.div>
            )}

            {messages.map((m, i) =>
              m.role === "user" ? (
                <div key={i} className="ml-auto w-fit max-w-[85%] rounded-2xl bg-violet-600 px-4 py-2.5">{m.text}</div>
              ) : (
                <motion.div key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
                  <div className="space-y-3 leading-7 [&_code]:rounded [&_code]:bg-white/10 [&_code]:px-1 [&_ol]:list-decimal [&_ol]:pl-5 [&_pre]:overflow-x-auto [&_pre]:rounded-lg [&_pre]:bg-black [&_pre]:p-3 [&_ul]:list-disc [&_ul]:pl-5">
                    <ReactMarkdown>{unit === "Page" ? m.text : m.text.replace(/\bpage(s?)\b/gi, "section$1")}</ReactMarkdown>
                  </div>
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    {citedPages(m).map((page) => (
                      <button key={page} onClick={() => setPanel({ sources: m.sources!, page })} className="rounded-full border border-violet-500/40 px-3 py-0.5 text-xs text-violet-300 hover:bg-violet-500/20">
                        {unit} {page}
                      </button>
                    ))}
                    <button className={iconButton} aria-label="Copy answer" onClick={() => navigator.clipboard.writeText(m.text).then(() => setToast("Copied."))}>
                      <Copy size={14} />
                    </button>
                    {i === messages.length - 1 && (
                      <button className={iconButton} aria-label="Regenerate answer" onClick={() => ask(messages[i - 1].text, messages.slice(0, -2))}>
                        <RotateCcw size={14} />
                      </button>
                    )}
                  </div>
                </motion.div>
              ),
            )}
            {busy === activeId && busy && (
              <div className="space-y-2">
                <div className="h-4 w-3/4 animate-pulse rounded bg-white/10" />
                <div className="h-4 w-1/2 animate-pulse rounded bg-white/10" />
              </div>
            )}
            <div ref={endRef} />
          </div>
        </div>

        {active && (
          <div className="mx-auto mb-2 flex w-[calc(100%-2rem)] max-w-2xl flex-wrap gap-2">
            {Object.keys(TOOLS).map((label) => (
              <button key={label} disabled={!!busy} onClick={() => ask(label)} className="rounded-full border border-white/10 px-3 py-1 text-xs text-zinc-300 hover:border-violet-500 disabled:opacity-40">
                {label}
              </button>
            ))}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(input);
          }}
          className="mx-auto mb-4 flex w-[calc(100%-2rem)] max-w-2xl gap-2 rounded-2xl border border-white/10 bg-[#16161f] p-2 focus-within:border-violet-500"
        >
          <input value={input} onChange={(e) => setInput(e.target.value)} maxLength={1000} placeholder="Ask about your notes..." className="min-w-0 flex-1 bg-transparent px-2 outline-none" />
          <button disabled={!input.trim() || !!busy} className="rounded-xl bg-violet-600 p-2.5 disabled:opacity-40" aria-label="Send">
            <Send size={16} />
          </button>
        </form>
      </section>

      {panel && (
        <aside className="fixed inset-y-0 right-0 z-30 w-80 max-w-[90%] overflow-y-auto border-l border-white/10 bg-[#111118] p-4 lg:static">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-semibold">Sources</h2>
            <button className={iconButton} onClick={() => setPanel(null)} aria-label="Close sources">
              <X size={18} />
            </button>
          </div>
          {panel.sources.map((s, i) => (
            <div key={i} className={`mb-3 rounded-xl border p-3 ${s.page === panel.page ? "border-violet-500 bg-violet-500/10" : "border-white/10"}`}>
              <p className="mb-1 text-xs font-medium text-violet-300">{unit} {s.page}</p>
              <p className="text-sm text-zinc-300">{s.text}</p>
            </div>
          ))}
        </aside>
      )}

      <AnimatePresence>
        {toast && (
          <motion.div role="status" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="fixed bottom-24 right-4 z-40 max-w-xs rounded-xl border border-white/10 bg-[#1c1c27] px-4 py-3 text-sm shadow-xl">
            {toast}
          </motion.div>
        )}
      </AnimatePresence>
    </main>
  );
}
