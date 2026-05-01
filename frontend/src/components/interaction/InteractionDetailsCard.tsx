import {
  applyManualPatch,
} from "../../features/interaction/interactionSlice";
import { useAppDispatch, useAppSelector } from "../../app/store";

function fieldClass(base: string, updated: boolean) {
  return `${base}${updated ? " ai-updated" : ""}`;
}

export function InteractionDetailsCard() {
  const dispatch = useAppDispatch();
  const { current, lastUpdatedFields, manualOverrideEnabled, validation } = useAppSelector(
    (state) => state.interaction
  );

  const isUpdated = (fieldName: string) => lastUpdatedFields.includes(fieldName);

  const followUpText = current.follow_up_actions.map((item) => item.action_text).join("\n");

  return (
    <section className="panel-card interaction-card">
      <div className="panel-head">
        <h2>Log HCP Interaction</h2>
      </div>

      <div className="field-grid">
        <div className={fieldClass("field", isUpdated("hcp_name"))}>
          <label>HCP Name</label>
          <input
            type="text"
            placeholder="Search or select HCP..."
            value={current.hcp_name ?? ""}
            disabled={!manualOverrideEnabled}
            onChange={(event) => dispatch(applyManualPatch({ hcp_name: event.target.value }))}
          />
        </div>
        <div className={fieldClass("field", isUpdated("interaction_type"))}>
          <label>Interaction Type</label>
          <select
            value={current.interaction_type ?? "meeting"}
            disabled={!manualOverrideEnabled}
            onChange={(event) =>
              dispatch(applyManualPatch({ interaction_type: event.target.value as typeof current.interaction_type }))
            }
          >
            <option value="meeting">Meeting</option>
            <option value="call">Call</option>
            <option value="email">Email</option>
            <option value="conference">Conference</option>
            <option value="virtual">Virtual</option>
            <option value="other">Other</option>
          </select>
        </div>
        <div className={fieldClass("field", isUpdated("date"))}>
          <label>Date</label>
          <input
            type="date"
            value={current.date ?? ""}
            disabled={!manualOverrideEnabled}
            onChange={(event) => dispatch(applyManualPatch({ date: event.target.value }))}
          />
        </div>
        <div className={fieldClass("field", isUpdated("time"))}>
          <label>Time</label>
          <input
            type="time"
            value={current.time ?? ""}
            disabled={!manualOverrideEnabled}
            onChange={(event) => dispatch(applyManualPatch({ time: event.target.value }))}
          />
        </div>
      </div>

      <div className={fieldClass("field", isUpdated("attendees"))}>
        <label>Attendees</label>
        <input
          type="text"
          value={current.attendees.join(", ")}
          placeholder="Enter names or search..."
          disabled={!manualOverrideEnabled}
          onChange={(event) =>
            dispatch(
              applyManualPatch({
                attendees: event.target.value
                  .split(",")
                  .map((item) => item.trim())
                  .filter(Boolean),
              })
            )
          }
        />
      </div>

      <div className={fieldClass("field", isUpdated("topics_discussed"))}>
        <label>Topics Discussed</label>
        <textarea
          rows={4}
          placeholder="Enter key discussion points..."
          value={current.topics_discussed ?? ""}
          disabled={!manualOverrideEnabled}
          onChange={(event) => dispatch(applyManualPatch({ topics_discussed: event.target.value }))}
        />
      </div>

      <div className="materials-wrapper">
        <h3>Materials Shared / Samples Distributed</h3>
        <div className={fieldClass("material-block", isUpdated("materials_shared"))}>
          <h4>Materials Shared</h4>
          {current.materials_shared.length === 0 ? (
            <p className="empty-note">No materials added.</p>
          ) : (
            <ul>
              {current.materials_shared.map((item, index) => (
                <li key={`${item.title}-${index}`}>
                  <strong>{item.title}</strong>
                  {item.product_ref ? ` (${item.product_ref})` : ""}
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className={fieldClass("material-block", isUpdated("samples_distributed"))}>
          <h4>Samples Distributed</h4>
          {current.samples_distributed.length === 0 ? (
            <p className="empty-note">No samples added.</p>
          ) : (
            <ul>
              {current.samples_distributed.map((item, index) => (
                <li key={`${item.product_name}-${index}`}>
                  <strong>{item.product_name}</strong>
                  {item.quantity ? ` x${item.quantity}` : ""}
                  {item.unit ? ` ${item.unit}` : ""}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className={fieldClass("field", isUpdated("sentiment"))}>
        <label>Observed/Inferred HCP Sentiment</label>
        <div className="sentiment-options">
          {[
            { value: "positive", label: "😊Positive" },
            { value: "neutral", label: "🫥Neutral" },
            { value: "negative", label: "😒Negative" },
          ].map((option) => (
            <label key={option.value}>
              <input
                type="radio"
                name="sentiment"
                value={option.value}
                checked={current.sentiment === option.value}
                disabled={!manualOverrideEnabled}
                onChange={(event) =>
                  dispatch(applyManualPatch({ sentiment: event.target.value as typeof current.sentiment }))
                }
              />
              {option.label}
            </label>
          ))}
        </div>
      </div>

      <div className={fieldClass("field", isUpdated("outcomes"))}>
        <label>Outcomes</label>
        <textarea
          rows={3}
          placeholder="Key outcomes or agreements..."
          value={current.outcomes ?? ""}
          disabled={!manualOverrideEnabled}
          onChange={(event) => dispatch(applyManualPatch({ outcomes: event.target.value }))}
        />
      </div>

      <div className={fieldClass("field", isUpdated("follow_up_actions"))}>
        <label>Follow-up Actions</label>
        <textarea
          rows={4}
          placeholder="Enter next steps..."
          value={followUpText}
          disabled={!manualOverrideEnabled}
          onChange={(event) =>
            dispatch(
              applyManualPatch({
                follow_up_actions: event.target.value
                  .split("\n")
                  .map((line) => line.trim())
                  .filter(Boolean)
                  .map((line) => ({ action_text: line, status: "pending" })),
              })
            )
          }
        />
      </div>

      <div className={fieldClass("field", isUpdated("follow_up_email_draft"))}>
        <label>Follow-up Email Draft</label>
        <textarea rows={7} value={current.follow_up_email_draft ?? ""} disabled />
      </div>

      <div className={fieldClass("field", isUpdated("conversation_summary"))}>
        <label>Conversation Summary</label>
        <textarea rows={4} value={current.conversation_summary ?? ""} disabled />
      </div>

      {!validation.is_complete && (
        <div className="validation-note">
          Missing required fields: {validation.missing_fields.join(", ")}
        </div>
      )}
    </section>
  );
}
