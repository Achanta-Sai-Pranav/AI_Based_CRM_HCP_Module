import { createAsyncThunk, createSlice, type PayloadAction } from "@reduxjs/toolkit";

import { fetchCurrentInteraction, saveInteraction } from "../../services/api";
import type { RootState } from "../../app/store";
import { sendChatMessageThunk } from "../chat/chatSlice";
import {
  EMPTY_INTERACTION_STATE,
  type InteractionState,
  type ValidationState,
} from "../../types/interaction";

interface InteractionSliceState {
  current: InteractionState;
  lastUpdatedFields: string[];
  validation: ValidationState;
  manualOverrideEnabled: boolean;
  loadStatus: "idle" | "loading" | "error";
  saveStatus: "idle" | "saving" | "saved" | "error";
  error: string | null;
  savedInteractionId: number | null;
}

const initialState: InteractionSliceState = {
  current: EMPTY_INTERACTION_STATE,
  lastUpdatedFields: [],
  validation: {
    missing_fields: EMPTY_INTERACTION_STATE.completeness.missing_required_fields,
    warnings: [],
    is_complete: false,
  },
  manualOverrideEnabled: true,
  loadStatus: "idle",
  saveStatus: "idle",
  error: null,
  savedInteractionId: null,
};

export const fetchCurrentInteractionThunk = createAsyncThunk<
  InteractionState,
  void,
  { state: RootState; rejectValue: string }
>("interaction/fetchCurrent", async (_, thunkApi) => {
  try {
    const sessionId = thunkApi.getState().ui.sessionId;
    return await fetchCurrentInteraction(sessionId);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Failed to load current interaction.";
    return thunkApi.rejectWithValue(message);
  }
});

export const saveInteractionThunk = createAsyncThunk<
  number,
  void,
  { state: RootState; rejectValue: string }
>("interaction/saveCurrent", async (_, thunkApi) => {
  try {
    const sessionId = thunkApi.getState().ui.sessionId;
    const response = await saveInteraction(sessionId);
    return response.interaction_id;
  } catch (error) {
    const message = error instanceof Error ? error.message : "Failed to save interaction.";
    return thunkApi.rejectWithValue(message);
  }
});

const interactionSlice = createSlice({
  name: "interaction",
  initialState,
  reducers: {
    setManualOverrideEnabled(state, action: PayloadAction<boolean>) {
      state.manualOverrideEnabled = action.payload;
    },
    applyManualPatch(state, action: PayloadAction<Partial<InteractionState>>) {
      if (!state.manualOverrideEnabled) {
        return;
      }
      state.current = { ...state.current, ...action.payload };
    },
    resetInteractionState(state) {
      state.current = EMPTY_INTERACTION_STATE;
      state.lastUpdatedFields = [];
      state.validation = {
        missing_fields: EMPTY_INTERACTION_STATE.completeness.missing_required_fields,
        warnings: [],
        is_complete: false,
      };
      state.saveStatus = "idle";
      state.savedInteractionId = null;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(sendChatMessageThunk.fulfilled, (state, action) => {
        state.current = action.payload.current_interaction;
        state.lastUpdatedFields = action.payload.last_updated_fields;
        state.validation = action.payload.validation;
        state.error = null;
      })
      .addCase(sendChatMessageThunk.rejected, (state, action) => {
        state.error = action.payload ?? "Unable to update interaction.";
      })
      .addCase(fetchCurrentInteractionThunk.pending, (state) => {
        state.loadStatus = "loading";
        state.error = null;
      })
      .addCase(fetchCurrentInteractionThunk.fulfilled, (state, action) => {
        state.loadStatus = "idle";
        state.current = action.payload;
        state.validation = {
          missing_fields: action.payload.completeness.missing_required_fields,
          warnings: [],
          is_complete: action.payload.completeness.is_complete,
        };
      })
      .addCase(fetchCurrentInteractionThunk.rejected, (state, action) => {
        state.loadStatus = "error";
        state.error = action.payload ?? "Unable to load current interaction.";
      })
      .addCase(saveInteractionThunk.pending, (state) => {
        state.saveStatus = "saving";
        state.error = null;
      })
      .addCase(saveInteractionThunk.fulfilled, (state, action) => {
        state.saveStatus = "saved";
        state.savedInteractionId = action.payload;
      })
      .addCase(saveInteractionThunk.rejected, (state, action) => {
        state.saveStatus = "error";
        state.error = action.payload ?? "Unable to save interaction.";
      });
  },
});

export const { setManualOverrideEnabled, applyManualPatch, resetInteractionState } =
  interactionSlice.actions;
export default interactionSlice.reducer;
