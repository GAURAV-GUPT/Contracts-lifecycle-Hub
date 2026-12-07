import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../api/ApiContext";
import type { PendingStep } from "../api/types";
import { CONTRACT_TYPE_LABELS, formatMoney, humanize } from "../lib/format";

export function ApprovalsPage() {
  const api = useApi();
  const [steps, setSteps] = useState<PendingStep[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.pendingApprovals().then(setSteps).catch((e: Error) => setError(e.message));
  }, [api]);

  return (
    <section>
      <div className="page-header"><h2>My approvals</h2></div>
      {error && <div role="alert" className="error">{error}</div>}
      {steps?.length === 0 && <p className="muted">Nothing is waiting for your approval.</p>}
      {steps && steps.length > 0 && (
        <table>
          <thead>
            <tr><th>Contract</th><th>Type</th><th>Counterparty</th><th className="num">Value</th><th>Your step</th><th>Requested by</th></tr>
          </thead>
          <tbody>
            {steps.map((s) => (
              <tr key={s.id}>
                <td><Link to={`/contracts/${s.contract.id}`}>{s.contract.title}</Link></td>
                <td>{CONTRACT_TYPE_LABELS[s.contract.contract_type]}</td>
                <td>{s.contract.counterparty?.name ?? "—"}</td>
                <td className="num">{formatMoney(s.contract.value, s.contract.currency)}</td>
                <td>{s.step_order}. {humanize(s.role)}</td>
                <td>{s.contract.owner.full_name}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
