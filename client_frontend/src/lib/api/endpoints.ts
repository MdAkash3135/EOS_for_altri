// One function per REST endpoint. Components never build URLs themselves.
import { request } from "./client";
import type {
  Issue, Me, MeetingListItem, MeetingState, MeetingSummary, Rocks, ScoreCell, Scorecard, Section,
  TeamDetail, Todo, TodoList, User,
} from "./types";

const t = (teamId: string) => `/teams/${encodeURIComponent(teamId)}`;

export const api = {
  loginUsers: () => request<User[]>("GET", "/auth/users"),
  login: (email: string) => request<{ token: string; user: User }>("POST", "/auth/login", { email }),
  me: () => request<Me>("GET", "/me"),

  team: (teamId: string) => request<TeamDetail>("GET", t(teamId)),

  scorecard: (teamId: string) => request<Scorecard>("GET", `${t(teamId)}/scorecard`),
  setScore: (teamId: string, measurableId: string, week: string, value: number) =>
    request<ScoreCell>("PUT", `${t(teamId)}/scorecard/${measurableId}/weeks/${week}`, { value }),
  clearScore: (teamId: string, measurableId: string, week: string) =>
    request<void>("DELETE", `${t(teamId)}/scorecard/${measurableId}/weeks/${week}`),
  makeIssue: (teamId: string, measurableId: string, week: string) =>
    request<{ issue: Issue; created: boolean }>("POST", `${t(teamId)}/scorecard/${measurableId}/weeks/${week}/issue`),

  issues: (teamId: string, state: "open" | "solved") => request<Issue[]>("GET", `${t(teamId)}/issues?state=${state}`),
  createIssue: (teamId: string, title: string, priority: number | null) =>
    request<Issue>("POST", `${t(teamId)}/issues`, { title, priority }),
  setPriority: (teamId: string, issueId: string, priority: number | null) =>
    request<Issue>("PATCH", `${t(teamId)}/issues/${issueId}`, { priority }),
  solveIssue: (teamId: string, issueId: string, note: string) =>
    request<Issue>("POST", `${t(teamId)}/issues/${issueId}/solve`, { note }),
  addTodo: (teamId: string, issueId: string, title: string, ownerId: string) =>
    request<Todo>("POST", `${t(teamId)}/issues/${issueId}/todos`, { title, owner_id: ownerId }),

  todos: (teamId: string) => request<TodoList>("GET", `${t(teamId)}/todos`),
  setTodoDone: (teamId: string, todoId: string, done: boolean) =>
    request<Todo>("PATCH", `${t(teamId)}/todos/${todoId}`, { done }),

  rocks: (teamId: string) => request<Rocks>("GET", `${t(teamId)}/rocks`),

  meetings: (teamId: string) => request<MeetingListItem[]>("GET", `${t(teamId)}/meetings`),
  activeMeeting: (teamId: string) => request<MeetingState | null>("GET", `${t(teamId)}/meetings/active`),
  meeting: (teamId: string, id: string) => request<MeetingState>("GET", `${t(teamId)}/meetings/${id}`),
  startMeeting: (teamId: string) => request<MeetingState>("POST", `${t(teamId)}/meetings`),
  joinMeeting: (teamId: string, id: string) => request<MeetingState>("POST", `${t(teamId)}/meetings/${id}/join`),
  advanceMeeting: (teamId: string, id: string, fromSection: Section) =>
    request<MeetingState>("POST", `${t(teamId)}/meetings/${id}/advance`, { from_section: fromSection }),
  endMeeting: (teamId: string, id: string) => request<MeetingState>("POST", `${t(teamId)}/meetings/${id}/end`),
  rateMeeting: (teamId: string, id: string, rating: number) =>
    request<MeetingState>("PUT", `${t(teamId)}/meetings/${id}/rating`, { rating }),
  meetingSummary: (teamId: string, id: string) => request<MeetingSummary>("GET", `${t(teamId)}/meetings/${id}/summary`),
};
