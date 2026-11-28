"use client";
import { ChevronRight, Flag, Timer } from "lucide-react";

import { IssuesSection } from "@/components/issues/issues-section";
import { ScorecardSection } from "@/components/scorecard/scorecard-section";
import { TodosSection } from "@/components/todos/todos-section";
import { Button } from "@/components/ui/button";
import type { Me, MeetingState, TeamDetail } from "@/lib/api/types";
import { formatClock } from "@/lib/format";
import { useAdvanceMeeting, useEndMeeting } from "@/lib/queries";
import { useTeamChannel } from "@/lib/realtime";
import { cn } from "@/lib/utils";

import { RatingPanel } from "./rating-panel";
import { useServerTimer } from "./use-server-timer";

function Agenda({ meeting }: { meeting: MeetingState }) {
  const idx = meeting.agenda.findIndex((a) => a.key === meeting.section);
  return (
    <ol className="flex items-center gap-1" aria-label="Agenda">
      {meeting.agenda.map((a, i) => (
        <li key={a.key} className="flex items-center gap-1">
          <span
            aria-current={i === idx ? "step" : undefined}
            className={cn(
              "rounded-full px-3 py-1 text-sm",
              i === idx ? "bg-primary font-semibold text-primary-foreground" : i < idx ? "text-muted-foreground line-through" : "text-muted-foreground",
            )}
          >
            {a.label} <span className="text-xs opacity-75">{a.minutes}m</span>
          </span>
          {i < meeting.agenda.length - 1 && <ChevronRight className="size-4 text-muted-foreground" />}
        </li>
      ))}
    </ol>
  );
}

function SectionTimer({ meeting }: { meeting: MeetingState }) {
  const { elapsed, remaining, overTime, limit } = useServerTimer(meeting);
  return (
    <div
      data-testid="section-timer"
      data-over-time={overTime}
      className={cn("flex items-center gap-2 rounded-xl px-4 py-2 font-mono text-3xl font-semibold tabular-nums", overTime ? "bg-red-600 text-white" : "bg-muted")}
      aria-live="polite"
    >
      <Timer className="size-6" />
      {overTime ? `+${formatClock(elapsed - limit)}` : formatClock(remaining)}
      <span className="font-sans text-xs font-normal">{overTime ? "over time" : "left"}</span>
    </div>
  );
}

function Attendees({ meeting }: { meeting: MeetingState }) {
  const { onlineUserIds } = useTeamChannel();
  return (
    <ul className="flex flex-wrap gap-1.5" aria-label="Attendees" data-testid="attendees">
      {meeting.attendees.map((a) => (
        <li key={a.id} className="flex items-center gap-1.5 rounded-full border bg-background px-2.5 py-0.5 text-xs">
          <span className={cn("size-1.5 rounded-full", onlineUserIds.includes(a.id) ? "bg-emerald-500" : "bg-muted-foreground/40")} />
          {a.name}
          {a.id === meeting.facilitator.id && <span className="text-muted-foreground">· facilitator</span>}
          {a.role === "observer" && <span className="text-muted-foreground">· observer</span>}
        </li>
      ))}
    </ul>
  );
}

export function MeetingView({ meeting, team, me }: { meeting: MeetingState; team: TeamDetail; me: Me }) {
  const advance = useAdvanceMeeting(team.id, meeting.id);
  const end = useEndMeeting(team.id, meeting.id);
  const isFacilitator = meeting.facilitator.id === me.user.id;
  const isLast = meeting.section === "conclude";
  const startedAt = new Date(meeting.started_at).getTime();
  const sectionLabel = meeting.agenda.find((a) => a.key === meeting.section)?.label;

  return (
    <div className="grid gap-4">
      <div className="sticky top-[49px] z-20 grid gap-3 rounded-xl border bg-background p-3 shadow-sm">
        <div className="flex flex-wrap items-center gap-4">
          <div className="min-w-0 flex-1">
            <p className="text-xs uppercase tracking-wide text-muted-foreground">Level 10 Meeting · {team.name}</p>
            <h1 className="text-2xl font-semibold" data-testid="meeting-section" data-section={meeting.section}>
              {sectionLabel}
            </h1>
          </div>
          <SectionTimer meeting={meeting} />
          {isFacilitator ? (
            <div className="flex gap-2">
              {!isLast && (
                <Button size="lg" onClick={() => advance.mutate(meeting.section!)} disabled={advance.isPending} data-testid="advance-meeting">
                  Next section <ChevronRight />
                </Button>
              )}
              <Button
                size="lg"
                variant={isLast ? "default" : "outline"}
                data-testid="end-meeting"
                disabled={end.isPending}
                onClick={() => (isLast || window.confirm("End the meeting now?")) && end.mutate()}
              >
                <Flag /> End meeting
              </Button>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">Facilitated by {meeting.facilitator.name}</p>
          )}
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Agenda meeting={meeting} />
          <Attendees meeting={meeting} />
        </div>
      </div>

      {meeting.section === "scorecard" && <ScorecardSection teamId={team.id} canWrite={team.can_write} focusWeek={meeting.scorecard_week} />}
      {meeting.section === "ids" && (
        <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
          <IssuesSection team={team} currentUserId={me.user.id} />
          <TodosSection team={team} title="New To-Dos this meeting" onlyIds={(t) => new Date(t.created_at).getTime() >= startedAt} />
        </div>
      )}
      {meeting.section === "conclude" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <TodosSection team={team} title="Recap: new To-Dos" onlyIds={(t) => new Date(t.created_at).getTime() >= startedAt} />
          <RatingPanel meeting={meeting} team={team} userId={me.user.id} canRate={me.user.role !== "observer"} />
        </div>
      )}
    </div>
  );
}
