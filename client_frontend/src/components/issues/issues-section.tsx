"use client";
import { CheckCircle2, ListPlus, Plus } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { Issue, TeamDetail } from "@/lib/api/types";
import { formatDate, formatDateTime } from "@/lib/format";
import { useCreateIssue, useIssues, useSetPriority } from "@/lib/queries";

import { AddTodoDialog, SolveIssueDialog } from "./issue-dialogs";

const PRIORITIES = [5, 4, 3, 2, 1];

function PrioritySelect({ issue, teamId, disabled }: { issue: Issue; teamId: string; disabled: boolean }) {
  const setPriority = useSetPriority(teamId);
  return (
    <select
      aria-label={`Priority for ${issue.title}`}
      className="h-7 w-14 rounded-md border bg-background px-1 text-center text-sm font-semibold disabled:opacity-100"
      value={issue.priority ?? ""}
      disabled={disabled || setPriority.isPending}
      onChange={(e) => setPriority.mutate({ issueId: issue.id, priority: e.target.value === "" ? null : Number(e.target.value) })}
    >
      <option value="">–</option>
      {PRIORITIES.map((p) => (
        <option key={p} value={p}>
          P{p}
        </option>
      ))}
    </select>
  );
}

function NewIssueForm({ teamId }: { teamId: string }) {
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState("");
  const create = useCreateIssue(teamId);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    create.mutate({ title: title.trim(), priority: priority ? Number(priority) : null }, { onSuccess: () => (setTitle(""), setPriority("")) });
  };
  return (
    <form onSubmit={submit} className="flex gap-2">
      <Input aria-label="New issue title" placeholder="Add an issue…" maxLength={300} value={title} onChange={(e) => setTitle(e.target.value)} />
      <select aria-label="New issue priority" className="h-8 rounded-lg border bg-background px-2 text-sm" value={priority} onChange={(e) => setPriority(e.target.value)}>
        <option value="">No priority</option>
        {PRIORITIES.map((p) => (
          <option key={p} value={p}>
            P{p}
          </option>
        ))}
      </select>
      <Button type="submit" disabled={!title.trim() || create.isPending}>
        <Plus /> Add
      </Button>
    </form>
  );
}

interface Props {
  team: TeamDetail;
  currentUserId: string;
}

export function IssuesSection({ team, currentUserId }: Props) {
  const open = useIssues(team.id, "open");
  const [tab, setTab] = useState<string>("open");
  const solved = useIssues(team.id, "solved");
  const [solving, setSolving] = useState<Issue | null>(null);
  const [addingTodo, setAddingTodo] = useState<Issue | null>(null);
  const tz = team.calendar.timezone;
  const canWrite = team.can_write;

  return (
    <Card data-testid="issues">
      <CardHeader>
        <CardTitle>Issues</CardTitle>
        <CardDescription>Work them top to bottom: priority 5 first, oldest first within a priority.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        {canWrite && <NewIssueForm teamId={team.id} />}
        <Tabs value={tab} onValueChange={(v) => setTab(String(v))}>
          <TabsList>
            <TabsTrigger value="open">Open ({open.data?.length ?? "…"})</TabsTrigger>
            <TabsTrigger value="solved">Solved</TabsTrigger>
          </TabsList>
          <TabsContent value="open">
            {open.isLoading ? (
              <Skeleton className="h-32" />
            ) : open.data?.length === 0 ? (
              <p className="py-6 text-center text-sm text-muted-foreground">No open issues 🎉</p>
            ) : (
              <ol className="divide-y" data-testid="issue-list">
                {open.data?.map((issue, idx) => (
                  <li key={issue.id} className="flex flex-wrap items-center gap-3 py-2.5" data-testid={`issue-${issue.id}`}>
                    <span className="w-5 text-right text-xs text-muted-foreground tabular-nums">{idx + 1}</span>
                    <PrioritySelect issue={issue} teamId={team.id} disabled={!canWrite} />
                    <div className="min-w-0 flex-1">
                      <p className="font-medium">{issue.title}</p>
                      <p className="flex flex-wrap items-center gap-x-2 text-xs text-muted-foreground">
                        <span>{issue.owner.name}</span>
                        <span>· {formatDateTime(issue.created_at, tz)}</span>
                        {issue.source && (
                          <Badge variant="outline" className="text-[10px]">
                            {issue.source.measurable_name} · wk {formatDate(issue.source.week_start)}
                          </Badge>
                        )}
                        {issue.todo_ids.length > 0 && <span>· {issue.todo_ids.length} To-Do{issue.todo_ids.length > 1 ? "s" : ""}</span>}
                      </p>
                    </div>
                    {canWrite && (
                      <div className="flex gap-1">
                        <Button size="sm" variant="outline" onClick={() => setAddingTodo(issue)}>
                          <ListPlus /> To-Do
                        </Button>
                        <Button size="sm" onClick={() => setSolving(issue)} data-testid={`solve-${issue.id}`}>
                          <CheckCircle2 /> Solve
                        </Button>
                      </div>
                    )}
                  </li>
                ))}
              </ol>
            )}
          </TabsContent>
          <TabsContent value="solved">
            {solved.isLoading ? (
              <Skeleton className="h-32" />
            ) : (
              <ul className="divide-y">
                {solved.data?.map((issue) => (
                  <li key={issue.id} className="py-2.5">
                    <p className="font-medium">{issue.title}</p>
                    <p className="text-sm">{issue.resolution_note}</p>
                    <p className="text-xs text-muted-foreground">
                      Solved {issue.solved_at && formatDateTime(issue.solved_at, tz)} · {issue.owner.name}
                      {issue.source && ` · ${issue.source.measurable_name}, wk ${formatDate(issue.source.week_start)}`}
                    </p>
                  </li>
                ))}
                {solved.data?.length === 0 && <p className="py-6 text-center text-sm text-muted-foreground">Nothing solved yet.</p>}
              </ul>
            )}
          </TabsContent>
        </Tabs>
      </CardContent>
      <SolveIssueDialog issue={solving} onClose={() => setSolving(null)} team={team} />
      {addingTodo && <AddTodoDialog issue={addingTodo} onClose={() => setAddingTodo(null)} team={team} defaultOwnerId={currentUserId} />}
    </Card>
  );
}
