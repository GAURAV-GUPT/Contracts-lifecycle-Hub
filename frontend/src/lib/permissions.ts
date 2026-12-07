// UI-side mirror of the backend permission rules. The backend remains the source of truth;
// these only decide which buttons to show.
import type { ApprovalStep, Contract, User } from "../api/types";

export type ContractAction = "edit" | "upload" | "submit" | "sign" | "terminate";

export function contractActions(contract: Contract, user: User): ContractAction[] {
  const isAdmin = user.role === "admin";
  const isOwner = contract.owner.id === user.id;
  const isLegal = user.role === "legal";
  const actions: ContractAction[] = [];

  switch (contract.status) {
    case "draft":
      if (isOwner || isAdmin) actions.push("edit", "upload", "submit");
      else if (isLegal) actions.push("upload");
      break;
    case "approved":
      if (isOwner || isLegal || isAdmin) actions.push("sign");
      break;
    case "active":
      if (isLegal || isAdmin) actions.push("terminate");
      break;
  }
  return actions;
}

export function currentRoundSteps(contract: Contract): ApprovalStep[] {
  return contract.approval_steps
    .filter((s) => s.round === contract.approval_round)
    .sort((a, b) => a.step_order - b.step_order);
}

export function currentStep(contract: Contract): ApprovalStep | undefined {
  if (contract.status !== "pending_approval") return undefined;
  const next = currentRoundSteps(contract).find((s) => s.status !== "approved");
  return next?.status === "pending" ? next : undefined;
}

export function canDecide(contract: Contract, user: User): boolean {
  const step = currentStep(contract);
  return !!step && (user.role === step.role || user.role === "admin");
}
