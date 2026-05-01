import { useState } from "react";

import { useAppDispatch, useAppSelector } from "../../app/store";
import { sendChatMessageThunk } from "../../features/chat/chatSlice";

export function AIAssistantPanel() {
  const dispatch = useAppDispatch();
  const [message, setMessage] = useState("");
  const chatState = useAppSelector((state) => state.chat);

  const handleSubmit = async () => {
    const trimmed = message.trim();
    if (!trimmed || chatState.status === "sending") {
      return;
    }
    await dispatch(sendChatMessageThunk(trimmed));
    setMessage("");
  };

  return (
    <section className="panel-card assistant-card">
      <div className="assistant-header">
        <div>
          <h2>AI Assistant</h2>
          <p>Log interaction details here via chat</p>
        </div>
      </div>

      <div className="chat-body">
        {chatState.messages.map((entry, index) => (
          <div
            key={`${entry.timestamp}-${index}`}
            className={`chat-bubble ${
              entry.role === "user"
                ? "chat-bubble-user"
                : index === 0
                  ? "chat-bubble-assistant chat-bubble-hint"
                  : "chat-bubble-assistant"
            }`}
          >
            <div>{entry.content}</div>
          </div>
        ))}
      </div>

      <div className="assistant-footer">
        <div className="chat-input-row">
          <textarea
            rows={2}
            placeholder="Describe Interaction..."
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void handleSubmit();
              }
            }}
            disabled={chatState.status === "sending"}
          />
          <button className="primary-btn" onClick={handleSubmit} disabled={chatState.status === "sending"}>
            {chatState.status === "sending" ? "Logging..." : "AI Log"}
          </button>
        </div>
      </div>
    </section>
  );
}
