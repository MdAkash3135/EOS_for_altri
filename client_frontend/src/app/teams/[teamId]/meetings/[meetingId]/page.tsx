"use client";
import { useQueryClient } from "@tanstack/react-query";
import { use, useEffect, useRef } from "react";

import { TeamShell } from "@/components/layout/team-shell";
import { MeetingSummaryView } from "@/components/meeting/meeting-summary";
import { MeetingView } from "@/components/meeting/meeting-view";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api/endpoints";
import type { Me, TeamDetail } from "@/lib/api/types";
import { applyMeetingState, useMeeting } from "@/lib/queries";

function MeetingPageBody({ team, me, meetingId }: { team: TeamDetail; me: Me; meetingId: string }) {
  const meeting = useMeeting(team.id, meetingId);
  const qc = useQueryClient();
  const joined = useRef(false);

  // Opening the page joins the meeting (idempotent on the server).
  useEffect(() => {
    if (joined.current || meeting.data?.status !== "active") return;
    joined.current = true;
    api.joinMeeting(team.id, meetingId).then((s) => applyMeetingState(qc, s)).catch(() => (joined.current = false));
  }, [meeting.data?.status, team.id, meetingId, qc]);

  if (meeting.isError) return <p className="p-10 text-destructive">{(meeting.error as Error).message}</p>;
  if (!meeting.data) return <Skeleton className="h-96" />;
  if (meeting.data.status === "ended") return <MeetingSummaryView team={team} meetingId={meetingId} />;
  return <MeetingView meeting={meeting.data} team={team} me={me} />;
}

export default function MeetingPage({ params }: { params: Promise<{ teamId: string; meetingId: string }> }) {
  const { teamId, meetingId } = use(params);
  return <TeamShell teamId={teamId}>{(team, me) => <MeetingPageBody team={team} me={me} meetingId={meetingId} />}</TeamShell>;
}
