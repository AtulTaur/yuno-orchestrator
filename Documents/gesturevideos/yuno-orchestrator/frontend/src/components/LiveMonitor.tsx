import { useEffect, useRef, useState } from "react";
import { Activity, DollarSign, Zap } from "lucide-react";
import { api, Execution, openLiveSocket } from "../lib/api";

type Event = Record<string, any> & { type: string; ts?: string; execution_id?: string };

export default function LiveMonitor() {
  const [events, setEvents] = useState<Event[]>([]);
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const logRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const ws = openLiveSocket();
    wsRef.current = ws;
    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onmessage = (e) => {
      try {
        const event = JSON.parse(e.data);
        if (event.type === "ping") return;
        setEvents((prev) => [...prev.slice(-499), event]);
      } catch {}
    };
    return () => ws.close();
  }, []);

  useEffect(() => {
    api.listExecutions().then(setExecutions);
    const i = setInterval(() => api.listExecutions().then(setExecutions), 4000);
    return () => clearInterval(i);
  }, []);

  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [events]);

  const totalCost = executions.reduce((s, e) => s + (e.estimated_cost_usd || 0), 0);
  const totalTokens = executions.reduce(
    (s, e) => s + e.prompt_tokens + e.completion_tokens,
    0
  );

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="px-6 py-4 border-b border-ink-800 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <h2 className="font-display font-semibold text-xl">Live Monitor</h2>
          <span className="flex items-center gap-1.5 text-xs">
            <span
              className={`w-2 h-2 rounded-full ${
                connected ? "bg-accent live-dot" : "bg-ink-500"
              }`}
            />
            <span className="font-mono uppercase tracking-wider text-ink-400">
              {connected ? "live" : "disconnected"}
            </span>
          </span>
        </div>
        <button
          onClick={() => setEvents([])}
          className="text-xs text-ink-400 hover:text-ink-200"
        >
          clear log
        </button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-3 border-b border-ink-800">
        <Stat
          label="Executions"
          value={executions.length.toString()}
          icon={<Activity size={14} />}
        />
        <Stat
          label="Total tokens"
          value={totalTokens.toLocaleString()}
          icon={<Zap size={14} />}
        />
        <Stat
          label="Estimated cost"
          value={`$${totalCost.toFixed(4)}`}
          icon={<DollarSign size={14} />}
        />
      </div>

      {/* Body */}
      <div className="flex-1 grid grid-cols-2 overflow-hidden">
        {/* Event stream */}
        <div className="flex flex-col border-r border-ink-800 overflow-hidden">
          <div className="px-4 py-2 border-b border-ink-800 font-mono text-[10px] uppercase tracking-widest text-ink-400">
            Event stream
          </div>
          <div ref={logRef} className="flex-1 overflow-y-auto p-3 space-y-1.5 font-mono text-xs">
            {events.length === 0 && (
              <div className="text-ink-500 italic">
                No events yet — run an agent or workflow.
              </div>
            )}
            {events.map((e, i) => (
              <EventLine key={i} event={e} />
            ))}
          </div>
        </div>

        {/* Recent executions */}
        <div className="flex flex-col overflow-hidden">
          <div className="px-4 py-2 border-b border-ink-800 font-mono text-[10px] uppercase tracking-widest text-ink-400">
            Recent executions
          </div>
          <div className="flex-1 overflow-y-auto">
            {executions.map((ex) => (
              <ExecutionRow key={ex.id} ex={ex} />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function Stat(props: { label: string; value: string; icon: React.ReactNode }) {
  return (
    <div className="px-6 py-4 border-r border-ink-800 last:border-r-0 flex items-center gap-3">
      <span className="text-accent">{props.icon}</span>
      <div>
        <div className="font-mono text-[10px] uppercase tracking-widest text-ink-400">
          {props.label}
        </div>
        <div className="font-display text-xl font-semibold tabular">{props.value}</div>
      </div>
    </div>
  );
}

function EventLine({ event }: { event: Event }) {
  const time = event.ts ? new Date(event.ts).toLocaleTimeString() : "";
  const colour: Record<string, string> = {
    "execution.started": "text-blue-300",
    "execution.completed": "text-accent",
    "execution.failed": "text-red-300",
    "workflow.started": "text-blue-300",
    "workflow.completed": "text-accent",
    "workflow.failed": "text-red-300",
    "agent.message": "text-ink-100",
    "tool.call": "text-yellow-300",
    "tool.result": "text-ink-300",
    "node.entered": "text-purple-300",
  };
  const cls = colour[event.type] || "text-ink-300";

  let body = "";
  if (event.type === "agent.message") body = `${event.agent}: ${event.content}`;
  else if (event.type === "tool.call")
    body = `${event.agent} → ${event.tool}(${JSON.stringify(event.args)})`;
  else if (event.type === "tool.result") body = `${event.tool} → ${event.content}`;
  else if (event.type === "node.entered") body = `entered: ${event.agent} (${event.node})`;
  else if (event.type === "execution.completed" || event.type === "workflow.completed")
    body = `done · ${event.tokens?.prompt}+${event.tokens?.completion} tok · $${(event.cost_usd || 0).toFixed(4)}`;
  else if (event.type === "execution.failed" || event.type === "workflow.failed")
    body = `error: ${event.error}`;
  else body = JSON.stringify(event).slice(0, 200);

  return (
    <div className="flex gap-2">
      <span className="text-ink-500 shrink-0">{time}</span>
      <span className={`${cls} shrink-0 w-32`}>{event.type}</span>
      <span className="text-ink-300 break-words">{body}</span>
    </div>
  );
}

function ExecutionRow({ ex }: { ex: Execution }) {
  const statusColor: Record<string, string> = {
    running: "bg-blue-400",
    completed: "bg-accent",
    failed: "bg-red-400",
  };
  return (
    <div className="px-4 py-3 border-b border-ink-800 hover:bg-ink-800/30">
      <div className="flex items-center justify-between mb-1">
        <div className="flex items-center gap-2">
          <span className={`w-1.5 h-1.5 rounded-full ${statusColor[ex.status] || "bg-ink-500"}`} />
          <span className="text-xs font-mono uppercase tracking-wider text-ink-400">
            {ex.trigger}
          </span>
          <span className="text-xs text-ink-500">·</span>
          <span className="text-xs text-ink-400">{ex.status}</span>
        </div>
        <span className="text-[10px] text-ink-500 tabular">
          {new Date(ex.started_at).toLocaleTimeString()}
        </span>
      </div>
      <div className="text-sm text-ink-200 line-clamp-1">{ex.input}</div>
      {ex.output && (
        <div className="text-xs text-ink-400 line-clamp-2 mt-1">{ex.output}</div>
      )}
      <div className="flex gap-3 mt-2 text-[10px] font-mono text-ink-500">
        <span>{ex.prompt_tokens + ex.completion_tokens} tok</span>
        <span>${ex.estimated_cost_usd.toFixed(4)}</span>
      </div>
    </div>
  );
}
