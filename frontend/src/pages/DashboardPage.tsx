import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../api/ApiContext";
import type { ContractListItem, PendingStep, Summary } from "../api/types";
import { StatusBadge } from "../components/StatusBadge";
import { daysUntil, formatDate, formatMoney, humanize } from "../lib/format";

export function DashboardPage() {
  const api = useApi();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [expiring, setExpiring] = useState<ContractListItem[]>([]);
  const [pending, setPending] = useState<PendingStep[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.summary(), api.expiring(90), api.pendingApprovals()])
      .then(([s, e, p]) => {
        setSummary(s);
        setExpiring(e);
        setPending(p);
      })
      .catch((err: Error) => setError(err.message));
  }, [api]);

  if (error) return <div role="alert" className="error">{error}</div>;
  if (!summary) return <p className="muted">Loading…</p>;

  const tiles: [string, number][] = [
    ["Active contracts", summary.by_status.active],
    ["Awaiting approval", summary.by_status.pending_approval],
    ["Out for signature", summary.by_status.out_for_signature],
    ["Expiring in 90 days", summary.expiring_90_days],
  ];

  return (
    <section>
      <div className="page-header"><h2>Dashboard</h2></div>
      <div className="tiles">
        {tiles.map(([label, value]) => (
          <div key={label} className="card tile">
            <div className="tile-value">{value}</div>
            <div className="tile-label">{label}</div>
          </div>
        ))}
      </div>

      <div className="grid-2">
        <div className="card">
          <h3>My approvals ({pending.length})</h3>
          {pending.length === 0 ? <p className="muted">Nothing waiting for you.</p> : (
            <ul className="plain">
              {pending.map((s) => (
                <li key={s.id}>
                  <Link to={`/contracts/${s.contract.id}`}>{s.contract.title}</Link>{" "}
                  <span className="muted">· {humanize(s.role)} review · {formatMoney(s.contract.value, s.contract.currency)}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="card">
          <h3>Expiring soon</h3>
          {expiring.length === 0 ? <p className="muted">No active contracts end in the next 90 days.</p> : (
            <table>
              <tbody>
                {expiring.map((c) => {
                  const days = daysUntil(c.end_date);
                  return (
                    <tr key={c.id}>
                      <td><Link to={`/contracts/${c.id}`}>{c.title}</Link></td>
                      <td>{formatDate(c.end_date)}</td>
                      <td className={days !== null && days <= 30 ? "warn" : "muted"}>{days} days</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>

        <div className="card span-2">
          <h3>Pipeline</h3>
          <div className="pipeline">
            {Object.entries(summary.by_status).map(([status, count]) => (
              <Link key={status} to={`/contracts?status=${status}`} className="pipeline-item">
                <StatusBadge status={status as keyof Summary["by_status"]} />
                <span className="pipeline-count">{count}</span>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
