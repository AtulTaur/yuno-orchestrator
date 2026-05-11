// Thin API client. We use the Vite proxy so URLs are relative.

export type Agent = {
  id: string;
  name: string;
  role: string;
  description: string;
  system_prompt: string;
  model: string;
  temperature: number;
  tools: string[];
  schedule: string | null;
  channels: string[];
  memory_config: Record<string, any>;
  guardrails: Record<string, any>;
  interaction_rules: Record<string, any>;
  created_at: string;
  updated_at: string;
};

export type Workflow = {
  id: string;
  name: string;
  description: string;
  graph: {
    entry?: string;
    nodes: Array<{ id: string; agent_id: string; label?: string }>;
    edges: Array<{ from: string; to: string; condition?: string }>;
  };
  is_template: boolean;
  created_at: string;
  updated_at: string;
};

export type Execution = {
  id: string;
  workflow_id: string | null;
  agent_id: string | null;
  trigger: string;
  status: string;
  input: string;
  output: string;
  error: string | null;
  prompt_tokens: number;
  completion_tokens: number;
  estimated_cost_usd: number;
  started_at: string;
  finished_at: string | null;
};

export type Message = {
  id: string;
  execution_id: string | null;
  role: string;
  sender: string;
  recipient: string;
  channel: string;
  content: string;
  extra: Record<string, any>;
  created_at: string;
};

export type ToolInfo = { name: string; description: string };

const j = (resp: Response) =>
  resp.ok ? resp.json() : resp.text().then((t) => Promise.reject(new Error(t)));

export const api = {
  health: () => fetch("/api/health").then(j),

  listAgents: (): Promise<Agent[]> => fetch("/api/agents").then(j),
  getAgent: (id: string): Promise<Agent> => fetch(`/api/agents/${id}`).then(j),
  createAgent: (body: Partial<Agent>): Promise<Agent> =>
    fetch("/api/agents", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then(j),
  updateAgent: (id: string, body: Partial<Agent>): Promise<Agent> =>
    fetch(`/api/agents/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then(j),
  deleteAgent: (id: string) =>
    fetch(`/api/agents/${id}`, { method: "DELETE" }).then((r) =>
      r.ok ? null : Promise.reject(r)
    ),
  runAgent: (id: string, input: string): Promise<Execution> =>
    fetch(`/api/agents/${id}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ input, channel: "web" }),
    }).then(j),

  listTools: (): Promise<ToolInfo[]> => fetch("/api/agents/_/tools").then(j),

  listWorkflows: (): Promise<Workflow[]> => fetch("/api/workflows").then(j),
  getWorkflow: (id: string): Promise<Workflow> => fetch(`/api/workflows/${id}`).then(j),
  createWorkflow: (body: Partial<Workflow>): Promise<Workflow> =>
    fetch("/api/workflows", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then(j),
  updateWorkflow: (id: string, body: Partial<Workflow>): Promise<Workflow> =>
    fetch(`/api/workflows/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then(j),
  deleteWorkflow: (id: string) =>
    fetch(`/api/workflows/${id}`, { method: "DELETE" }).then((r) =>
      r.ok ? null : Promise.reject(r)
    ),
  runWorkflow: (id: string, input: string): Promise<Execution> =>
    fetch(`/api/workflows/${id}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ input, channel: "web" }),
    }).then(j),

  listExecutions: (): Promise<Execution[]> => fetch("/api/executions").then(j),
  listMessages: (executionId: string): Promise<Message[]> =>
    fetch(`/api/executions/${executionId}/messages`).then(j),
};

export function openLiveSocket(executionId?: string): WebSocket {
  const proto = window.location.protocol === "https:" ? "wss" : "ws";
  const url = executionId
    ? `${proto}://${window.location.host}/ws/live/${executionId}`
    : `${proto}://${window.location.host}/ws/live`;
  return new WebSocket(url);
}
