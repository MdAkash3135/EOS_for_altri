"use client";
import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { tokenStore } from "./api/client";
import { api } from "./api/endpoints";
import type { Me } from "./api/types";
import { qk, useMe } from "./queries";

/** Redirects to /login when there is no token; returns the signed-in user. */
export function useRequireAuth(): { me: Me | undefined; ready: boolean } {
  const router = useRouter();
  const [hasToken, setHasToken] = useState<boolean | null>(null);
  useEffect(() => {
    const ok = !!tokenStore.get();
    setHasToken(ok);
    if (!ok) router.replace("/login");
  }, [router]);
  const me = useMe();
  return { me: hasToken ? me.data : undefined, ready: !!hasToken && me.isSuccess };
}

export function useLogin() {
  const qc = useQueryClient();
  return useCallback(
    async (email: string) => {
      const { token } = await api.login(email);
      tokenStore.set(token);
      qc.clear();
      return qc.fetchQuery({ queryKey: qk.me, queryFn: api.me });
    },
    [qc],
  );
}

export function useLogout() {
  const qc = useQueryClient();
  const router = useRouter();
  return useCallback(() => {
    tokenStore.clear();
    qc.clear();
    router.replace("/login");
  }, [qc, router]);
}
