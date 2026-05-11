import { useCallback, useEffect, useMemo, useState } from "react";
import ReactFlow, {
  Background,
  Controls,
  Edge,
  Node,
  ReactFlowProvider,
  addEdge,
  applyEdgeChanges,
  applyNodeChanges,
  Connection,
  EdgeChange,
  NodeChange,
  MarkerType,
} from "reactflow";
import { Plus, Save, Play, Trash2 } from "lucide-react";
import { api, Agent, Workflow } from "../lib/api";

export default function WorkflowsView() {
  return (
    <ReactFlowProvider>
      <Inner />
    </ReactFlowProvider>
  );
}

function Inner() {
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [running, setRunning] = useState(false);
  const [runInput, setRunInput] = useState("");
  const [runOutput, setRunOutput] = useState("");

  const refresh = async () => {
    const [w, a] = await Promise.all([api.listWorkflows(), api.listAgents()]);
    setWorkflows(w);
    setAgents(a);
  };

  useEffect(() => {
    refresh();
  }, []);

  const selected = useMemo(
    () => workflows.find((w) => w.id === selectedId),
    [workflows, selectedId]
  );

  // Load workflow into canvas state
  useEffect(() => {
    if (!selected) {
      setName("");
      setDescription("");
      setNodes([]);
      setEdges([]);
      return;
    }
    setName(selected.name);
    setDescription(selected.description);
    const newNodes: Node[] = (selected.graph.nodes || []).map((n, i) => ({
      id: n.id,
      position: { x: 80 + (i % 3) * 280, y: 100 + Math.floor(i / 3) * 180 },
      data: {
        label: n.label || agents.find((a) => a.id === n.agent_id)?.name || n.id,
        agent_id: n.agent_id,
      },
      style: {
        background: "#1a1a1f",
        border: "1px solid #2a2a32",
        borderRadius: 8,
        padding: 0,
        width: 200,
      },
      type: "default",
    }));
    const newEdges: Edge[] = (selected.graph.edges || [])
      .filter((e) => e.from !== "__start__" && e.to !== "__end__")
      .map((e, i) => ({
        id: `e-${i}`,
        source: e.from,
        target: e.to,
        label: e.condition || "",
        labelStyle: { fill: "#d4ff3a", fontSize: 10, fontFamily: "monospace" },
        labelBgStyle: { fill: "#0a0a0b" },
        animated: !!e.condition,
        markerEnd: { type: MarkerType.ArrowClosed, color: "rgba(212,255,58,0.7)" },
      }));
    setNodes(newNodes);
    setEdges(newEdges);
  }, [selected, agents]);

  const onNodesChange = useCallback(
    (changes: NodeChange[]) => setNodes((nds) => applyNodeChanges(changes, nds)),
    []
  );
  const onEdgesChange = useCallback(
    (changes: EdgeChange[]) => setEdges((eds) => applyEdgeChanges(changes, eds)),
    []
  );

  const onConnect = useCallback((conn: Connection) => {
    const cond = window.prompt(
      "Edge condition (leave blank for unconditional). Example: needs_writing"
    ) || "";
    setEdges((eds) =>
      addEdge(
        {
          ...conn,
          label: cond,
          labelStyle: { fill: "#d4ff3a", fontSize: 10, fontFamily: "monospace" },
          labelBgStyle: { fill: "#0a0a0b" },
          animated: !!cond,
          markerEnd: { type: MarkerType.ArrowClosed, color: "rgba(212,255,58,0.7)" },
        } as Edge,
        eds
      )
    );
  }, []);

  function addNodeForAgent(agent: Agent) {
    const id = `n_${agent.id.slice(0, 6)}_${Date.now().toString(36).slice(-3)}`;
    setNodes((ns) => [
      ...ns,
      {
        id,
        position: { x: 200 + ns.length * 60, y: 200 + ns.length * 40 },
        data: { label: agent.name, agent_id: agent.id },
        style: {
          background: "#1a1a1f",
          border: "1px solid #2a2a32",
          borderRadius: 8,
          padding: 0,
          width: 200,
        },
        type: "default",
      },
    ]);
  }

  function buildGraphPayload() {
    const g = {
      entry: nodes[0]?.id || "",
      nodes: nodes.map((n) => ({
        id: n.id,
        agent_id: (n.data as any).agent_id,
        label: (n.data as any).label,
      })),
      edges: [
        // implicit start edge to first node
        ...(nodes[0] ? [{ from: "__start__", to: nodes[0].id }] : []),
        ...edges.map((e) => ({
          from: e.source!,
          to: e.target!,
          condition: (e.label as string) || undefined,
        })),
      ],
    };
    // ensure terminal nodes have an end edge if they have no outgoing edges
    const sources = new Set(edges.map((e) => e.source));
    nodes.forEach((n) => {
      if (!sources.has(n.id)) {
        g.edges.push({ from: n.id, to: "__end__" });
      }
    });
    return g;
  }

  async function save() {
    if (!name) return alert("Name is required");
    const graph = buildGraphPayload();
    if (graph.nodes.length === 0) return alert("Add at least one node");
    try {
      if (selectedId) {
        await api.updateWorkflow(selectedId, { name, description, graph });
      } else {
        const w = await api.createWorkflow({ name, description, graph });
        setSelectedId(w.id);
      }
      await refresh();
    } catch (e: any) {
      alert("Save failed: " + e.message);
    }
  }

  async function runWorkflow() {
    if (!selectedId || !runInput.trim()) return;
    setRunning(true);
    setRunOutput("Running…");
    try {
      const ex = await api.runWorkflow(selectedId, runInput);
      setRunOutput(ex.status === "failed" ? `❌ ${ex.error}` : ex.output || "(no output)");
    } catch (e: any) {
      setRunOutput("Error: " + e.message);
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="h-full flex">
      {/* Sidebar */}
      <div className="w-80 border-r border-ink-800 bg-ink-900/40 flex flex-col">
        <div className="p-4 border-b border-ink-800 flex items-center justify-between">
          <h2 className="font-display font-semibold text-lg">Workflows</h2>
          <button
            onClick={() => setSelectedId(null)}
            className="flex items-center gap-1 text-xs px-2.5 py-1.5 rounded bg-accent text-ink-950 hover:opacity-90 font-medium"
          >
            <Plus size={14} /> New
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {workflows.map((w) => (
            <button
              key={w.id}
              onClick={() => setSelectedId(w.id)}
              className={`w-full text-left px-3 py-2.5 rounded transition-colors ${
                selectedId === w.id ? "bg-ink-800" : "hover:bg-ink-800/50"
              }`}
            >
              <div className="font-medium text-sm flex items-center gap-2">
                {w.name}
                {w.is_template && (
                  <span className="text-[9px] font-mono uppercase px-1 py-0.5 rounded bg-accent/20 text-accent">
                    template
                  </span>
                )}
              </div>
              <div className="text-xs text-ink-400 mt-0.5 line-clamp-2">{w.description}</div>
            </button>
          ))}
        </div>

        <div className="p-3 border-t border-ink-800">
          <div className="font-mono text-[10px] uppercase tracking-widest text-ink-400 mb-2">
            Add agent node
          </div>
          <div className="max-h-40 overflow-y-auto space-y-1">
            {agents.map((a) => (
              <button
                key={a.id}
                onClick={() => addNodeForAgent(a)}
                className="w-full text-left text-xs px-2 py-1.5 rounded bg-ink-800 hover:bg-ink-700"
              >
                + {a.name}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Canvas */}
      <div className="flex-1 flex flex-col">
        <div className="px-6 py-4 border-b border-ink-800 flex items-center gap-3">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Workflow name"
            className="flex-1 bg-transparent text-lg font-display font-semibold focus:outline-none"
          />
          <button
            onClick={save}
            className="px-3 py-2 rounded text-sm bg-accent text-ink-950 font-medium flex items-center gap-1.5"
          >
            <Save size={14} /> Save
          </button>
        </div>

        <input
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Description (optional)"
          className="px-6 py-2 bg-transparent text-sm text-ink-400 border-b border-ink-800 focus:outline-none"
        />

        <div className="flex-1 bg-grid relative">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            fitView
            proOptions={{ hideAttribution: true }}
          >
            <Background color="#222" gap={24} />
            <Controls />
          </ReactFlow>
        </div>

        {selectedId && (
          <div className="border-t border-ink-800 p-4 bg-ink-900/40 space-y-2">
            <div className="font-mono text-[10px] uppercase tracking-widest text-ink-400">
              Test run
            </div>
            <div className="flex gap-2">
              <input
                value={runInput}
                onChange={(e) => setRunInput(e.target.value)}
                placeholder="Initial input for the workflow…"
                className="flex-1 bg-ink-800 border border-ink-700 rounded px-3 py-2 text-sm focus:outline-none focus:border-accent"
              />
              <button
                onClick={runWorkflow}
                disabled={running}
                className="px-3 py-2 rounded text-sm bg-ink-800 border border-ink-700 hover:bg-ink-700 flex items-center gap-1.5 disabled:opacity-50"
              >
                <Play size={14} /> Run
              </button>
            </div>
            {runOutput && (
              <pre className="mt-2 p-3 rounded bg-ink-900 border border-ink-800 text-xs whitespace-pre-wrap font-mono max-h-48 overflow-y-auto">
                {runOutput}
              </pre>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
