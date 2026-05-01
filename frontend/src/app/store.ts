import { configureStore } from "@reduxjs/toolkit";
import { useDispatch, useSelector, type TypedUseSelectorHook } from "react-redux";

import chatReducer from "../features/chat/chatSlice";
import interactionReducer from "../features/interaction/interactionSlice";
import uiReducer from "../features/ui/uiSlice";

export const store = configureStore({
  reducer: {
    chat: chatReducer,
    interaction: interactionReducer,
    ui: uiReducer,
  },
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;

export const useAppDispatch = () => useDispatch<AppDispatch>();
export const useAppSelector: TypedUseSelectorHook<RootState> = useSelector;
