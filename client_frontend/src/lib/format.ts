// All display formatting in the company time zone.

export function formatDate(isoDate: string, opts: Intl.DateTimeFormatOptions = { month: "short", day: "numeric" }): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-US", { ...opts, timeZone: "UTC" });
}

export function formatDateTime(iso: string, tz: string): string {
  return new Date(iso).toLocaleString("en-US", { timeZone: tz, month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

export function formatNumber(v: number | null | undefined): string {
  if (v === null || v === undefined) return "";
  return Number.isInteger(v) ? String(v) : String(Number(v.toFixed(2)));
}

export function formatGoal(goal: { type: string; value: number | null; min: number | null; max: number | null }, unit: string): string {
  const u = unit === "count" ? "" : ` ${unit}`;
  switch (goal.type) {
    case "at_least":
      return `≥ ${formatNumber(goal.value)}${u}`;
    case "at_most":
      return `≤ ${formatNumber(goal.value)}${u}`;
    case "exactly":
      return `= ${formatNumber(goal.value)}${u}`;
    case "between":
      return `${formatNumber(goal.min)}–${formatNumber(goal.max)}${u}`;
    default:
      return "";
  }
}

export function formatClock(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  const m = Math.floor(s / 60);
  return `${String(m).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}
