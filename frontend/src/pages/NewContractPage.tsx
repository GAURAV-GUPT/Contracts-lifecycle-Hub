import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useApi } from "../api/ApiContext";
import type { ContractInput, ContractType, Counterparty } from "../api/types";
import { CONTRACT_TYPE_LABELS } from "../lib/format";

const EMPTY: ContractInput = {
  title: "", contract_type: "nda", counterparty_id: null, value: "", currency: "GBP",
  start_date: "", end_date: "", auto_renew: false, renewal_term_months: 12, notice_period_days: 30,
};

export function NewContractPage() {
  const api = useApi();
  const navigate = useNavigate();
  const [form, setForm] = useState<ContractInput>(EMPTY);
  const [counterparties, setCounterparties] = useState<Counterparty[]>([]);
  const [newCounterparty, setNewCounterparty] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.listCounterparties().then(setCounterparties).catch(() => setCounterparties([]));
  }, [api]);

  const set = <K extends keyof ContractInput>(key: K, value: ContractInput[K]) =>
    setForm((f) => ({ ...f, [key]: value }));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      let counterpartyId = form.counterparty_id;
      if (newCounterparty.trim()) {
        counterpartyId = (await api.createCounterparty({ name: newCounterparty.trim() })).id;
      }
      const payload: ContractInput = {
        ...form,
        counterparty_id: counterpartyId || null,
        value: form.value || null,
        start_date: form.start_date || null,
        end_date: form.end_date || null,
      };
      const created = await api.createContract(payload);
      navigate(`/contracts/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create contract");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <div className="page-header"><h2>New contract</h2></div>
      <form className="card form-grid" onSubmit={submit}>
        <label htmlFor="title">Title</label>
        <input id="title" required value={form.title} onChange={(e) => set("title", e.target.value)} />

        <label htmlFor="type">Type</label>
        <select id="type" value={form.contract_type}
                onChange={(e) => set("contract_type", e.target.value as ContractType)}>
          {Object.entries(CONTRACT_TYPE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>

        <label htmlFor="counterparty">Counterparty</label>
        <div className="row">
          <select id="counterparty" value={form.counterparty_id ?? ""}
                  onChange={(e) => set("counterparty_id", e.target.value ? Number(e.target.value) : null)}>
            <option value="">— select —</option>
            {counterparties.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <input aria-label="New counterparty name" placeholder="…or add new" value={newCounterparty}
                 onChange={(e) => setNewCounterparty(e.target.value)} />
        </div>

        <label htmlFor="value">Value</label>
        <div className="row">
          <input id="value" inputMode="decimal" pattern="\d+(\.\d{1,2})?" value={form.value ?? ""}
                 onChange={(e) => set("value", e.target.value)} />
          <select aria-label="Currency" value={form.currency} onChange={(e) => set("currency", e.target.value)}>
            {["GBP", "EUR", "USD", "INR"].map((c) => <option key={c}>{c}</option>)}
          </select>
        </div>

        <label htmlFor="start">Start date</label>
        <input id="start" type="date" value={form.start_date ?? ""} onChange={(e) => set("start_date", e.target.value)} />

        <label htmlFor="end">End date</label>
        <input id="end" type="date" value={form.end_date ?? ""} onChange={(e) => set("end_date", e.target.value)} />

        <label htmlFor="notice">Notice period (days)</label>
        <input id="notice" type="number" min={0} value={form.notice_period_days}
               onChange={(e) => set("notice_period_days", Number(e.target.value))} />

        <label htmlFor="autorenew">Auto-renew</label>
        <div className="row">
          <input id="autorenew" type="checkbox" checked={form.auto_renew}
                 onChange={(e) => set("auto_renew", e.target.checked)} />
          {form.auto_renew && (
            <>
              <span>every</span>
              <input aria-label="Renewal term (months)" type="number" min={1} className="narrow"
                     value={form.renewal_term_months}
                     onChange={(e) => set("renewal_term_months", Number(e.target.value))} />
              <span>months</span>
            </>
          )}
        </div>

        {error && <div role="alert" className="error span-2">{error}</div>}
        <div className="span-2 row">
          <button className="primary" type="submit" disabled={busy}>Create contract</button>
          <button type="button" onClick={() => navigate(-1)}>Cancel</button>
        </div>
      </form>
    </section>
  );
}
