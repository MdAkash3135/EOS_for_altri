"use client";
import type { MeetingState, TeamDetail } from "@/lib/api/types";
import { useRateMeeting } from "@/lib/queries";
import { cn } from "@/lib/utils";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function RatingPanel({ meeting, team, userId, canRate }: { meeting: MeetingState; team: TeamDetail; userId: string; canRate: boolean }) {
  const rate = useRateMeeting(team.id, meeting.id);
  const mine = meeting.ratings.find((r) => r.user_id === userId)?.rating;
  const names = Object.fromEntries(meeting.attendees.map((a) => [a.id, a.name]));
  const raters = meeting.attendees.filter((a) => a.role !== "observer");

  return (
    <Card data-testid="rating-panel">
      <CardHeader>
        <CardTitle>Rate this meeting</CardTitle>
        <CardDescription>
          Average:{" "}
          <span className="font-semibold text-foreground" data-testid="average-rating">
            {meeting.average_rating === null ? "no ratings yet" : meeting.average_rating.toFixed(1)}
          </span>
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        {canRate ? (
          <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Your rating">
            {Array.from({ length: 10 }, (_, i) => i + 1).map((n) => (
              <button
                key={n}
                role="radio"
                aria-checked={mine === n}
                data-testid={`rate-${n}`}
                disabled={rate.isPending}
                onClick={() => rate.mutate(n)}
                className={cn(
                  "size-10 rounded-lg border text-base font-semibold tabular-nums transition",
                  mine === n ? "border-primary bg-primary text-primary-foreground" : "bg-background hover:bg-muted",
                )}
              >
                {n}
              </button>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">Observers don&apos;t rate meetings.</p>
        )}
        <ul className="grid gap-1 text-sm">
          {raters.map((a) => {
            const r = meeting.ratings.find((x) => x.user_id === a.id);
            return (
              <li key={a.id} className="flex justify-between">
                <span>{names[a.id]}</span>
                <span className={cn("tabular-nums", !r && "text-muted-foreground")}>{r ? r.rating : "—"}</span>
              </li>
            );
          })}
        </ul>
      </CardContent>
    </Card>
  );
}
