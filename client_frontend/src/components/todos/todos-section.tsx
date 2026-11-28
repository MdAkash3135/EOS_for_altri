"use client";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { TeamDetail, Todo } from "@/lib/api/types";
import { formatDate, formatDateTime } from "@/lib/format";
import { useSetTodoDone, useTodos } from "@/lib/queries";
import { cn } from "@/lib/utils";

function CompletionBadge({ rate, meets }: { rate: number | null; meets: boolean | null }) {
  if (rate === null) return <Badge variant="outline">No To-Dos due</Badge>;
  return (
    <Badge className={cn(meets ? "bg-emerald-600 text-white" : "bg-red-600 text-white")} data-testid="todo-completion">
      {rate}% {meets ? "≥" : "<"} 90%
    </Badge>
  );
}

function TodoRow({ todo, teamId, canWrite, tz }: { todo: Todo; teamId: string; canWrite: boolean; tz: string }) {
  const setDone = useSetTodoDone(teamId);
  const done = !!todo.done_at;
  return (
    <li className="flex items-start gap-3 py-2" data-testid={`todo-${todo.id}`}>
      <input
        type="checkbox"
        className="mt-1 size-4 accent-emerald-600"
        checked={done}
        disabled={!canWrite || setDone.isPending}
        onChange={(e) => setDone.mutate({ todoId: todo.id, done: e.target.checked })}
        aria-label={`Mark ${todo.title} ${done ? "not done" : "done"}`}
      />
      <div className="min-w-0 flex-1">
        <p className={cn("text-sm font-medium", done && "text-muted-foreground line-through")}>{todo.title}</p>
        <p className="text-xs text-muted-foreground">
          {todo.owner.name} · due {formatDate(todo.due_date, { weekday: "short", month: "short", day: "numeric" })}
          {done && todo.done_at && ` · done ${formatDateTime(todo.done_at, tz)}`}
          {todo.source && ` · from “${todo.source.issue_title}”`}
        </p>
      </div>
      {todo.overdue && <Badge variant="destructive">Overdue</Badge>}
    </li>
  );
}

export function TodosSection({ team, onlyIds, title = "To-Dos" }: { team: TeamDetail; onlyIds?: (t: Todo) => boolean; title?: string }) {
  const { data, isLoading } = useTodos(team.id);
  const [showDone, setShowDone] = useState(false);
  const all = data?.todos.filter(onlyIds ?? (() => true)) ?? [];
  const visible = onlyIds ? all : all.filter((t) => showDone || !t.done_at);
  const c = data?.last_closed_week_completion;

  return (
    <Card data-testid="todos">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {c && !onlyIds && (
          <CardDescription>
            Week of {formatDate(c.week_start)}: {c.done}/{c.due} done
          </CardDescription>
        )}
        {c && !onlyIds && (
          <CardAction>
            <CompletionBadge rate={c.rate_percent} meets={c.meets_target} />
          </CardAction>
        )}
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <Skeleton className="h-32" />
        ) : (
          <>
            <ul className="divide-y">
              {visible.map((t) => (
                <TodoRow key={t.id} todo={t} teamId={team.id} canWrite={team.can_write} tz={team.calendar.timezone} />
              ))}
            </ul>
            {visible.length === 0 && <p className="py-4 text-center text-sm text-muted-foreground">Nothing here.</p>}
            {!onlyIds && (
              <button className="mt-2 text-xs text-muted-foreground underline" onClick={() => setShowDone((v) => !v)}>
                {showDone ? "Hide done" : `Show done (${all.filter((t) => t.done_at).length})`}
              </button>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}
