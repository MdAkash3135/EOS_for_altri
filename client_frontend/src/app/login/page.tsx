"use client";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { RoleBadge } from "@/components/layout/role-badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api/endpoints";
import { useLogin } from "@/lib/auth";
import { errorMessage } from "@/lib/queries";

export default function LoginPage() {
  const router = useRouter();
  const login = useLogin();
  const users = useQuery({ queryKey: ["login-users"], queryFn: api.loginUsers });
  const [busy, setBusy] = useState<string | null>(null);

  const signIn = async (email: string) => {
    setBusy(email);
    try {
      const me = await login(email);
      router.replace(me.teams.length ? `/teams/${me.teams[0].id}` : "/");
    } catch (e) {
      toast.error(errorMessage(e));
      setBusy(null);
    }
  };

  return (
    <main className="mx-auto flex min-h-screen max-w-xl flex-col justify-center p-6">
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Sign in to Acme Logistics</CardTitle>
          <CardDescription>Demo app: pick a seeded user. No password is needed.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-2">
          {users.isLoading && <p className="text-sm text-muted-foreground">Loading users…</p>}
          {users.isError && <p className="text-sm text-destructive">Can&apos;t reach the API. Is the backend running?</p>}
          {users.data?.map((u) => (
            <button
              key={u.id}
              data-testid={`login-${u.id}`}
              disabled={busy !== null}
              onClick={() => signIn(u.email)}
              className="flex items-center justify-between rounded-lg border bg-background px-4 py-3 text-left transition hover:bg-muted disabled:opacity-60"
            >
              <span>
                <span className="block font-medium">{u.name}</span>
                <span className="block text-xs text-muted-foreground">{u.email}</span>
              </span>
              <RoleBadge role={u.role} />
            </button>
          ))}
        </CardContent>
      </Card>
    </main>
  );
}
