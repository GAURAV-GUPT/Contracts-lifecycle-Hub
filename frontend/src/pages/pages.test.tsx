import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import type { Api } from "../api/client";
import { ApiError } from "../api/client";
import type { ContractListItem, User } from "../api/types";
import { ApiProvider } from "../api/ApiContext";
import { ContractListPage } from "./ContractListPage";
import { LoginPage } from "./LoginPage";

const owner: User = { id: 1, email: "r@x.com", full_name: "Rita Requester", role: "requester" };
const rows: ContractListItem[] = [
  { id: 1, title: "Acme NDA", contract_type: "nda", status: "draft", value: null, currency: "GBP",
    start_date: null, end_date: null, owner, counterparty: null },
  { id: 2, title: "Globex MSA", contract_type: "msa", status: "active", value: "120000.00", currency: "GBP",
    start_date: "2026-01-01", end_date: "2027-01-01", owner, counterparty: null },
];

function renderWithApi(ui: React.ReactElement, api: Partial<Api>) {
  return render(
    <ApiProvider api={api as Api}>
      <MemoryRouter>{ui}</MemoryRouter>
    </ApiProvider>,
  );
}

describe("ContractListPage", () => {
  it("shows contracts with status and formatted value", async () => {
    const listContracts = vi.fn().mockResolvedValue(rows);
    renderWithApi(<ContractListPage />, { listContracts });

    expect(await screen.findByRole("link", { name: "Acme NDA" })).toHaveAttribute("href", "/contracts/1");
    expect(screen.getByText("Globex MSA")).toBeInTheDocument();
    expect(screen.getByText("£120,000.00")).toBeInTheDocument();
    expect(within(screen.getByRole("table")).getByText("Active")).toHaveClass("badge");
  });

  it("re-queries when the status filter changes", async () => {
    const listContracts = vi.fn().mockResolvedValue(rows);
    renderWithApi(<ContractListPage />, { listContracts });
    await screen.findByText("Acme NDA");

    await userEvent.selectOptions(screen.getByLabelText("Status"), "active");
    await waitFor(() =>
      expect(listContracts).toHaveBeenLastCalledWith(expect.objectContaining({ status: "active" })),
    );
  });

  it("shows an empty state", async () => {
    renderWithApi(<ContractListPage />, { listContracts: vi.fn().mockResolvedValue([]) });
    expect(await screen.findByText(/No contracts found/)).toBeInTheDocument();
  });
});

describe("LoginPage", () => {
  it("calls onLogin with the entered credentials", async () => {
    const onLogin = vi.fn().mockResolvedValue(undefined);
    render(<LoginPage onLogin={onLogin} />);
    await userEvent.type(screen.getByLabelText("Email"), "legal@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "pw");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(onLogin).toHaveBeenCalledWith("legal@example.com", "pw");
  });

  it("shows the error when sign-in fails", async () => {
    const onLogin = vi.fn().mockRejectedValue(new ApiError(401, "Incorrect email or password"));
    render(<LoginPage onLogin={onLogin} />);
    await userEvent.type(screen.getByLabelText("Email"), "x@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "bad");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password");
  });
});
