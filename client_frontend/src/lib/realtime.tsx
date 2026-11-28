"use client";
// One WebSocket per open team. It only pushes; writes go through REST.
// On (re)connect the server's "hello" frame carries the current meeting
// state and we refetch everything, so refreshes and network blips recover.
import { useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";

import { tokenStore, wsBaseUrl } from "./api/client";
import type { TeamEvent } from "./api/types";
import { applyMeetingState, keysForResource, qk } from "./queries";

type ConnectionState = "connecting" | "online" | "offline";

interface TeamChannel {
  state: ConnectionState;
  onlineUserIds: string[];
}

const ChannelContext = createContext<TeamChannel>({ state: "connecting", onlineUserIds: [] });

export function TeamChannelProvider({ teamId, children }: { teamId: string; children: ReactNode }) {
  const qc = useQueryClient();
  const [state, setState] = useState<ConnectionState>("connecting");
  const [onlineUserIds, setOnline] = useState<string[]>([]);
  const retry = useRef(0);

  useEffect(() => {
    let socket: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let heartbeat: ReturnType<typeof setInterval> | undefined;
    let closed = false;

    const handle = (event: TeamEvent) => {
      switch (event.type) {
        case "hello":
          setOnline(event.online_user_ids);
          qc.setQueryData(qk.activeMeeting(teamId), event.meeting);
          if (event.meeting) applyMeetingState(qc, event.meeting);
          qc.invalidateQueries({ queryKey: ["team", teamId] });
          break;
        case "meeting":
          applyMeetingState(qc, event.meeting);
          if (event.meeting.status === "ended") {
            qc.invalidateQueries({ queryKey: qk.summary(teamId, event.meeting.id) });
          }
          break;
        case "invalidate":
          event.resources.forEach((r) => keysForResource(teamId, r).forEach((k) => qc.invalidateQueries({ queryKey: k })));
          break;
        case "presence":
          setOnline(event.online_user_ids);
          break;
        case "resync":
          qc.invalidateQueries({ queryKey: ["team", teamId] });
          break;
      }
    };

    const connect = () => {
      const token = tokenStore.get();
      if (!token) return;
      setState("connecting");
      socket = new WebSocket(`${wsBaseUrl()}/api/teams/${encodeURIComponent(teamId)}/events?token=${encodeURIComponent(token)}`);
      socket.onopen = () => {
        if (closed) return;
        retry.current = 0;
        setState("online");
        heartbeat = setInterval(() => socket?.readyState === WebSocket.OPEN && socket.send("ping"), 15000);
      };
      socket.onmessage = (msg) => !closed && handle(JSON.parse(msg.data) as TeamEvent);
      socket.onclose = () => {
        clearInterval(heartbeat);
        if (closed) return; // a socket from an unmounted effect: ignore it
        setState("offline");
        const delay = Math.min(5000, 300 * 2 ** retry.current++);
        timer = setTimeout(connect, delay);
      };
    };

    connect();
    return () => {
      closed = true;
      clearTimeout(timer);
      clearInterval(heartbeat);
      socket?.close();
    };
  }, [teamId, qc]);

  return <ChannelContext.Provider value={{ state, onlineUserIds }}>{children}</ChannelContext.Provider>;
}

export const useTeamChannel = () => useContext(ChannelContext);
