"use client";
import { Play, Users } from "lucide-react";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import type { TeamDetail } from "@/lib/api/types";
import { useActiveMeeting, useStartMeeting } from "@/lib/queries";

export function MeetingBanner({ team }: { team: TeamDetail }) {
  const router = useRouter();
  const active = useActiveMeeting(team.id);
  const start = useStartMeeting(team.id);
  const go = (id: string) => router.push(`/teams/${team.id}/meetings/${id}`);

  if (active.data) {
    return (
      <Button onClick={() => go(active.data!.id)} data-testid="join-meeting" className="bg-emerald-600 text-white hover:bg-emerald-700">
        <Users /> Meeting in progress · Join
      </Button>
    );
  }
  if (!team.can_write) return null;
  return (
    <Button onClick={() => start.mutate(undefined, { onSuccess: (m) => go(m.id) })} disabled={start.isPending || active.isLoading} data-testid="start-meeting">
      <Play /> Start Level 10 Meeting
    </Button>
  );
}
