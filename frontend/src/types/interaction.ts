export type Sentiment = "positive" | "neutral" | "negative" | null;

export type InteractionType =
  | "meeting"
  | "call"
  | "email"
  | "conference"
  | "virtual"
  | "other"
  | null;

export interface MaterialItem {
  title: string;
  material_type?: string | null;
  product_ref?: string | null;
  details?: string | null;
}

export interface SampleItem {
  product_name: string;
  sample_identifier?: string | null;
  quantity?: number | null;
  unit?: string | null;
  notes?: string | null;
}

export interface FollowUpAction {
  action_text: string;
  status: string;
  due_date?: string | null;
  priority?: string | null;
}

export interface ConfidenceMetadata {
  overall: number;
  field_scores: Record<string, number>;
}

export interface CompletenessMetadata {
  required_fields: string[];
  missing_required_fields: string[];
  is_complete: boolean;
}

export interface InteractionState {
  id?: number | null;
  hcp_name: string | null;
  interaction_type: InteractionType;
  date: string | null;
  time: string | null;
  attendees: string[];
  topics_discussed: string | null;
  materials_shared: MaterialItem[];
  samples_distributed: SampleItem[];
  sentiment: Sentiment;
  outcomes: string | null;
  follow_up_actions: FollowUpAction[];
  follow_up_email_draft: string | null;
  conversation_summary: string | null;
  extracted_entities: Record<string, unknown>;
  confidence: ConfidenceMetadata;
  completeness: CompletenessMetadata;
  raw_inputs: string[];
}

export interface InteractionPatch {
  hcp_name?: string | null;
  interaction_type?: InteractionType;
  date?: string | null;
  time?: string | null;
  attendees?: string[] | null;
  topics_discussed?: string | null;
  materials_shared?: MaterialItem[] | null;
  samples_distributed?: SampleItem[] | null;
  sentiment?: Sentiment;
  outcomes?: string | null;
  follow_up_actions?: FollowUpAction[] | null;
  follow_up_email_draft?: string | null;
  conversation_summary?: string | null;
  extracted_entities?: Record<string, unknown> | null;
  confidence?: ConfidenceMetadata | null;
  completeness?: CompletenessMetadata | null;
  raw_inputs?: string[] | null;
}

export interface ToolExecutionResult {
  tool_name: string;
  patch: InteractionPatch;
  updated_fields: string[];
  reasoning_note?: string | null;
  confidence: number;
  warnings: string[];
}

export interface ValidationState {
  missing_fields: string[];
  warnings: string[];
  is_complete: boolean;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  toolName?: string | null;
  timestamp: string;
}

export interface ChatResponse {
  assistant_message: string;
  tool_results: ToolExecutionResult[];
  current_interaction: InteractionState;
  last_updated_fields: string[];
  validation: ValidationState;
}

export const EMPTY_INTERACTION_STATE: InteractionState = {
  id: null,
  hcp_name: null,
  interaction_type: "meeting",
  date: null,
  time: null,
  attendees: [],
  topics_discussed: null,
  materials_shared: [],
  samples_distributed: [],
  sentiment: null,
  outcomes: null,
  follow_up_actions: [],
  follow_up_email_draft: null,
  conversation_summary: null,
  extracted_entities: {},
  confidence: { overall: 0, field_scores: {} },
  completeness: {
    required_fields: ["hcp_name", "interaction_type", "date", "topics_discussed"],
    missing_required_fields: ["hcp_name", "date", "topics_discussed"],
    is_complete: false,
  },
  raw_inputs: [],
};
