"use client";
import { ChevronRight } from "lucide-react";

import { StatusPill } from "@/components/layout/status";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDate } from "@/lib/format";
import { useRocks } from "@/lib/queries";
import { cn } from "@/lib/utils";

export function RocksSection({ teamId }: { teamId: string }) {
  const { data, isLoading } = useRocks(teamId);
  return (
    <Card data-testid="rocks">
      <CardHeader>
        <CardTitle>Rocks</CardTitle>
        <CardDescription>{data?.quarter ?? "Current quarter"} · read-only</CardDescription>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <Skeleton className="h-24" />
        ) : (
          <ul className="grid gap-1">
            {data?.rocks.map((r) => (
              <li key={r.id} data-testid={`rock-${r.id}`}>
                <Collapsible>
                  <CollapsibleTrigger className="group flex w-full items-center gap-2 rounded-md px-1 py-1.5 text-left hover:bg-muted">
                    <ChevronRight className="size-4 shrink-0 transition group-data-[panel-open]:rotate-90" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{r.title}</span>
                      <span className="block text-xs text-muted-foreground">{r.owner.name}</span>
                    </span>
                    <span className="w-24">
                      <span className="block h-1.5 overflow-hidden rounded-full bg-muted">
                        <span className="block h-full bg-primary" style={{ width: `${r.progress_percent}%` }} />
                      </span>
                      <span className="block text-right text-[11px] text-muted-foreground tabular-nums">{r.progress_percent}%</span>
                    </span>
                    <StatusPill status={r.status} />
                  </CollapsibleTrigger>
                  <CollapsibleContent>
                    {r.milestones.length === 0 ? (
                      <p className="py-1 pl-7 text-xs text-muted-foreground">No milestones.</p>
                    ) : (
                      <ul className="py-1 pl-7">
                        {r.milestones.map((m) => (
                          <li key={m.id} className="flex items-center gap-2 py-0.5 text-xs">
                            <span className={cn("size-3 rounded-sm border", m.done && "border-emerald-600 bg-emerald-600")} />
                            <span className={cn("flex-1", m.done && "text-muted-foreground line-through")}>{m.title}</span>
                            <span className={cn("tabular-nums", m.past_due ? "font-semibold text-red-600" : "text-muted-foreground")}>
                              {formatDate(m.due_date)}
                              {m.past_due && " · past due"}
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </CollapsibleContent>
                </Collapsible>
              </li>
            ))}
            {data?.rocks.length === 0 && <p className="text-sm text-muted-foreground">No Rocks this quarter.</p>}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
