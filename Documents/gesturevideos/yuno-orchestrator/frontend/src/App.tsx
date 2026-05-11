import { useState } from "react";
import { Bot, Workflow as WorkflowIcon, Activity, MessageSquare } from "lucide-react";
import AgentsView from "./components/AgentsView";
import WorkflowsView from "./components/WorkflowsView";
import LiveMonitor from "./components/LiveMonitor";
import ChatView from "./components/ChatView";

type Tab = "agents" | "workflows" | "monitor" | "chat";

export default function App() {
  const [tab, setTab] = useState<Tab>("agents");

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-60 border-r border-ink-800 bg-ink-900 flex flex-col">
        <div className="px-5 py-5 border-b border-ink-800">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-md bg-accent flex items-center justify-center">
              <span className="font-display font-bold text-ink-950 text-sm">Y</span>
            </div>
            <div>
              <div className="font-display font-bold text-base leading-tight">YUNO</div>
              <div className="font-mono text-[10px] text-ink-400 uppercase tracking-widest">
                orchestrator
              </div>
            </div>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1">
          <NavBtn active={tab === "agents"} onClick={() => setTab("agents")} icon={<Bot size={16} />}>
            Agents
          </NavBtn>
          <NavBtn
            active={tab === "workflows"}
            onClick={() => setTab("workflows")}
            icon={<WorkflowIcon size={16} />}
          >
            Workflows
          </NavBtn>
          <NavBtn
            active={tab === "monitor"}
            onClick={() => setTab("monitor")}
            icon={<Activity size={16} />}
          >
            Live Monitor
          </NavBtn>
          <NavBtn
            active={tab === "chat"}
            onClick={() => setTab("chat")}
            icon={<MessageSquare size={16} />}
          >
            Chat
          </NavBtn>
        </nav>

        <div className="px-5 py-4 border-t border-ink-800">
          <div className="font-mono text-[10px] text-ink-500 uppercase tracking-wider">
            v0.1 · local
          </div>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-hidden">
        {tab === "agents" && <AgentsView />}
        {tab === "workflows" && <WorkflowsView />}
        {tab === "monitor" && <LiveMonitor />}
        {tab === "chat" && <ChatView />}
      </main>
    </div>
  );
}

function NavBtn(props: {
  active: boolean;
  onClick: () => void;
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <button
      onClick={props.onClick}
      className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-sm transition-colors ${
        props.active
          ? "bg-ink-800 text-ink-100"
          : "text-ink-400 hover:text-ink-200 hover:bg-ink-800/50"
      }`}
    >
      <span className={props.active ? "text-accent" : ""}>{props.icon}</span>
      {props.children}
    </button>
  );
}
