"use client";
import { use } from "react";

import { IssuesSection } from "@/components/issues/issues-section";
import { TeamShell } from "@/components/layout/team-shell";
import { MeetingBanner } from "@/components/meeting/meeting-banner";
import { RecentMeetings } from "@/components/meeting/recent-meetings";
import { RocksSection } from "@/components/rocks/rocks-section";
import { ScorecardSection } from "@/components/scorecard/scorecard-section";
import { TodosSection } from "@/components/todos/todos-section";

export default function TeamPage({ params }: { params: Promise<{ teamId: string }> }) {
  const { teamId } = use(params);
  return (
    <TeamShell teamId={teamId} headerExtra={(team) => <MeetingBanner team={team} />}>
      {(team, me) => (
        <div className="grid gap-4">
          <div className="flex items-baseline justify-between">
            <h1 className="text-2xl font-semibold tracking-tight" data-testid="team-name">
              {team.name}
            </h1>
            <p className="text-sm text-muted-foreground">
              Today {team.calendar.today} · {team.calendar.timezone}
            </p>
          </div>
          <ScorecardSection teamId={team.id} canWrite={team.can_write} />
          <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
            <IssuesSection team={team} currentUserId={me.user.id} />
            <div className="grid content-start gap-4">
              <TodosSection team={team} />
              <RocksSection teamId={team.id} />
              <RecentMeetings team={team} />
            </div>
          </div>
        </div>
      )}
    </TeamShell>
  );
}
