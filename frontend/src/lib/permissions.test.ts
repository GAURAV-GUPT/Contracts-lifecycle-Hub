import { describe, expect, it } from "vitest";
import type { ApprovalStep, Contract, ContractStatus, Role, User } from "../api/types";
import { canDecide, contractActions, currentStep } from "./permissions";

const user = (id: number, role: Role): User => ({ id, email: `${role}@x.com`, full_name: role, role });
const owner = user(1, "requester");
const legal = user(2, "legal");
const finance = user(3, "finance");
const admin = user(4, "admin");
const stranger = user(5, "requester");

const step = (over: Partial<ApprovalStep>): ApprovalStep => ({
  id: 1, round: 1, step_order: 1, role: "legal", status: "pending",
  approver: null, comments: null, decided_at: null, ...over,
});

function contract(status: ContractStatus, over: Partial<Contract> = {}): Contract {
  return {
    id: 10, title: "MSA", contract_type: "msa", status, value: "1000.00", currency: "GBP",
    start_date: null, end_date: null, owner, counterparty: null, auto_renew: false,
    renewal_term_months: 12, notice_period_days: 30, approval_round: 1, esign_envelope_id: null,
    signed_at: null, created_at: "", updated_at: "", versions: [], approval_steps: [], ...over,
  };
}

describe("contractActions", () => {
  it("owner of a draft can edit, upload and submit", () => {
    expect(contractActions(contract("draft"), owner)).toEqual(["edit", "upload", "submit"]);
  });

  it("legal can upload redlines to a draft but not submit someone else's contract", () => {
    expect(contractActions(contract("draft"), legal)).toEqual(["upload"]);
  });

  it("owner or legal can send an approved contract for signature", () => {
    expect(contractActions(contract("approved"), owner)).toEqual(["sign"]);
    expect(contractActions(contract("approved"), legal)).toEqual(["sign"]);
    expect(contractActions(contract("approved"), finance)).toEqual([]);
  });

  it("only legal or admin can terminate an active contract", () => {
    expect(contractActions(contract("active"), owner)).toEqual([]);
    expect(contractActions(contract("active"), legal)).toEqual(["terminate"]);
    expect(contractActions(contract("active"), admin)).toEqual(["terminate"]);
  });

  it("admin can do everything the status allows", () => {
    expect(contractActions(contract("draft"), admin)).toEqual(["edit", "upload", "submit"]);
  });

  it("nobody can act on terminal contracts", () => {
    expect(contractActions(contract("expired"), admin)).toEqual([]);
    expect(contractActions(contract("draft"), stranger)).toEqual([]);
  });
});

describe("approval helpers", () => {
  const chain = contract("pending_approval", {
    approval_steps: [
      step({ id: 1, round: 1, status: "rejected" }),
      step({ id: 2, round: 2, step_order: 1, role: "legal", status: "approved" }),
      step({ id: 3, round: 2, step_order: 2, role: "finance", status: "pending" }),
    ],
    approval_round: 2,
  });

  it("currentStep is the first pending step of the current round", () => {
    expect(currentStep(chain)?.id).toBe(3);
    expect(currentStep(contract("draft"))).toBeUndefined();
  });

  it("canDecide only for the matching role (or admin)", () => {
    expect(canDecide(chain, finance)).toBe(true);
    expect(canDecide(chain, admin)).toBe(true);
    expect(canDecide(chain, legal)).toBe(false);
  });
});
