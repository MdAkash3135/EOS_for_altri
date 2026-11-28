"use client";
import { LogOut } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import type { Me } from "@/lib/api/types";
import { useLogout } from "@/lib/auth";
import { useTeamChannel } from "@/lib/realtime";
import { cn } from "@/lib/utils";

import { RoleBadge } from "./role-badge";

export function AppHeader({ me, teamId, children }: { me: Me; teamId: string; children?: ReactNode }) {
  const router = useRouter();
  const logout = useLogout();
  const { state } = useTeamChannel();
  return (
    <header className="sticky top-0 z-30 border-b bg-background/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-3 px-4 py-2.5">
        <Link href={`/teams/${teamId}`} className="font-semibold tracking-tight">
          Level&nbsp;10
        </Link>
        <label className="flex items-center gap-2 text-sm">
          <span className="sr-only">Team</span>
          <select
            data-testid="team-switcher"
            className="h-8 rounded-lg border bg-background px-2 text-sm"
            value={teamId}
            onChange={(e) => router.push(`/teams/${e.target.value}`)}
          >
            {me.teams.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        </label>
        <div className="flex-1">{children}</div>
        <span
          title={`Live updates: ${state}`}
          className={cn("size-2 rounded-full", state === "online" ? "bg-emerald-500" : state === "connecting" ? "bg-amber-400" : "bg-red-500")}
        />
        <span className="text-sm" data-testid="current-user">
          {me.user.name}
        </span>
        <RoleBadge role={me.user.role} />
        <Button variant="ghost" size="icon-sm" onClick={logout} aria-label="Sign out" title="Sign out">
          <LogOut />
        </Button>
      </div>
    </header>
  );
}
