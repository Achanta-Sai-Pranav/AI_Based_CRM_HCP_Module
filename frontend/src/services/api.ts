import type { ChatResponse, InteractionState } from "../types/interaction";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";

interface SaveInteractionResponse {
  interaction_id: number;
  status: string;
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed with status ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export async function sendChatMessage(params: {
  session_id: string;
  message: string;
}): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  return handleResponse<ChatResponse>(response);
}

export async function fetchCurrentInteraction(sessionId: string): Promise<InteractionState> {
  const response = await fetch(
    `${API_BASE}/interaction/current?session_id=${encodeURIComponent(sessionId)}`
  );
  return handleResponse<InteractionState>(response);
}

export async function saveInteraction(sessionId: string): Promise<SaveInteractionResponse> {
  const response = await fetch(`${API_BASE}/interaction/save`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId }),
  });
  return handleResponse<SaveInteractionResponse>(response);
}

export async function updateCurrentInteraction(
  sessionId: string,
  interaction: InteractionState
): Promise<InteractionState> {
  const response = await fetch(`${API_BASE}/interaction/current`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, interaction }),
  });
  return handleResponse<InteractionState>(response);
}

export async function fetchInteractionById(interactionId: number): Promise<InteractionState> {
  const response = await fetch(`${API_BASE}/interaction/${interactionId}`);
  return handleResponse<InteractionState>(response);
}

export async function updateInteraction(
  interactionId: number,
  payload: InteractionState
): Promise<InteractionState> {
  const response = await fetch(`${API_BASE}/interaction/${interactionId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<InteractionState>(response);
}
