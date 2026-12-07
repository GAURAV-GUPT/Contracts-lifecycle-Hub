import { useState } from "react";
import type { Contract, User } from "../api/types";
import { formatDateTime, humanize } from "../lib/format";
import { canDecide, currentRoundSteps, currentStep } from "../lib/permissions";
import { StatusBadge } from "./StatusBadge";

interface Props {
  contract: Contract;
  user: User;
  onDecide: (stepId: number, decision: "approve" | "reject", comments: string) => Promise<void>;
}

export function ApprovalPanel({ contract, user, onDecide }: Props) {
  const [comments, setComments] = useState("");
  const [busy, setBusy] = useState(false);
  const steps = currentRoundSteps(contract);
  const step = currentStep(contract);
  const history = contract.approval_steps.filter((s) => s.round !== contract.approval_round);

  if (steps.length === 0) return <p className="muted">Not yet submitted for approval.</p>;

  async function decide(decision: "approve" | "reject") {
    if (!step) return;
    setBusy(true);
    try {
      await onDecide(step.id, decision, comments.trim());
      setComments("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="approval-panel">
      <ol className="steps">
        {steps.map((s) => (
          <li key={s.id} className={s.id === step?.id ? "current" : undefined}>
            <span className="step-role">{s.step_order}. {humanize(s.role)}</span> <StatusBadge status={s.status} />
            {s.approver && (
              <span className="muted"> by {s.approver.full_name}, {formatDateTime(s.decided_at)}</span>
            )}
            {s.comments && <div className="step-comment">“{s.comments}”</div>}
          </li>
        ))}
      </ol>

      {step && canDecide(contract, user) && (
        <div className="decision">
          <label htmlFor="decision-comments">Comments</label>
          <textarea id="decision-comments" rows={2} value={comments}
                    placeholder="Required when rejecting"
                    onChange={(e) => setComments(e.target.value)} />
          <div className="row">
            <button className="primary" disabled={busy} onClick={() => decide("approve")}>Approve</button>
            <button className="danger" disabled={busy || !comments.trim()} onClick={() => decide("reject")}>Reject</button>
          </div>
        </div>
      )}
      {step && !canDecide(contract, user) && (
        <p className="muted">Waiting for {humanize(step.role)} approval.</p>
      )}

      {history.length > 0 && (
        <details className="history">
          <summary>Earlier rounds ({history.length} steps)</summary>
          <ul>
            {history.map((s) => (
              <li key={s.id}>
                Round {s.round}: {humanize(s.role)} — {humanize(s.status)}
                {s.comments ? ` (“${s.comments}”)` : ""}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
