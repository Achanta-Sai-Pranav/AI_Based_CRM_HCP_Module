from __future__ import annotations

import json
import re
from typing import Any

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from app.ai.groq_client import get_context_llm, get_primary_llm
from app.ai.prompts import CRM_ASSISTANT_STYLE_PROMPT, ROUTER_SYSTEM_PROMPT
from app.ai.state import AgentState, IntentDecision
from app.ai.tools import (
    draft_followup_email,
    edit_interaction,
    log_interaction,
    manage_materials_samples,
    suggest_followup_actions,
    summarize_interaction,
    validate_interaction_completeness,
)
from app.schemas.interaction import InteractionState, ValidationState
from app.utils.datetime_utils import normalize_date, normalize_time
from app.utils.patching import compute_completeness, merge_interaction_state


CORRECTION_HINTS = ("actually", "correction", "change to", "replace")


class AssistantReply(BaseModel):
    assistant_message: str


def _extract_text_content(value: Any) -> str:
    content = getattr(value, "content", value)
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                text = item.strip()
                if text:
                    parts.append(text)
                continue
            if isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if text:
                    parts.append(str(text).strip())
        return " ".join([part for part in parts if part]).strip()
    return str(content).strip()


TOOL_FUNCTIONS: dict[str, Any] = {
    "log_interaction": log_interaction,
    "edit_interaction": edit_interaction,
    "suggest_followup_actions": suggest_followup_actions,
    "manage_materials_samples": manage_materials_samples,
    "summarize_interaction": summarize_interaction,
    "draft_followup_email": draft_followup_email,
}


