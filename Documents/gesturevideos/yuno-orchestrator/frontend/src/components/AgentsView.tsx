import { useEffect, useMemo, useState } from "react";
import { Plus, Save, Trash2, Play, Bot, X } from "lucide-react";
import { api, Agent, ToolInfo } from "../lib/api";

const BLANK: Partial<Agent> = {
  name: "",
  role: "",
  description: "",
  system_prompt: "You are a helpful assistant.",
  model: "gpt-4o-mini",
  temperature: 0.7,
  tools: [],
  schedule: null,
  channels: ["web"],
  memory_config: { window: 10, summarize_after: 20, long_term: false },
  guardrails: { max_tokens: 2000, max_iters: 8, banned_topics: [], allowed_topics: [] },
  interaction_rules: {
    tone: "professional",
    verbosity: "concise",
    ask_clarifying_questions: true,
    delegate_unknown_tasks: true,
  },
};

export default function AgentsView() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [tools, setTools] = useState<ToolInfo[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [draft, setDraft] = useState<Partial<Agent>>(BLANK);
  const [busy, setBusy] = useState(false);
  const [runOutput, setRunOutput] = useState<string>("");
  const [runInput, setRunInput] = useState<string>("");

  const refresh = async () => {
    const [a, t] = await Promise.all([api.listAgents(), api.listTools()]);
    setAgents(a);
    setTools(t);
  };

  useEffect(() => {
    refresh();
  }, []);

  const isNew = selected === "__new__";
  const current = useMemo(
    () => (isNew ? draft : agents.find((a) => a.id === selected) ?? null),
    [selected, agents, draft, isNew]
  );

  useEffect(() => {
    if (isNew) setDraft(BLANK);
    else if (current) setDraft(current);
  }, [selected, current?.id]);

  async function save() {
    if (!draft.name || !draft.role || !draft.system_prompt) return;
    setBusy(true);
    try {
      if (isNew) {
        const created = await api.createAgent(draft);
        await refresh();
        setSelected(created.id);
      } else if (current && "id" in current) {
        await api.updateAgent(current.id as string, draft);
        await refresh();
      }
    } catch (e: any) {
      alert("Save failed: " + e.message);
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    if (!confirm("Delete this agent?")) return;
    await api.deleteAgent(id);
    setSelected(null);
    refresh();
  }

  async function runAgent() {
    if (!current || isNew || !runInput.trim()) return;
    setBusy(true);
    setRunOutput("Running…");
    try {
      const exec = await api.runAgent(current.id as string, runInput);
      setRunOutput(
        exec.status === "failed"
          ? `❌ ${exec.error}`
          : exec.output || "(no output)"
      );
    } catch (e: any) {
      setRunOutput("Error: " + e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="h-full flex">
      {/* List */}
      <div className="w-80 border-r border-ink-800 bg-ink-900/40 flex flex-col">
        <div className="p-4 border-b border-ink-800 flex items-center justify-between">
          <h2 className="font-display font-semibold text-lg">Agents</h2>
          <button
            onClick={() => setSelected("__new__")}
            className="flex items-center gap-1 text-xs px-2.5 py-1.5 rounded bg-accent text-ink-950 hover:opacity-90 font-medium"
          >
            <Plus size={14} /> New
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {agents.map((a) => (
            <button
              key={a.id}
              onClick={() => setSelected(a.id)}
              className={`w-full text-left px-3 py-2.5 rounded transition-colors ${
                selected === a.id ? "bg-ink-800" : "hover:bg-ink-800/50"
              }`}
            >
              <div className="flex items-center gap-2">
                <Bot size={14} className="text-accent" />
                <span className="font-medium text-sm">{a.name}</span>
              </div>
              <div className="text-xs text-ink-400 mt-0.5 ml-6">{a.role}</div>
              <div className="flex flex-wrap gap-1 mt-1.5 ml-6">
                {(a.channels || []).map((c) => (
                  <span
                    key={c}
                    className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-ink-700 text-ink-300"
                  >
                    {c}
                  </span>
                ))}
              </div>
            </button>
          ))}
          {agents.length === 0 && (
            <div className="text-center text-ink-500 text-sm py-12">
              No agents yet — create one →
            </div>
          )}
        </div>
      </div>

      {/* Editor */}
      <div className="flex-1 overflow-y-auto">
        {!current && (
          <div className="h-full flex items-center justify-center text-ink-500">
            Select an agent or click New
          </div>
        )}
        {current && (
          <div className="max-w-3xl mx-auto p-8 space-y-6">
            <div className="flex items-center justify-between">
              <h1 className="font-display text-2xl font-semibold">
                {isNew ? "New Agent" : (current as Agent).name}
              </h1>
              <div className="flex gap-2">
                {!isNew && (
                  <button
                    onClick={() => remove((current as Agent).id)}
                    className="px-3 py-2 rounded text-sm border border-ink-700 text-ink-300 hover:bg-ink-800 flex items-center gap-1.5"
                  >
                    <Trash2 size={14} /> Delete
                  </button>
                )}
                <button
                  onClick={save}
                  disabled={busy}
                  className="px-3 py-2 rounded text-sm bg-accent text-ink-950 font-medium flex items-center gap-1.5 disabled:opacity-50"
                >
                  <Save size={14} /> Save
                </button>
              </div>
            </div>

            <Section title="Identity">
              <Field label="Name">
                <input
                  className="input"
                  value={draft.name || ""}
                  onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                />
              </Field>
              <Field label="Role">
                <input
                  className="input"
                  value={draft.role || ""}
                  onChange={(e) => setDraft({ ...draft, role: e.target.value })}
                />
              </Field>
              <Field label="Description">
                <input
                  className="input"
                  value={draft.description || ""}
                  onChange={(e) => setDraft({ ...draft, description: e.target.value })}
                />
              </Field>
            </Section>

            <Section title="Behaviour">
              <Field label="System prompt">
                <textarea
                  className="input min-h-[140px] font-mono text-xs"
                  value={draft.system_prompt || ""}
                  onChange={(e) => setDraft({ ...draft, system_prompt: e.target.value })}
                />
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Model">
                  <select
                    className="input"
                    value={draft.model || "gpt-4o-mini"}
                    onChange={(e) => setDraft({ ...draft, model: e.target.value })}
                  >
                    <option value="gpt-4o-mini">gpt-4o-mini</option>
                    <option value="gpt-4o">gpt-4o</option>
                    <option value="gpt-4.1-mini">gpt-4.1-mini</option>
                    <option value="claude-3-5-haiku-latest">claude-3-5-haiku</option>
                    <option value="claude-3-5-sonnet-latest">claude-3-5-sonnet</option>
                  </select>
                </Field>
                <Field label={`Temperature (${draft.temperature ?? 0.7})`}>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.1}
                    value={draft.temperature ?? 0.7}
                    onChange={(e) =>
                      setDraft({ ...draft, temperature: parseFloat(e.target.value) })
                    }
                  />
                </Field>
              </div>
            </Section>

            <Section title="Tools">
              <div className="grid grid-cols-2 gap-2">
                {tools.map((t) => {
                  const checked = (draft.tools || []).includes(t.name);
                  return (
                    <label
                      key={t.name}
                      className="flex items-start gap-2 p-2.5 rounded border border-ink-700 hover:border-ink-600 cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) => {
                          const next = new Set(draft.tools || []);
                          e.target.checked ? next.add(t.name) : next.delete(t.name);
                          setDraft({ ...draft, tools: Array.from(next) });
                        }}
                      />
                      <div>
                        <div className="font-mono text-xs text-accent">{t.name}</div>
                        <div className="text-xs text-ink-400 mt-0.5">{t.description}</div>
                      </div>
                    </label>
                  );
                })}
              </div>
            </Section>

            <Section title="Operations">
              <Field label="Schedule (cron, optional)">
                <input
                  className="input"
                  placeholder="0 9 * * *  (daily at 09:00 UTC)"
                  value={draft.schedule || ""}
                  onChange={(e) => setDraft({ ...draft, schedule: e.target.value || null })}
                />
              </Field>
              <Field label="Channels">
                <div className="flex gap-3">
                  {["web", "telegram"].map((ch) => (
                    <label key={ch} className="flex items-center gap-2 text-sm">
                      <input
                        type="checkbox"
                        checked={(draft.channels || []).includes(ch)}
                        onChange={(e) => {
                          const next = new Set(draft.channels || []);
                          e.target.checked ? next.add(ch) : next.delete(ch);
                          setDraft({ ...draft, channels: Array.from(next) });
                        }}
                      />
                      <span className="capitalize">{ch}</span>
                    </label>
                  ))}
                </div>
              </Field>
            </Section>

            <Section title="Memory & Guardrails">
              <div className="grid grid-cols-2 gap-3">
                <Field label="Memory window (turns)">
                  <input
                    type="number"
                    className="input"
                    value={(draft.memory_config as any)?.window ?? 10}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        memory_config: {
                          ...draft.memory_config,
                          window: parseInt(e.target.value),
                        },
                      })
                    }
                  />
                </Field>
                <Field label="Max tool iterations">
                  <input
                    type="number"
                    className="input"
                    value={(draft.guardrails as any)?.max_iters ?? 8}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        guardrails: {
                          ...draft.guardrails,
                          max_iters: parseInt(e.target.value),
                        },
                      })
                    }
                  />
                </Field>
              </div>
              <Field label="Banned topics (comma-separated)">
                <input
                  className="input"
                  value={((draft.guardrails as any)?.banned_topics || []).join(", ")}
                  onChange={(e) =>
                    setDraft({
                      ...draft,
                      guardrails: {
                        ...draft.guardrails,
                        banned_topics: e.target.value
                          .split(",")
                          .map((s) => s.trim())
                          .filter(Boolean),
                      },
                    })
                  }
                />
              </Field>
            </Section>

            {!isNew && (
              <Section title="Test run">
                <Field label="Input">
                  <textarea
                    className="input"
                    placeholder="Ask your agent something…"
                    value={runInput}
                    onChange={(e) => setRunInput(e.target.value)}
                  />
                </Field>
                <button
                  onClick={runAgent}
                  disabled={busy}
                  className="px-3 py-2 rounded text-sm bg-ink-800 border border-ink-700 hover:bg-ink-700 flex items-center gap-1.5 disabled:opacity-50"
                >
                  <Play size={14} /> Run
                </button>
                {runOutput && (
                  <pre className="mt-3 p-3 rounded bg-ink-900 border border-ink-800 text-xs whitespace-pre-wrap font-mono">
                    {runOutput}
                  </pre>
                )}
              </Section>
            )}
          </div>
        )}
      </div>

      <style>{`
        .input {
          width: 100%;
          background: #1a1a1f;
          border: 1px solid #2a2a32;
          color: #f0f0f4;
          padding: 0.5rem 0.75rem;
          border-radius: 0.375rem;
          font-size: 0.875rem;
        }
        .input:focus { outline: none; border-color: #d4ff3a; }
      `}</style>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="space-y-3">
      <div className="font-mono text-[10px] uppercase tracking-widest text-ink-400">
        {title}
      </div>
      <div className="space-y-3 pl-3 border-l border-ink-800">{children}</div>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1.5">
      <div className="text-xs text-ink-300">{label}</div>
      {children}
    </div>
  );
}
