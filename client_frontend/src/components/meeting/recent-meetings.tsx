"use client";
import Link from "next/link";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { TeamDetail } from "@/lib/api/types";
import { formatDateTime } from "@/lib/format";
import { useMeetings } from "@/lib/queries";

export function RecentMeetings({ team }: { team: TeamDetail }) {
  const { data } = useMeetings(team.id);
  if (!data?.length) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Recent meetings</CardTitle>
      </CardHeader>
      <CardContent>
        <ul className="grid gap-1 text-sm">
          {data.slice(0, 3).map((m) => (
            <li key={m.id}>
              <Link className="flex justify-between rounded px-1 py-1 hover:bg-muted" href={`/teams/${team.id}/meetings/${m.id}`}>
                <span>{formatDateTime(m.started_at, team.calendar.timezone)}</span>
                <span className="text-muted-foreground">{m.rating === null ? "no rating" : `★ ${m.rating.toFixed(1)}`}</span>
              </Link>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
