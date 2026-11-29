"use client";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDate, formatGoal } from "@/lib/format";
import { useScorecard } from "@/lib/queries";
import { cn } from "@/lib/utils";

import { ScoreCell } from "./score-cell";

interface Props {
  teamId: string;
  canWrite: boolean;
  /** Week to highlight (the meeting reviews the last closed week). */
  focusWeek?: string;
}

export function ScorecardSection({ teamId, canWrite, focusWeek }: Props) {
  const { data, isLoading } = useScorecard(teamId);
  const focus = focusWeek ?? data?.last_closed_week;

  return (
    <Card data-testid="scorecard">
      <CardHeader>
        <CardTitle>Scorecard</CardTitle>
        <CardDescription>
          Last 13 weeks. {canWrite ? "Click a cell to edit. On an off-track cell, the red + button makes it an Issue; a dark ✓ means it is already on the Issues list." : "Read-only."}
        </CardDescription>
      </CardHeader>
      <CardContent className="overflow-x-auto">
        {isLoading || !data ? (
          <Skeleton className="h-48 w-full" />
        ) : (
          <table className="w-full border-separate border-spacing-0 text-sm">
            <thead>
              <tr className="text-xs text-muted-foreground">
                <th className="sticky left-0 z-20 min-w-52 bg-card pr-3 text-left font-medium">Measurable</th>
                <th className="pr-2 text-left font-medium">Owner</th>
                <th className="pr-2 text-left font-medium">Goal</th>
                {data.weeks.map((w) => (
                  <th
                    key={w}
                    className={cn("px-0.5 pb-1 text-center font-medium whitespace-nowrap", w === focus && "text-amber-700", w === data.current_week && "italic")}
                    title={w === data.current_week ? "Current week" : w === data.last_closed_week ? "Last closed week" : undefined}
                  >
                    {formatDate(w)}
                    {w === data.current_week && <span className="block text-[10px]">now</span>}
                    {w === data.last_closed_week && <span className="block text-[10px]">last week</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.measurables.map((m) => (
                <tr key={m.id}>
                  <td className="sticky left-0 z-20 bg-card py-0.5 pr-3 font-medium">{m.name}</td>
                  <td className="pr-2 whitespace-nowrap text-muted-foreground">{m.owner.name}</td>
                  <td className="pr-2 whitespace-nowrap text-muted-foreground tabular-nums">{formatGoal(m.goal, m.unit)}</td>
                  {m.cells.map((c) => (
                    <ScoreCell
                      key={c.week_start}
                      teamId={teamId}
                      measurableId={m.id}
                      measurableName={m.name}
                      cell={c}
                      canWrite={canWrite}
                      highlight={c.week_start === focus}
                    />
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </CardContent>
    </Card>
  );
}
