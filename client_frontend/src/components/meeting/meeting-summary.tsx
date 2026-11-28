"use client";
import Link from "next/link";

import { StatusPill } from "@/components/layout/status";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { TeamDetail } from "@/lib/api/types";
import { formatDate, formatDateTime, formatNumber } from "@/lib/format";
import { useMeetingSummary } from "@/lib/queries";

export function MeetingSummaryView({ team, meetingId }: { team: TeamDetail; meetingId: string }) {
  const { data, isLoading } = useMeetingSummary(team.id, meetingId);
  if (isLoading || !data) return <Skeleton className="h-96" />;
  const tz = team.calendar.timezone;
  const names = Object.fromEntries([...team.members, ...data.attendees].map((u) => [u.id, u.name]));

  return (
    <div className="mx-auto grid max-w-4xl gap-4" data-testid="meeting-summary">
      <div>
        <h1 className="text-2xl font-semibold">Meeting summary</h1>
        <p className="text-sm text-muted-foreground">
          {team.name} · {formatDateTime(data.started_at, tz)} – {formatDateTime(data.ended_at, tz)} ·{" "}
          <Link className="underline" href={`/teams/${team.id}`}>
            back to team
          </Link>
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Rating</CardTitle>
          </CardHeader>
          <CardContent className="text-4xl font-semibold tabular-nums" data-testid="summary-rating">
            {data.rating === null ? "—" : data.rating.toFixed(1)}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Attendees ({data.attendee_ids.length})</CardTitle>
          </CardHeader>
          <CardContent className="text-sm">{data.attendees.map((a) => a.name).join(", ")}</CardContent>
        </Card>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Scorecard · week of {formatDate(data.scorecard_week)}</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="divide-y text-sm">
            {data.measurables.map((m) => (
              <li key={m.id} className="flex items-center justify-between py-1.5">
                <span>{m.name}</span>
                <span className="flex items-center gap-3">
                  <span className="tabular-nums text-muted-foreground">{formatNumber(m.value) || "no score"}</span>
                  <StatusPill status={m.status} />
                </span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
      <div className="grid gap-4 sm:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Issues solved ({data.issues.length})</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="grid gap-2 text-sm">
              {data.issues.map((i) => (
                <li key={i.id}>
                  <p className="font-medium">{i.title}</p>
                  <p className="text-muted-foreground">{i.resolution_note}</p>
                </li>
              ))}
              {data.issues.length === 0 && <li className="text-muted-foreground">None</li>}
            </ul>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>To-Dos created ({data.todos.length})</CardTitle>
            <CardDescription>Owners and due dates</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="grid gap-2 text-sm">
              {data.todos.map((t) => (
                <li key={t.id}>
                  <p className="font-medium">{t.title}</p>
                  <p className="text-muted-foreground">
                    {names[t.owner_id] ?? t.owner_id} · due {formatDate(t.due_date)}
                  </p>
                </li>
              ))}
              {data.todos.length === 0 && <li className="text-muted-foreground">None</li>}
            </ul>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
