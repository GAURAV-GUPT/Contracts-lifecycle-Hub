import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { ApprovalStep, Contract, User } from "../api/types";
import { ApprovalPanel } from "./ApprovalPanel";
import { StatusBadge } from "./StatusBadge";

const legal: User = { id: 2, email: "legal@x.com", full_name: "Lena Legal", role: "legal" };
const finance: User = { id: 3, email: "fin@x.com", full_name: "Finn Finance", role: "finance" };

const steps: ApprovalStep[] = [
  { id: 11, round: 1, step_order: 1, role: "legal", status: "pending", approver: null, comments: null, decided_at: null },
  { id: 12, round: 1, step_order: 2, role: "finance", status: "pending", approver: null, comments: null, decided_at: null },
];

const contract = {
  id: 1, status: "pending_approval", approval_round: 1, approval_steps: steps,
} as unknown as Contract;

describe("StatusBadge", () => {
  it("renders a human label and a status class", () => {
    render(<StatusBadge status="pending_approval" />);
    const badge = screen.getByText("Pending approval");
    expect(badge).toHaveClass("badge", "status-pending_approval");
  });
});

describe("ApprovalPanel", () => {
  it("lists the chain in order", () => {
    render(<ApprovalPanel contract={contract} user={finance} onDecide={vi.fn()} />);
    const items = screen.getAllByRole("listitem").map((li) => li.textContent);
    expect(items[0]).toMatch(/Legal/);
    expect(items[1]).toMatch(/Finance/);
  });

  it("lets the current approver approve", async () => {
    const onDecide = vi.fn().mockResolvedValue(undefined);
    render(<ApprovalPanel contract={contract} user={legal} onDecide={onDecide} />);
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));
    expect(onDecide).toHaveBeenCalledWith(11, "approve", "");
  });

  it("requires a comment to reject", async () => {
    const onDecide = vi.fn().mockResolvedValue(undefined);
    render(<ApprovalPanel contract={contract} user={legal} onDecide={onDecide} />);
    const reject = screen.getByRole("button", { name: "Reject" });
    expect(reject).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Comments"), "Liability cap missing");
    await userEvent.click(reject);
    expect(onDecide).toHaveBeenCalledWith(11, "reject", "Liability cap missing");
  });

  it("tells later approvers who they are waiting for", () => {
    render(<ApprovalPanel contract={contract} user={finance} onDecide={vi.fn()} />);
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
    expect(screen.getByText(/Waiting for Legal/)).toBeInTheDocument();
  });
});
