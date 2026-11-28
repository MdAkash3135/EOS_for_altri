"use client";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { Issue, TeamDetail } from "@/lib/api/types";
import { formatDate } from "@/lib/format";
import { useAddTodo, useSolveIssue } from "@/lib/queries";

interface DialogProps {
  issue: Issue | null;
  onClose: () => void;
  team: TeamDetail;
}

export function SolveIssueDialog({ issue, onClose, team }: DialogProps) {
  const [note, setNote] = useState("");
  const solve = useSolveIssue(team.id);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!issue || !note.trim()) return;
    solve.mutate(
      { issueId: issue.id, note: note.trim() },
      {
        onSuccess: () => {
          toast.success("Issue solved");
          setNote("");
          onClose();
        },
      },
    );
  };
  return (
    <Dialog open={!!issue} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <form onSubmit={submit} className="grid gap-4">
          <DialogHeader>
            <DialogTitle>Solve issue</DialogTitle>
            <DialogDescription>{issue?.title}</DialogDescription>
          </DialogHeader>
          <div className="grid gap-2">
            <Label htmlFor="solve-note">Resolution note (required)</Label>
            <Textarea id="solve-note" autoFocus required value={note} onChange={(e) => setNote(e.target.value)} placeholder="What did we decide?" />
          </div>
          <DialogFooter>
            <Button type="submit" disabled={!note.trim() || solve.isPending}>
              Mark solved
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function AddTodoDialog({ issue, onClose, team, defaultOwnerId }: DialogProps & { defaultOwnerId: string }) {
  const owners = team.members.filter((m) => team.eligible_owner_ids.includes(m.id));
  const initialOwner = team.eligible_owner_ids.includes(defaultOwnerId) ? defaultOwnerId : (owners[0]?.id ?? "");
  const [title, setTitle] = useState("");
  const [ownerId, setOwnerId] = useState(initialOwner);
  const add = useAddTodo(team.id);
  const due = new Date(`${team.calendar.today}T00:00:00Z`);
  due.setUTCDate(due.getUTCDate() + 7);
  const dueIso = due.toISOString().slice(0, 10);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!issue || !title.trim() || !ownerId) return;
    add.mutate(
      { issueId: issue.id, title: title.trim(), ownerId },
      {
        onSuccess: () => {
          toast.success("To-Do added");
          setTitle("");
          onClose();
        },
      },
    );
  };
  return (
    <Dialog open={!!issue} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <form onSubmit={submit} className="grid gap-4">
          <DialogHeader>
            <DialogTitle>Add To-Do</DialogTitle>
            <DialogDescription>For: {issue?.title}</DialogDescription>
          </DialogHeader>
          <div className="grid gap-2">
            <Label htmlFor="todo-title">Title</Label>
            <Input id="todo-title" autoFocus required maxLength={300} value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="todo-owner">Owner</Label>
            <select id="todo-owner" className="h-8 rounded-lg border bg-background px-2 text-sm" value={ownerId} onChange={(e) => setOwnerId(e.target.value)}>
              {owners.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name}
                </option>
              ))}
            </select>
          </div>
          <p className="text-xs text-muted-foreground">Due in 7 days: {formatDate(dueIso, { weekday: "short", month: "short", day: "numeric" })}</p>
          <DialogFooter>
            <Button type="submit" disabled={!title.trim() || add.isPending}>
              Add To-Do
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
