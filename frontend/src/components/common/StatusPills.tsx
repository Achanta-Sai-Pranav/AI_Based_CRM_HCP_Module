import type { ValidationState } from "../../types/interaction";

interface StatusPillsProps {
  aiStatus: "idle" | "sending" | "error";
  saveStatus: "idle" | "saving" | "saved" | "error";
  validation: ValidationState;
}

export function StatusPills({ aiStatus, saveStatus, validation }: StatusPillsProps) {
  return (
    <div className="status-pills">
      <span className={`pill ${aiStatus === "sending" ? "pill-ai-live" : ""}`}>
        AI: {aiStatus === "sending" ? "Processing" : aiStatus === "error" ? "Error" : "Ready"}
      </span>
      <span className={`pill ${saveStatus === "saved" ? "pill-saved" : ""}`}>
        Save:{" "}
        {saveStatus === "saving"
          ? "Saving"
          : saveStatus === "saved"
          ? "Saved"
          : saveStatus === "error"
          ? "Error"
          : "Draft"}
      </span>
      <span className={`pill ${validation.is_complete ? "pill-complete" : "pill-incomplete"}`}>
        Validation: {validation.is_complete ? "Complete" : "Missing Fields"}
      </span>
    </div>
  );
}
