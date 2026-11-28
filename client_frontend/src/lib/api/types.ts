// Mirrors backend_server/app/schemas.py (see /api/docs for the OpenAPI spec).

export type Role = "admin" | "team_member" | "observer";
export type Status = "on_track" | "off_track" | "pending";
export type RockStatus = "on_track" | "off_track" | "complete";
export type Section = "scorecard" | "ids" | "conclude";
export type ISODate = string; // yyyy-mm-dd (company calendar date)
export type ISODateTime = string; // UTC instant

export interface UserRef { id: string; name: string }
export interface User extends UserRef { email: string; role: Role }
export interface Team { id: string; name: string }
export interface Me { user: User; teams: Team[] }
export interface TeamMember extends UserRef { role: Role }

export interface CalendarInfo {
  now: ISODateTime;
  timezone: string;
  today: ISODate;
  current_week: ISODate;
  last_closed_week: ISODate;
  current_quarter: string;
}

export interface TeamDetail {
  id: string;
  name: string;
  members: TeamMember[];
  eligible_owner_ids: string[];
  calendar: CalendarInfo;
  can_write: boolean;
}

export interface Goal { type: "at_least" | "at_most" | "between" | "exactly"; value: number | null; min: number | null; max: number | null }
export interface ScoreCell { week_start: ISODate; value: number | null; status: Status; version: number | null; open_issue_id: string | null }
export interface MeasurableRow { id: string; name: string; unit: string; owner: UserRef; goal: Goal; cells: ScoreCell[] }
export interface Scorecard { team_id: string; weeks: ISODate[]; current_week: ISODate; last_closed_week: ISODate; measurables: MeasurableRow[] }

export interface Issue {
  id: string;
  title: string;
  owner: UserRef;
  priority: number | null;
  created_at: ISODateTime;
  solved_at: ISODateTime | null;
  resolution_note: string | null;
  source: { measurable_id: string; measurable_name: string; week_start: ISODate } | null;
  todo_ids: string[];
  version: number;
}

export interface Todo {
  id: string;
  title: string;
  owner: UserRef;
  due_date: ISODate;
  done_at: ISODateTime | null;
  created_at: ISODateTime;
  overdue: boolean;
  source: { issue_id: string; issue_title: string } | null;
}
export interface Completion { week_start: ISODate; due: number; done: number; rate_percent: number | null; meets_target: boolean | null }
export interface TodoList { todos: Todo[]; last_closed_week_completion: Completion }

export interface Milestone { id: string; title: string; due_date: ISODate; done: boolean; past_due: boolean }
export interface Rock { id: string; title: string; owner: UserRef; quarter: string; status: RockStatus; seeded_status: RockStatus; progress_percent: number; milestones: Milestone[] }
export interface Rocks { quarter: string; rocks: Rock[] }

export interface AgendaItem { key: Section; label: string; minutes: number }
export interface MeetingState {
  id: string;
  team_id: string;
  status: "active" | "ended";
  facilitator: UserRef;
  started_at: ISODateTime;
  ended_at: ISODateTime | null;
  section: Section | null;
  section_started_at: ISODateTime | null;
  section_elapsed_seconds: number | null;
  section_over_time: boolean;
  server_now: ISODateTime;
  agenda: AgendaItem[];
  attendees: TeamMember[];
  ratings: { user_id: string; rating: number }[];
  average_rating: number | null;
  scorecard_week: ISODate;
  version: number;
}
export interface MeetingListItem { id: string; started_at: ISODateTime; ended_at: ISODateTime | null; facilitator: UserRef; rating: number | null }
export interface MeetingSummary {
  meeting_id: string;
  team_id: string;
  started_at: ISODateTime;
  ended_at: ISODateTime;
  scorecard_week: ISODate;
  measurable_status: Record<string, Status>;
  measurables: { id: string; name: string; value: number | null; status: Status }[];
  issues_solved: string[];
  issues: { id: string; title: string; resolution_note: string | null }[];
  todos_created: string[];
  todos: { id: string; title: string; owner_id: string; due_date: ISODate }[];
  attendee_ids: string[];
  attendees: UserRef[];
  rating: number | null;
  frozen: boolean;
}

export type TeamEvent =
  | { type: "hello"; online_user_ids: string[]; meeting: MeetingState | null }
  | { type: "meeting"; meeting: MeetingState }
  | { type: "invalidate"; resources: string[] }
  | { type: "presence"; online_user_ids: string[] }
  | { type: "resync" }
  | { type: "ping" };
