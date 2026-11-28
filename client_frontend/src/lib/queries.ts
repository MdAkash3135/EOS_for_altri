// Server state lives in TanStack Query. Query keys are centralised so the
// real-time channel can invalidate exactly what changed.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { ApiError } from "./api/client";
import { api } from "./api/endpoints";
import type { MeetingState, Section } from "./api/types";

export const qk = {
  me: ["me"] as const,
  team: (teamId: string) => ["team", teamId] as const,
  scorecard: (teamId: string) => ["team", teamId, "scorecard"] as const,
  issues: (teamId: string, state: "open" | "solved") => ["team", teamId, "issues", state] as const,
  todos: (teamId: string) => ["team", teamId, "todos"] as const,
  rocks: (teamId: string) => ["team", teamId, "rocks"] as const,
  meetings: (teamId: string) => ["team", teamId, "meetings"] as const,
  activeMeeting: (teamId: string) => ["team", teamId, "meeting", "active"] as const,
  meeting: (teamId: string, id: string) => ["team", teamId, "meeting", id] as const,
  summary: (teamId: string, id: string) => ["team", teamId, "summary", id] as const,
};

/** Maps a real-time "invalidate" resource name to the query keys it covers. */
export function keysForResource(teamId: string, resource: string): readonly unknown[][] {
  switch (resource) {
    case "scorecard":
      return [[...qk.scorecard(teamId)]];
    case "issues":
      return [["team", teamId, "issues"]];
    case "todos":
      return [[...qk.todos(teamId)]];
    case "meetings":
      return [[...qk.meetings(teamId)]];
    default:
      return [["team", teamId]];
  }
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) return e.message;
  if (e instanceof Error) return e.message;
  return "Something went wrong";
}

const onError = (e: unknown) => toast.error(errorMessage(e));

// ----------------------------------------------------------------- queries
export const useMe = () => useQuery({ queryKey: qk.me, queryFn: api.me });
export const useTeam = (teamId: string) => useQuery({ queryKey: qk.team(teamId), queryFn: () => api.team(teamId), retry: false });
export const useScorecard = (teamId: string) => useQuery({ queryKey: qk.scorecard(teamId), queryFn: () => api.scorecard(teamId) });
export const useIssues = (teamId: string, state: "open" | "solved" = "open") =>
  useQuery({ queryKey: qk.issues(teamId, state), queryFn: () => api.issues(teamId, state) });
export const useTodos = (teamId: string) => useQuery({ queryKey: qk.todos(teamId), queryFn: () => api.todos(teamId) });
export const useRocks = (teamId: string) => useQuery({ queryKey: qk.rocks(teamId), queryFn: () => api.rocks(teamId) });
export const useMeetings = (teamId: string) => useQuery({ queryKey: qk.meetings(teamId), queryFn: () => api.meetings(teamId) });
export const useActiveMeeting = (teamId: string) =>
  useQuery({ queryKey: qk.activeMeeting(teamId), queryFn: () => api.activeMeeting(teamId) });
export const useMeeting = (teamId: string, id: string) =>
  useQuery({ queryKey: qk.meeting(teamId, id), queryFn: () => api.meeting(teamId, id) });
export const useMeetingSummary = (teamId: string, id: string, enabled = true) =>
  useQuery({ queryKey: qk.summary(teamId, id), queryFn: () => api.meetingSummary(teamId, id), enabled });

// --------------------------------------------------------------- mutations
function useTeamMutation<TVars, TData>(teamId: string, fn: (vars: TVars) => Promise<TData>, invalidate: string[]) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => invalidate.forEach((r) => keysForResource(teamId, r).forEach((k) => qc.invalidateQueries({ queryKey: k }))),
    onError,
  });
}

export const useSetScore = (teamId: string) =>
  useTeamMutation(
    teamId,
    async (v: { measurableId: string; week: string; value: number | null }): Promise<void> => {
      if (v.value === null) await api.clearScore(teamId, v.measurableId, v.week);
      else await api.setScore(teamId, v.measurableId, v.week, v.value);
    },
    ["scorecard"],
  );

export const useMakeIssue = (teamId: string) =>
  useTeamMutation(teamId, (v: { measurableId: string; week: string }) => api.makeIssue(teamId, v.measurableId, v.week), ["issues", "scorecard"]);

export const useCreateIssue = (teamId: string) =>
  useTeamMutation(teamId, (v: { title: string; priority: number | null }) => api.createIssue(teamId, v.title, v.priority), ["issues"]);

export const useSetPriority = (teamId: string) =>
  useTeamMutation(teamId, (v: { issueId: string; priority: number | null }) => api.setPriority(teamId, v.issueId, v.priority), ["issues"]);

export const useSolveIssue = (teamId: string) =>
  useTeamMutation(teamId, (v: { issueId: string; note: string }) => api.solveIssue(teamId, v.issueId, v.note), ["issues", "scorecard"]);

export const useAddTodo = (teamId: string) =>
  useTeamMutation(teamId, (v: { issueId: string; title: string; ownerId: string }) => api.addTodo(teamId, v.issueId, v.title, v.ownerId), ["todos", "issues"]);

export const useSetTodoDone = (teamId: string) =>
  useTeamMutation(teamId, (v: { todoId: string; done: boolean }) => api.setTodoDone(teamId, v.todoId, v.done), ["todos"]);

/** Meeting commands write the returned state straight into the cache. */
export function useMeetingCommand<TVars>(teamId: string, fn: (vars: TVars) => Promise<MeetingState>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (state) => applyMeetingState(qc, state),
    onError,
  });
}

export function applyMeetingState(qc: ReturnType<typeof useQueryClient>, state: MeetingState) {
  const current = qc.getQueryData<MeetingState>(qk.meeting(state.team_id, state.id));
  // Ignore out-of-order frames.
  if (current && current.version > state.version) return;
  qc.setQueryData(qk.meeting(state.team_id, state.id), state);
  qc.setQueryData(qk.activeMeeting(state.team_id), state.status === "active" ? state : null);
}

export const useStartMeeting = (teamId: string) => useMeetingCommand(teamId, () => api.startMeeting(teamId));
export const useAdvanceMeeting = (teamId: string, id: string) =>
  useMeetingCommand(teamId, (from: Section) => api.advanceMeeting(teamId, id, from));
export const useEndMeeting = (teamId: string, id: string) => useMeetingCommand(teamId, () => api.endMeeting(teamId, id));
export const useRateMeeting = (teamId: string, id: string) =>
  useMeetingCommand(teamId, (rating: number) => api.rateMeeting(teamId, id, rating));
