"use client";
import { useEffect, useMemo, useState } from "react";

import type { MeetingState } from "@/lib/api/types";

/** Section time derived from the server: we compute the offset between the
 * server clock (server_now) and this browser once per state frame, then tick
 * locally. Every browser therefore shows the same time, whatever its clock. */
export function useServerTimer(state: MeetingState | undefined) {
  const [now, setNow] = useState(() => Date.now());
  // Recomputed synchronously whenever a new server frame arrives.
  const offset = useMemo(() => (state ? new Date(state.server_now).getTime() - Date.now() : 0), [state]);

  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, []);

  if (!state || state.status !== "active" || !state.section_started_at || !state.section) {
    return { elapsed: 0, limit: 0, remaining: 0, overTime: false };
  }
  const limit = (state.agenda.find((a) => a.key === state.section)?.minutes ?? 0) * 60;
  const elapsed = Math.max(0, (now + offset - new Date(state.section_started_at).getTime()) / 1000);
  return { elapsed, limit, remaining: limit - elapsed, overTime: elapsed > limit };
}
