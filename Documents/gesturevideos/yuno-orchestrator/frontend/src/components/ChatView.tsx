import { useEffect, useMemo, useRef, useState } from "react";
import { Send, MessageSquare, Loader2, Bot as BotIcon } from "lucide-react";
import { api, Agent, Message } from "../lib/api";

/**
 * In-browser chat with any agent.
 *
 * This mirrors what the Telegram channel does on the backend:
 *   - we POST /api/agents/{id}/run with the user input
 *   - the orchestrator persists every step (user msg, agent reply, tool calls)
 *     to the messages table
 *   - we then GET /api/executions/{exec}/messages to render the trace
 *
 * That means: anything you say here also lands in the Live Monitor in real
 * time, and the message history survives a refresh.
 */
export default function ChatView() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [agentId, setAgentId] = useState<string>("");
  const [messages, setMessages] = useState<ChatRow[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scrollerRef = useRef<HTMLDivElement>(null);

  // Load agents on mount, default to first one with the "web" or "telegram" channel
  useEffect(() => {
    api.listAgents().then((list) => {
      setAgents(list);
      if (list.length && !agentId) {
        const preferred =
          list.find((a) => a.channels?.includes("telegram")) ??
          list.find((a) => a.channels?.includes("web")) ??
          list[0];
        setAgentId(preferred.id);
      }
    });
  }, []);

  // Auto-scroll on new messages
  useEffect(() => {
    if (scrollerRef.current) {
      scrollerRef.current.scrollTop = scrollerRef.current.scrollHeight;
    }
  }, [messages]);

  const currentAgent = useMemo(
    () => agents.find((a) => a.id === agentId),
    [agents, agentId]
  );

  // Switching agents wipes the local view (full history is on the backend
  // and visible in Live Monitor; this is just an interactive channel).
  useEffect(() => {
    setMessages([]);
    setError(null);
  }, [agentId]);

  async function send() {
    const text = input.trim();
    if (!text || !agentId || busy) return;

    setBusy(true);
    setError(null);
    setInput("");

    // Optimistic user bubble
    const userRow: ChatRow = {
      key: `u-${Date.now()}`,
      role: "user",
      sender: "you",
      content: text,
      ts: new Date().toISOString(),
    };
    setMessages((m) => [...m, userRow]);

    try {
      const exec = await api.runAgent(agentId, text);
      // Pull the full trace for this execution and surface assistant + tool steps
      const trace = await api.listMessages(exec.id);
      const newRows = traceToRows(trace);
      // Drop the user row we already optimistically rendered if it shows up again
      setMessages((m) => [
        ...m,
        ...newRows.filter((r) => !(r.role === "user" && r.content === text)),
      ]);
    } catch (e: any) {
      setError(e?.message ?? String(e));
    } finally {
      setBusy(false);
    }
  }

  function onKey(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  }

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <header className="px-6 py-4 border-b border-ink-800 flex items-center gap-4">
        <div>
          <h1 className="font-display text-xl font-bold">Chat</h1>
          <p className="text-xs text-ink-500 font-mono uppercase tracking-wider">
            talk to any agent · same runtime as Telegram
          </p>
        </div>
        <div className="ml-auto flex items-center gap-2">
          <label className="text-xs text-ink-400 font-mono uppercase tracking-wider">
            agent
          </label>
          <select
            value={agentId}
            onChange={(e) => setAgentId(e.target.value)}
            className="bg-ink-900 border border-ink-800 rounded-md px-3 py-1.5 text-sm focus:outline-none focus:border-accent"
          >
            {agents.length === 0 && <option value="">— no agents —</option>}
            {agents.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name} · {a.role}
              </option>
            ))}
          </select>
        </div>
      </header>

      {/* Messages */}
      <div ref={scrollerRef} className="flex-1 overflow-y-auto px-6 py-6">
        {messages.length === 0 ? (
          <EmptyHint agent={currentAgent} />
        ) : (
          <div className="max-w-3xl mx-auto space-y-4">
            {messages.map((m) => (
              <Bubble key={m.key} row={m} agentName={currentAgent?.name ?? "agent"} />
            ))}
            {busy && (
              <div className="flex items-center gap-2 text-ink-400 text-sm pl-2">
                <Loader2 size={14} className="animate-spin" />
                <span className="font-mono">{currentAgent?.name ?? "agent"} is thinking…</span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Composer */}
      <div className="border-t border-ink-800 px-6 py-4">
        <div className="max-w-3xl mx-auto">
          {error && (
            <div className="mb-2 text-xs text-rose-400 font-mono">error: {error}</div>
          )}
          <div className="flex items-end gap-2">
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKey}
              rows={2}
              placeholder={
                currentAgent
                  ? `Message ${currentAgent.name}…  (Enter to send, Shift+Enter for newline)`
                  : "Pick an agent first"
              }
              className="flex-1 bg-ink-900 border border-ink-800 rounded-md px-3 py-2 text-sm resize-none focus:outline-none focus:border-accent font-sans"
              disabled={!agentId || busy}
            />
            <button
              onClick={send}
              disabled={!agentId || busy || !input.trim()}
              className="bg-accent text-ink-950 px-4 py-2.5 rounded-md font-medium text-sm flex items-center gap-1.5 hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed transition-opacity"
            >
              <Send size={14} />
              Send
            </button>
          </div>
          <div className="text-[10px] text-ink-500 mt-2 font-mono uppercase tracking-wider">
            this conversation is persisted · open Live Monitor to watch tool calls in real time
          </div>
        </div>
      </div>
    </div>
  );
}

