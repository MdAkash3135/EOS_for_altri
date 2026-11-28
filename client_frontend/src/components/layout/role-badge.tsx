import { Badge } from "@/components/ui/badge";
import type { Role } from "@/lib/api/types";

const LABEL: Record<Role, string> = { admin: "Admin", team_member: "Team Member", observer: "Observer" };

export function RoleBadge({ role }: { role: Role }) {
  return <Badge variant={role === "observer" ? "outline" : role === "admin" ? "default" : "secondary"}>{LABEL[role]}</Badge>;
}
