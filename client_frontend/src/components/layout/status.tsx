import { cn } from "@/lib/utils";
import type { RockStatus, Status } from "@/lib/api/types";

export const STATUS_LABEL: Record<Status | RockStatus, string> = {
  on_track: "On track",
  off_track: "Off track",
  pending: "Pending",
  complete: "Complete",
};

export const STATUS_CELL: Record<Status, string> = {
  on_track: "bg-emerald-50 text-emerald-900 ring-emerald-200",
  off_track: "bg-red-50 text-red-900 ring-red-200",
  pending: "bg-muted text-muted-foreground ring-border",
};

export function StatusPill({ status, className }: { status: Status | RockStatus; className?: string }) {
  const color =
    status === "on_track"
      ? "bg-emerald-100 text-emerald-800"
      : status === "off_track"
        ? "bg-red-100 text-red-800"
        : status === "complete"
          ? "bg-sky-100 text-sky-800"
          : "bg-muted text-muted-foreground";
  return (
    <span className={cn("inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium", color, className)} data-status={status}>
      {STATUS_LABEL[status]}
    </span>
  );
}
