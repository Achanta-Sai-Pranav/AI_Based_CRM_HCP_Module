import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

interface UiState {
  sessionId: string;
  appError: string | null;
}

function ensureSessionId(): string {
  if (typeof window === "undefined") {
    return "sess-server";
  }
  const key = "crm_hcp_session_id";
  const existing = window.localStorage.getItem(key);
  if (existing) {
    return existing;
  }
  const generated = `sess-${
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : Math.random().toString(36).slice(2)
  }`;
  window.localStorage.setItem(key, generated);
  return generated;
}

const initialState: UiState = {
  sessionId: ensureSessionId(),
  appError: null,
};

const uiSlice = createSlice({
  name: "ui",
  initialState,
  reducers: {
    setAppError(state, action: PayloadAction<string | null>) {
      state.appError = action.payload;
    },
  },
});

export const { setAppError } = uiSlice.actions;
export default uiSlice.reducer;
