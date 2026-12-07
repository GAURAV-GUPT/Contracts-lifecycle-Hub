import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import type { Api } from "../api/client";
import { ApiProvider } from "../api/ApiContext";
import type { Contract, User } from "../api/types";
import { ContractDetailPage } from "./ContractDetailPage";
import { NewContractPage } from "./NewContractPage";

const owner: User = { id: 1, email: "r@x.com", full_name: "Rita Requester", role: "requester" };

const draft: Contract = {
  id: 7, title: "Acme MSA", contract_type: "msa", status: "draft", value: "60000.00", currency: "GBP",
  start_date: "2026-01-01", end_date: "2027-01-01", owner, counterparty: null, auto_renew: false,
  renewal_term_months: 12, notice_period_days: 30, approval_round: 0, esign_envelope_id: null, signed_at: null,
  created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z", approval_steps: [],
  versions: [{ id: 1, version_no: 1, filename: "msa.pdf", content_type: "application/pdf", size_bytes: 2048,
               created_at: "2026-01-01T00:00:00Z", uploaded_by: owner }],
};

function renderAt(path: string, api: Partial<Api>, user: User = owner) {
  return render(
    <ApiProvider api={api as Api}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/contracts/new" element={<NewContractPage />} />
          <Route path="/contracts/:id" element={<ContractDetailPage user={user} />} />
        </Routes>
      </MemoryRouter>
    </ApiProvider>,
  );
}

describe("NewContractPage", () => {
  it("creates the contract and opens it", async () => {
    const createContract = vi.fn().mockResolvedValue({ ...draft, versions: [] });
    const api = {
      listCounterparties: vi.fn().mockResolvedValue([]),
      createContract,
      getContract: vi.fn().mockResolvedValue(draft),
      listObligations: vi.fn().mockResolvedValue([]),
      audit: vi.fn().mockResolvedValue([]),
    };
    renderAt("/contracts/new", api);

    await userEvent.type(screen.getByLabelText("Title"), "Acme MSA");
    await userEvent.selectOptions(screen.getByLabelText("Type"), "msa");
    await userEvent.type(screen.getByLabelText("Value"), "60000");
    await userEvent.click(screen.getByRole("button", { name: "Create contract" }));

    expect(createContract).toHaveBeenCalledWith(
      expect.objectContaining({ title: "Acme MSA", contract_type: "msa", value: "60000", currency: "GBP" }),
    );
    expect(await screen.findByRole("heading", { name: "Acme MSA" })).toBeInTheDocument();
  });
});

describe("ContractDetailPage", () => {
  it("shows draft actions to the owner and submits for approval", async () => {
    const submitted = { ...draft, status: "pending_approval" as const, approval_round: 1, approval_steps: [
      { id: 21, round: 1, step_order: 1, role: "legal" as const, status: "pending" as const,
        approver: null, comments: null, decided_at: null },
    ] };
    const getContract = vi.fn().mockResolvedValueOnce(draft).mockResolvedValue(submitted);
    const submit = vi.fn().mockResolvedValue(submitted);
    renderAt("/contracts/7", { getContract, submit, listObligations: vi.fn().mockResolvedValue([]),
                               audit: vi.fn().mockResolvedValue([]) });

    expect(await screen.findByRole("heading", { name: "Acme MSA" })).toBeInTheDocument();
    expect(screen.getByText("msa.pdf")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Terminate" })).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Submit for approval" }));
    expect(submit).toHaveBeenCalledWith(7);
    expect(await screen.findByText(/Waiting for Legal approval/)).toBeInTheDocument();
  });

  it("surfaces API errors from actions", async () => {
    const { ApiError } = await import("../api/client");
    renderAt("/contracts/7", {
      getContract: vi.fn().mockResolvedValue({ ...draft, versions: [] }),
      submit: vi.fn().mockRejectedValue(new ApiError(409, "Upload a contract document before submitting for approval")),
      listObligations: vi.fn().mockResolvedValue([]),
      audit: vi.fn().mockResolvedValue([]),
    });
    await userEvent.click(await screen.findByRole("button", { name: "Submit for approval" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Upload a contract document");
  });
});
