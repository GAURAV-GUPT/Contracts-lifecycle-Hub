import type { ContractStatus, StepStatus } from "../api/types";
import { humanize } from "../lib/format";

export function StatusBadge({ status }: { status: ContractStatus | StepStatus }) {
  return <span className={`badge status-${status}`}>{humanize(status)}</span>;
}
