"use client";
import { Check, Plus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { STATUS_CELL, STATUS_LABEL } from "@/components/layout/status";
import type { ScoreCell as Cell } from "@/lib/api/types";
import { formatNumber } from "@/lib/format";
import { useMakeIssue, useSetScore } from "@/lib/queries";
import { cn } from "@/lib/utils";

interface Props {
  teamId: string;
  measurableId: string;
  measurableName: string;
  cell: Cell;
  canWrite: boolean;
  highlight?: boolean;
}

/** One scorecard cell: inline edit (Enter/blur saves, Esc cancels) and
 * "Make it an Issue" on off-track cells. */
export function ScoreCell({ teamId, measurableId, measurableName, cell, canWrite, highlight }: Props) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const setScore = useSetScore(teamId);
  const makeIssue = useMakeIssue(teamId);

  const begin = () => {
    if (!canWrite) return;
    setDraft(cell.value === null ? "" : String(cell.value));
    setEditing(true);
  };

  const commit = () => {
    setEditing(false);
    const trimmed = draft.trim();
    const next = trimmed === "" ? null : Number(trimmed);
    if (next !== null && !Number.isFinite(next)) return toast.error("Enter a number");
    if (next === cell.value) return;
    setScore.mutate({ measurableId, week: cell.week_start, value: next });
  };

  const onMakeIssue = () =>
    makeIssue.mutate(
      { measurableId, week: cell.week_start },
      { onSuccess: (r) => toast.success(r.created ? `Issue created: ${r.issue.title}` : "Already on the Issues list") },
    );

  const label = `${measurableName}, week of ${cell.week_start}: ${cell.value ?? "no score"} (${STATUS_LABEL[cell.status]})`;

  return (
    <td className={cn("px-1 py-1.5", highlight && "bg-amber-50/70")}>
      <div
        className={cn("group relative flex h-9 min-w-16 items-center justify-center rounded-md text-sm ring-1 ring-inset tabular-nums", STATUS_CELL[cell.status])}
        data-testid={`cell-${measurableId}-${cell.week_start}`}
        data-status={cell.status}
      >
        {editing ? (
          <input
            autoFocus
            inputMode="decimal"
            aria-label={`Score for ${measurableName}, week of ${cell.week_start}`}
            className="h-full w-full rounded-md bg-background px-1 text-center outline-none ring-2 ring-ring"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onBlur={commit}
            onKeyDown={(e) => {
              if (e.key === "Enter") e.currentTarget.blur();
              if (e.key === "Escape") setEditing(false);
            }}
          />
        ) : (
          <button
            type="button"
            className={cn("h-full w-full rounded-md px-1", canWrite ? "cursor-text hover:ring-2 hover:ring-ring/40" : "cursor-default")}
            onClick={begin}
            title={label}
            aria-label={label}
          >
            {setScore.isPending ? "…" : formatNumber(cell.value) || (cell.status === "pending" ? "—" : "∅")}
          </button>
        )}
        {!editing && cell.status === "off_track" && (
          cell.open_issue_id ? (
            <span
              className="absolute -top-2 -right-2 flex size-5 items-center justify-center rounded-full bg-slate-700 text-white shadow ring-2 ring-background"
              title="Already on the Issues list"
              aria-label="Already on the Issues list"
              data-testid={`has-issue-${measurableId}-${cell.week_start}`}
            >
              <Check className="size-3" strokeWidth={3} />
            </span>
          ) : canWrite ? (
            <button
              type="button"
              onClick={onMakeIssue}
              disabled={makeIssue.isPending}
              data-testid={`make-issue-${measurableId}-${cell.week_start}`}
              className="absolute -top-2.5 -right-2.5 z-10 flex size-6 cursor-pointer items-center justify-center rounded-full bg-red-600 text-white shadow-md ring-2 ring-background transition hover:scale-110 hover:bg-red-700 focus-visible:outline-none focus-visible:ring-red-300 disabled:cursor-wait disabled:opacity-60"
              title="Make it an Issue"
              aria-label={`Make it an Issue: ${measurableName}, week of ${cell.week_start}`}
            >
              <Plus className="size-3.5" strokeWidth={3} />
            </button>
          ) : null
        )}
      </div>
    </td>
  );
}
