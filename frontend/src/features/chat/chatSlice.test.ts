import { describe, expect, it } from "vitest";

import chatReducer, { sendChatMessageThunk } from "./chatSlice";
import { EMPTY_INTERACTION_STATE } from "../../types/interaction";

describe("chatSlice", () => {
  it("adds user message on pending and assistant reply on fulfilled", () => {
    const initial = chatReducer(undefined, { type: "@@INIT" });
    const pending = chatReducer(initial, sendChatMessageThunk.pending("req-1", "Hello"));
    expect(pending.messages[pending.messages.length - 1]?.role).toBe("user");

    const fulfilled = chatReducer(
      pending,
      sendChatMessageThunk.fulfilled(
        {
          assistant_message: "Captured details.",
          tool_results: [
            {
              tool_name: "Log Interaction",
              patch: { hcp_name: "Dr. Smith" },
              updated_fields: ["hcp_name"],
              confidence: 0.9,
              warnings: [],
            },
          ],
          current_interaction: EMPTY_INTERACTION_STATE,
          last_updated_fields: ["hcp_name"],
          validation: { missing_fields: ["date"], warnings: [], is_complete: false },
        },
        "req-1",
        "Hello"
      )
    );

    expect(fulfilled.status).toBe("idle");
    expect(fulfilled.messages[fulfilled.messages.length - 1]?.role).toBe("assistant");
    expect(fulfilled.toolResults[0]?.tool_name).toBe("Log Interaction");
  });
});
