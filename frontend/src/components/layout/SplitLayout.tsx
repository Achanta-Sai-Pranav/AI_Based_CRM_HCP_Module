import { AIAssistantPanel } from "../assistant/AIAssistantPanel";
import { InteractionDetailsCard } from "../interaction/InteractionDetailsCard";

export function SplitLayout() {
  return (
    <div className="app-shell">
      <main className="split-layout">
        <div className="left-panel">
          <InteractionDetailsCard />
        </div>
        <div className="right-panel">
          <AIAssistantPanel />
        </div>
      </main>
    </div>
  );
}
