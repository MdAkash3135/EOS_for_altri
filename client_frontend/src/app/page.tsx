"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { useRequireAuth } from "@/lib/auth";

export default function Home() {
  const router = useRouter();
  const { me } = useRequireAuth();
  useEffect(() => {
    if (me?.teams.length) router.replace(`/teams/${me.teams[0].id}`);
  }, [me, router]);
  return <div className="p-10 text-muted-foreground">Loading…</div>;
}
