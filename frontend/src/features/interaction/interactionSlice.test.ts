import { describe, expect, it } from "vitest";

import interactionReducer from "./interactionSlice";
import { sendChatMessageThunk } from "../chat/chatSlice";
import { EMPTY_INTERACTION_STATE } from "../../types/interaction";

describe("interactionSlice", () => {
  it("updates interaction state from chat response", () => {
    const initial = interactionReducer(undefined, { type: "@@INIT" });
    const payload = {
      assistant_message: "Updated.",
      tool_results: [],
      current_interaction: {
        ...EMPTY_INTERACTION_STATE,
        hcp_name: "Dr. Smith",
      },
      last_updated_fields: ["hcp_name"],
      validation: {
        missing_fields: [],
        warnings: [],
        is_complete: true,
      },
    };

    const next = interactionReducer(
      initial,
      sendChatMessageThunk.fulfilled(payload, "req-1", "Met Dr. Smith")
    );

    expect(next.current.hcp_name).toBe("Dr. Smith");
    expect(next.lastUpdatedFields).toEqual(["hcp_name"]);
    expect(next.validation.is_complete).toBe(true);
  });
});