/* ───── helpers ─────────────────────────────────────────────────────── */

type ChatRow = {
  key: string;
  role: "user" | "assistant" | "tool" | "system";
  sender: string;
  content: string;
  ts: string;
};

function traceToRows(trace: Message[]): ChatRow[] {
  // Server returns ordered messages for the execution. We surface user +
  // assistant turns prominently, and tool steps as compact lines.
  return trace.map((m, i) => ({
    key: `${m.id ?? i}`,
    role: (m.role as ChatRow["role"]) ?? "assistant",
    sender: m.sender ?? m.role ?? "agent",
    content: m.content ?? "",
    ts: m.created_at,
  }));
}

function Bubble({ row, agentName }: { row: ChatRow; agentName: string }) {
  if (row.role === "tool") {
    return (
      <div className="font-mono text-[11px] text-ink-500 pl-2 border-l-2 border-ink-800 py-1">
        <span className="text-accent">→ tool</span> {row.sender} · {truncate(row.content, 200)}
      </div>
    );
  }
  if (row.role === "system") {
    return (
      <div className="font-mono text-[11px] text-ink-500 italic pl-2">
        {truncate(row.content, 200)}
      </div>
    );
  }
  const isUser = row.role === "user";
  return (
    <div className={`flex gap-3 ${isUser ? "flex-row-reverse" : ""}`}>
      <div
        className={`w-7 h-7 rounded-full flex-shrink-0 flex items-center justify-center text-[10px] font-mono ${
          isUser ? "bg-accent text-ink-950" : "bg-ink-800 text-accent"
        }`}
      >
        {isUser ? "you" : <BotIcon size={14} />}
      </div>
      <div
        className={`max-w-[75%] rounded-lg px-3.5 py-2.5 text-sm ${
          isUser ? "bg-accent text-ink-950" : "bg-ink-900 border border-ink-800"
        }`}
      >
        {!isUser && (
          <div className="text-[10px] font-mono uppercase tracking-wider text-ink-500 mb-1">
            {agentName}
          </div>
        )}
        <div className="whitespace-pre-wrap leading-relaxed">{row.content}</div>
      </div>
    </div>
  );
}

function EmptyHint({ agent }: { agent: Agent | undefined }) {
  return (
    <div className="h-full flex flex-col items-center justify-center text-center max-w-md mx-auto">
      <div className="w-12 h-12 rounded-full bg-ink-900 border border-ink-800 flex items-center justify-center mb-4">
        <MessageSquare size={20} className="text-accent" />
      </div>
      <h2 className="font-display text-lg font-semibold mb-1">
        {agent ? `Talk to ${agent.name}` : "No agents yet"}
      </h2>
      <p className="text-sm text-ink-400 mb-6">
        {agent ? agent.description || agent.role : "Create one in the Agents tab to get started."}
      </p>
      {agent && (
        <div className="text-xs text-ink-500 font-mono space-y-1">
          <div>model: {agent.model}</div>
          <div>tools: {agent.tools.length ? agent.tools.join(", ") : "— none —"}</div>
          <div>channels: {agent.channels.join(", ") || "— none —"}</div>
        </div>
      )}
    </div>
  );
}

function truncate(s: string, n: number) {
  return s.length > n ? s.slice(0, n) + "…" : s;
}
