"""To-Dos: list with overdue flags, done/undo, weekly completion rate."""

from __future__ import annotations

from sqlalchemy import select

from app.db.models import Issue, Todo
from app.domain.calendar import CompanyCalendar
from app.domain.rules import is_overdue, todo_completion
from app.schemas import CompletionOut, TodoListOut, TodoOut, TodoSourceOut
from app.services.authz import Actor
from app.services.context import ServiceContext
from app.services.errors import NotFound


class TodoService:
    def __init__(self, ctx: ServiceContext) -> None:
        self.ctx = ctx

    async def todo_out(self, t: Todo, cal: CompanyCalendar, issue_titles: dict[str, str] | None = None) -> TodoOut:
        now = self.ctx.now()
        source = None
        if t.source_issue_id:
            if issue_titles is None:
                issue_titles = {t.source_issue_id: await self.ctx.session.scalar(select(Issue.title).where(Issue.id == t.source_issue_id)) or ""}
            source = TodoSourceOut(issue_id=t.source_issue_id, issue_title=issue_titles.get(t.source_issue_id, ""))
        return TodoOut(
            id=t.id, title=t.title, owner=await self.ctx.user_ref(t.owner_id), due_date=t.due_date, done_at=t.done_at,
            created_at=t.created_at, overdue=is_overdue(t, cal.local_date(now), now), source=source,
        )

    async def list(self, actor: Actor, team_id: str) -> TodoListOut:
        team = await self.ctx.policy.readable_team(actor, team_id)
        cal = await self.ctx.calendar(team.company_id)
        todos = list(
            (await self.ctx.session.scalars(select(Todo).where(Todo.team_id == team_id).order_by(Todo.due_date, Todo.id))).all()
        )
        issue_ids = {t.source_issue_id for t in todos if t.source_issue_id}
        titles = (
            dict((await self.ctx.session.execute(select(Issue.id, Issue.title).where(Issue.id.in_(issue_ids)))).all())
            if issue_ids
            else {}
        )
        now = self.ctx.now()
        week = cal.last_closed_week(now)
        c = todo_completion(todos, week, cal, now)
        completion = CompletionOut(
            week_start=week, due=c.due if c else 0, done=c.done if c else 0,
            rate_percent=c.rate_percent if c else None, meets_target=c.meets_target if c else None,
        )
        return TodoListOut(todos=[await self.todo_out(t, cal, titles) for t in todos], last_closed_week_completion=completion)

    async def set_done(self, actor: Actor, team_id: str, todo_id: str, done: bool) -> TodoOut:
        team = await self.ctx.policy.writable_team(actor, team_id)
        todo = await self.ctx.session.scalar(
            select(Todo).where(Todo.id == todo_id, Todo.team_id == team_id).with_for_update()
        )
        if todo is None:
            raise NotFound("To-Do not found")
        if done and todo.done_at is None:
            todo.done_at = self.ctx.now()
        elif not done:
            todo.done_at = None
        self.ctx.audit(actor, team_id, "todo.done" if done else "todo.undo", "todo", todo_id)
        await self.ctx.session.commit()
        await self.ctx.notify(team_id, "todos")
        return await self.todo_out(todo, await self.ctx.calendar(team.company_id))