class InteractionAgent:
    def __init__(self) -> None:
        self.primary_llm = get_primary_llm()
        self.context_llm = get_context_llm()
        self.graph = self._build_graph()

    @staticmethod
    def _fallback_intent_from_message(user_message: str) -> IntentDecision:
        lowered = user_message.lower()
        if any(token in lowered for token in CORRECTION_HINTS):
            return IntentDecision(
                tool_name="edit_interaction",
                rationale="Fallback rule: correction phrase detected.",
                use_context_model=False,
            )
        if "follow-up" in lowered or "follow up" in lowered or "next step" in lowered:
            return IntentDecision(
                tool_name="suggest_followup_actions",
                rationale="Fallback rule: follow-up request detected.",
                use_context_model=False,
            )
        if "summary" in lowered or "summarize" in lowered:
            return IntentDecision(
                tool_name="summarize_interaction",
                rationale="Fallback rule: summary request detected.",
                use_context_model=True,
            )
        if "follow-up email" in lowered or "follow up email" in lowered or "draft email" in lowered:
            return IntentDecision(
                tool_name="draft_followup_email",
                rationale="Fallback rule: follow-up email request detected.",
                use_context_model=True,
            )
        if "material" in lowered or "sample" in lowered or "brochure" in lowered:
            return IntentDecision(
                tool_name="manage_materials_samples",
                rationale="Fallback rule: materials or samples request detected.",
                use_context_model=False,
            )
        if "complete" in lowered or "missing field" in lowered or "validate" in lowered:
            return IntentDecision(
                tool_name="validate_interaction_completeness",
                rationale="Fallback rule: completeness check request detected.",
                use_context_model=False,
            )
        return IntentDecision(
            tool_name="log_interaction",
            rationale="Fallback rule: default to log_interaction.",
            use_context_model=False,
        )

    def _build_graph(self):
        workflow = StateGraph(AgentState)
        workflow.add_node("intent_router", self.intent_router)
        workflow.add_node("tool_executor", self.tool_executor)
        workflow.add_node("state_reducer", self.state_reducer)
        workflow.add_node("response_writer", self.response_writer)
        workflow.add_edge(START, "intent_router")
        workflow.add_edge("intent_router", "tool_executor")
        workflow.add_edge("tool_executor", "state_reducer")
        workflow.add_edge("state_reducer", "response_writer")
        workflow.add_edge("response_writer", END)
        return workflow.compile()

    def intent_router(self, state: AgentState) -> dict[str, Any]:
        user_message = state["user_message"].strip()
        lowered = user_message.lower()
        if any(token in lowered for token in CORRECTION_HINTS):
            return {
                "intent": IntentDecision(
                    tool_name="edit_interaction",
                    rationale="Correction language detected.",
                    use_context_model=False,
                )
            }

        router_payload = json.dumps(
            {
                "message": user_message,
                "current_interaction": state["current_interaction"].model_dump(mode="json"),
            }
        )
        try:
            router = self.primary_llm.with_structured_output(IntentDecision)
            decision = router.invoke(
                [
                    ("system", ROUTER_SYSTEM_PROMPT),
                    ("human", router_payload),
                ]
            )
        except Exception:
            decision = self._fallback_intent_from_message(user_message)
        return {"intent": decision}

    def tool_executor(self, state: AgentState) -> dict[str, Any]:
        intent = state["intent"]
        current = state["current_interaction"]
        message = state["user_message"]
        llm = self.context_llm if intent.use_context_model else self.primary_llm

        if intent.tool_name == "validate_interaction_completeness":
            result, validation = validate_interaction_completeness(message, current, llm)
            return {"tool_results": [result], "validation": validation}

        tool_fn = TOOL_FUNCTIONS[intent.tool_name]
        result = tool_fn(message, current, llm)
        return {"tool_results": [result]}

    def state_reducer(self, state: AgentState) -> dict[str, Any]:
        current = state["current_interaction"]
        updated_fields: list[str] = []
        for tool_result in state.get("tool_results", []):
            current, changed = merge_interaction_state(current, tool_result.patch)
            updated_fields.extend(changed)

        date_value = normalize_date(current.date)
        time_value = normalize_time(current.time)
        current = current.model_copy(update={"date": date_value, "time": time_value}, deep=True)

        # Always compute completeness from current state after patch application.
        computed = compute_completeness(current)
        current = current.model_copy(
            update={"completeness": computed},
            deep=True,
        )

        validation = state.get("validation")
        warnings: list[str] = []
        if validation is not None:
            warnings.extend(validation.warnings)
        if current.date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", current.date):
            warnings.append("Date format should be YYYY-MM-DD.")
        if current.time and not re.fullmatch(r"\d{2}:\d{2}", current.time):
            warnings.append("Time format should be HH:MM (24-hour).")
        warnings = list(dict.fromkeys(warnings))

        if validation is None:
            validation = ValidationState(
                missing_fields=computed.missing_required_fields,
                warnings=warnings,
                is_complete=computed.is_complete,
            )
        else:
            validation = ValidationState(
                missing_fields=computed.missing_required_fields,
                warnings=warnings,
                is_complete=computed.is_complete,
            )

        deduped_fields = list(dict.fromkeys(updated_fields))
        return {
            "current_interaction": InteractionState(**current.model_dump(mode="json")),
            "last_updated_fields": deduped_fields,
            "validation": validation,
        }

    def response_writer(self, state: AgentState) -> dict[str, Any]:
        current = state["current_interaction"]
        updated_fields = state.get("last_updated_fields", [])
        missing_fields = current.completeness.missing_required_fields
        tool_results = state.get("tool_results", [])
        primary_tool = tool_results[0] if tool_results else None
        primary_tool_name = primary_tool.tool_name if primary_tool is not None else ""

        display_names = {
            "hcp_name": "HCP Name",
            "interaction_type": "Interaction Type",
            "date": "Date",
            "time": "Time",
            "attendees": "Attendees",
            "topics_discussed": "Topics Discussed",
            "materials_shared": "Materials Shared",
            "samples_distributed": "Samples Distributed",
            "sentiment": "Sentiment",
            "outcomes": "Outcomes",
            "follow_up_actions": "Follow-up Actions",
            "follow_up_email_draft": "Follow-up Email Draft",
            "conversation_summary": "Conversation Summary",
        }

        updated_labels = [display_names.get(field, field) for field in updated_fields if field in display_names]
        missing_labels = [display_names.get(field, field) for field in missing_fields]

        if primary_tool_name == "Log Interaction":
            emphasis_order = [
                "HCP Name",
                "Date",
                "Sentiment",
                "Materials Shared",
            ]
            emphasized = [label for label in emphasis_order if label in updated_labels]
            if not emphasized:
                emphasized = updated_labels[:4]
            field_aliases = {
                "Materials Shared": "Materials",
                "Samples Distributed": "Samples",
            }
            field_text = ", ".join([field_aliases.get(label, label) for label in emphasized]) if emphasized else "interaction details"
            response_parts = [
                "Interaction logged successfully!",
                f"The details ({field_text}) have been automatically populated based on your summary.",
            ]
            if missing_labels:
                response_parts.append("Missing required fields: " + ", ".join(missing_labels) + ".")
            else:
                response_parts.append(
                    "Would you like me to suggest a specific follow-up action, such as scheduling a meeting?"
                )
            return {"assistant_message": " ".join(response_parts)}

        if primary_tool_name == "Edit Interaction":
            changed = ", ".join(updated_labels) if updated_labels else "requested fields"
            response = f"Interaction updated. I applied your correction to {changed}."
            if missing_labels:
                response += " Missing required fields: " + ", ".join(missing_labels) + "."
            return {"assistant_message": response}

        if primary_tool_name == "Suggest Follow-up Actions":
            response = "Follow-up actions prepared and added to the Follow-up Actions section."
            if missing_labels:
                response += " Missing required fields: " + ", ".join(missing_labels) + "."
            return {"assistant_message": response}

        if primary_tool_name == "Manage Materials / Samples":
            changed = ", ".join(updated_labels) if updated_labels else "materials and samples"
            response = f"Materials and samples updated: {changed}."
            if missing_labels:
                response += " Missing required fields: " + ", ".join(missing_labels) + "."
            return {"assistant_message": response}

        if primary_tool_name == "Summarize Interaction":
            response = "Conversation summary generated and added to the CRM entry."
            if missing_labels:
                response += " Missing required fields: " + ", ".join(missing_labels) + "."
            return {"assistant_message": response}

        if primary_tool_name == "Draft Follow-up Email":
            response = "Follow-up email draft generated and added to the Follow-up Email Draft section."
            if missing_labels:
                response += " Missing required fields: " + ", ".join(missing_labels) + "."
            return {"assistant_message": response}

        if primary_tool_name == "Validate Interaction Completeness":
            if missing_labels:
                return {
                    "assistant_message": "Completeness check: missing required fields - "
                    + ", ".join(missing_labels)
                    + "."
                }
            return {"assistant_message": "Completeness check passed: all required fields are present."}

        status = "Complete" if not missing_fields else "Incomplete"
        tool_names = ", ".join([result.tool_name for result in tool_results if result.tool_name]) or "AI update"
        fallback_updated = updated_labels if updated_labels else ["No key form fields"]

        parts = [
            f"Interaction updated via {tool_names}.",
            "Updated fields: " + ", ".join(fallback_updated) + ".",
        ]
        if missing_labels:
            parts.append("Missing required fields: " + ", ".join(missing_labels) + ".")
        parts.append(f"Status: {status}.")

        return {"assistant_message": " ".join(parts)}

    def invoke(self, state: AgentState) -> AgentState:
        return self.graph.invoke(state)


AGENT: InteractionAgent | None = None


def get_agent() -> InteractionAgent:
    global AGENT
    if AGENT is None:
        AGENT = InteractionAgent()
    return AGENT
