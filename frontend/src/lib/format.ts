export function humanize(value: string): string {
  const text = value.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export const CONTRACT_TYPE_LABELS: Record<string, string> = {
  nda: "NDA", msa: "MSA", sow: "SOW", vendor: "Vendor", employment: "Employment", other: "Other",
};

export function formatMoney(value: string | null, currency: string): string {
  if (value === null || value === "") return "—";
  try {
    return new Intl.NumberFormat("en-GB", { style: "currency", currency }).format(Number(value));
  } catch {
    return `${currency} ${value}`;
  }
}

export function formatDate(value: string | null): string {
  if (!value) return "—";
  return new Date(value).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

export function formatDateTime(value: string | null): string {
  if (!value) return "—";
  return new Date(value).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });
}

export function daysUntil(value: string | null): number | null {
  if (!value) return null;
  const ms = new Date(value + "T00:00:00").getTime() - new Date(new Date().toDateString()).getTime();
  return Math.round(ms / 86_400_000);
}
