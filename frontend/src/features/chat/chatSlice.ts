import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";

import { sendChatMessage } from "../../services/api";
import type { RootState } from "../../app/store";
import type { ChatMessage, ChatResponse, ToolExecutionResult } from "../../types/interaction";

interface ChatState {
  messages: ChatMessage[];
  status: "idle" | "sending" | "error";
  error: string | null;
  toolResults: ToolExecutionResult[];
}

const initialState: ChatState = {
  messages: [
    {
      role: "assistant",
      content:
        'Log interaction details here (e.g., "Met Dr. Smith, discussed Product X efficacy, positive sentiment, shared brochure") or ask for help.',
      timestamp: new Date().toISOString(),
    },
  ],
  status: "idle",
  error: null,
  toolResults: [],
};

export const sendChatMessageThunk = createAsyncThunk<
  ChatResponse,
  string,
  { state: RootState; rejectValue: string }
>("chat/sendChatMessage", async (message, thunkApi) => {
  if (!message.trim()) {
    return thunkApi.rejectWithValue("Please enter interaction details before logging.");
  }
  try {
    const sessionId = thunkApi.getState().ui.sessionId;
    return await sendChatMessage({ session_id: sessionId, message });
  } catch (error) {
    const messageText = error instanceof Error ? error.message : "Failed to reach the AI assistant.";
    return thunkApi.rejectWithValue(messageText);
  }
});

const chatSlice = createSlice({
  name: "chat",
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(sendChatMessageThunk.pending, (state, action) => {
        state.status = "sending";
        state.error = null;
        state.messages.push({
          role: "user",
          content: action.meta.arg,
          timestamp: new Date().toISOString(),
        });
      })
      .addCase(sendChatMessageThunk.fulfilled, (state, action) => {
        state.status = "idle";
        state.toolResults = action.payload.tool_results;
        state.messages.push({
          role: "assistant",
          content: action.payload.assistant_message,
          toolName: action.payload.tool_results[0]?.tool_name ?? null,
          timestamp: new Date().toISOString(),
        });
      })
      .addCase(sendChatMessageThunk.rejected, (state, action) => {
        state.status = "error";
        state.error = action.payload ?? "Unable to process your request.";
        state.messages.push({
          role: "assistant",
          content: state.error,
          timestamp: new Date().toISOString(),
        });
      });
  },
});

export default chatSlice.reducer;
