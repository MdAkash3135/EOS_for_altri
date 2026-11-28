"use client";
import type { ReactNode } from "react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError } from "@/lib/api/client";
import type { Me, TeamDetail } from "@/lib/api/types";
import { useRequireAuth } from "@/lib/auth";
import { useTeam } from "@/lib/queries";
import { TeamChannelProvider } from "@/lib/realtime";

import { AppHeader } from "./app-header";

interface Props {
  teamId: string;
  headerExtra?: (team: TeamDetail, me: Me) => ReactNode;
  children: (team: TeamDetail, me: Me) => ReactNode;
}

/** Auth + team access + live channel, shared by the Team and Meeting pages. */
export function TeamShell({ teamId, headerExtra, children }: Props) {
  const { me, ready } = useRequireAuth();
  const team = useTeam(teamId);

  if (!ready || !me) return <div className="p-10 text-muted-foreground">Loading…</div>;
  if (team.error) {
    const err = team.error as ApiError;
    return (
      <main className="mx-auto max-w-lg p-10">
        <Card>
          <CardHeader>
            <CardTitle>{err.status === 403 ? "No access to this team" : err.status === 404 ? "Team not found" : "Something went wrong"}</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3 text-sm">
            <p data-testid="team-error">{err.message}</p>
            {me.teams[0] && (
              <a className="underline" href={`/teams/${me.teams[0].id}`}>
                Go to {me.teams[0].name}
              </a>
            )}
          </CardContent>
        </Card>
      </main>
    );
  }
  if (!team.data) return <div className="p-10 text-muted-foreground">Loading team…</div>;

  return (
    <TeamChannelProvider teamId={teamId}>
      <AppHeader me={me} teamId={teamId}>
        {headerExtra?.(team.data, me)}
      </AppHeader>
      <main className="mx-auto max-w-[1400px] p-4">{children(team.data, me)}</main>
    </TeamChannelProvider>
  );
}
