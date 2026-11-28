"""Issues (IDS list): create, prioritize, solve, and spawn To-Dos."""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from sqlalchemy import select, update

from app.db.models import Issue, Measurable, Todo
from app.domain.rules import order_issues
from app.schemas import IssueOut, IssueSourceOut, TodoOut
from app.services.authz import Actor
from app.services.context import ServiceContext
from app.services.errors import Conflict, Invalid, NotFound
from app.services.ids import new_id

TODO_DUE_IN_DAYS = 7


class IssueService:
    def __init__(self, ctx: ServiceContext) -> None:
        self.ctx = ctx

    # ------------------------------------------------------------ read models
    async def _to_out(self, issues: list[Issue]) -> list[IssueOut]:
        if not issues:
            return []
        s = self.ctx.session
        m_ids = {i.source_measurable_id for i in issues if i.source_measurable_id}
        names = (
            dict((await s.execute(select(Measurable.id, Measurable.name).where(Measurable.id.in_(m_ids)))).all())
            if m_ids
            else {}
        )
        todo_rows = (
            await s.execute(select(Todo.source_issue_id, Todo.id).where(Todo.source_issue_id.in_([i.id for i in issues])))
        ).all()
        todos: dict[str, list[str]] = defaultdict(list)
        for issue_id, todo_id in todo_rows:
            todos[issue_id].append(todo_id)
        out = []
        for i in issues:
            source = (
                IssueSourceOut(
                    measurable_id=i.source_measurable_id,
                    measurable_name=names.get(i.source_measurable_id, i.source_measurable_id),
                    week_start=i.source_week_start,
                )
                if i.source_measurable_id
                else None
            )
            out.append(
                IssueOut(
                    id=i.id, title=i.title, owner=await self.ctx.user_ref(i.owner_id), priority=i.priority,
                    created_at=i.created_at, solved_at=i.solved_at, resolution_note=i.resolution_note,
                    source=source, todo_ids=sorted(todos[i.id]), version=i.version,
                )
            )
        return out

    async def issue_out_by_id(self, issue_id: str) -> IssueOut:
        issue = await self.ctx.session.get(Issue, issue_id, populate_existing=True)
        assert issue is not None
        return (await self._to_out([issue]))[0]

    async def _issue(self, team_id: str, issue_id: str, *, for_update: bool = False) -> Issue:
        stmt = select(Issue).where(Issue.id == issue_id, Issue.team_id == team_id)
        if for_update:
            stmt = stmt.with_for_update()
        issue = await self.ctx.session.scalar(stmt.execution_options(populate_existing=True))
        if issue is None:
            raise NotFound("Issue not found")
        return issue

    async def list(self, actor: Actor, team_id: str, *, solved: bool) -> list[IssueOut]:
        await self.ctx.policy.readable_team(actor, team_id)
        stmt = select(Issue).where(Issue.team_id == team_id)
        if solved:
            stmt = stmt.where(Issue.solved_at.is_not(None)).order_by(Issue.solved_at.desc(), Issue.id)
            return await self._to_out(list((await self.ctx.session.scalars(stmt)).all()))
        stmt = stmt.where(Issue.solved_at.is_(None))
        return await self._to_out(order_issues((await self.ctx.session.scalars(stmt)).all()))

    # ----------------------------------------------------------------- writes
    async def create(self, actor: Actor, team_id: str, title: str, priority: int | None) -> IssueOut:
        await self.ctx.policy.writable_team(actor, team_id)
        issue = Issue(id=new_id("i"), team_id=team_id, title=title.strip(), owner_id=actor.id, priority=priority, created_at=self.ctx.now())
        self.ctx.session.add(issue)
        self.ctx.audit(actor, team_id, "issue.create", "issue", issue.id, {"title": issue.title, "priority": priority})
        await self.ctx.session.commit()
        await self.ctx.notify(team_id, "issues")
        return (await self._to_out([issue]))[0]

    async def set_priority(
        self, actor: Actor, team_id: str, issue_id: str, priority: int | None, expected_version: int | None
    ) -> IssueOut:
        await self.ctx.policy.writable_team(actor, team_id)
        await self._issue(team_id, issue_id)
        stmt = update(Issue).where(Issue.id == issue_id, Issue.solved_at.is_(None))
        if expected_version is not None:
            stmt = stmt.where(Issue.version == expected_version)
        result = await self.ctx.session.execute(
            stmt.values(priority=priority, version=Issue.version + 1).returning(Issue.id)
        )
        if result.scalar_one_or_none() is None:
            raise Conflict("Issue was changed by someone else or is already solved", resource="issue")
        self.ctx.audit(actor, team_id, "issue.priority", "issue", issue_id, {"priority": priority})
        await self.ctx.session.commit()
        await self.ctx.notify(team_id, "issues")
        return await self.issue_out_by_id(issue_id)

    async def solve(self, actor: Actor, team_id: str, issue_id: str, note: str) -> IssueOut:
        await self.ctx.policy.writable_team(actor, team_id)
        issue = await self._issue(team_id, issue_id, for_update=True)
        if issue.solved_at is not None:
            raise Conflict("Issue is already solved")
        issue.solved_at = self.ctx.now()
        issue.resolution_note = note.strip()
        issue.version += 1
        self.ctx.audit(actor, team_id, "issue.solve", "issue", issue_id, {"note": issue.resolution_note})
        await self.ctx.session.commit()
        await self.ctx.notify(team_id, "issues", "scorecard")
        return await self.issue_out_by_id(issue_id)

    async def add_todo(self, actor: Actor, team_id: str, issue_id: str, title: str, owner_id: str) -> TodoOut:
        team = await self.ctx.policy.writable_team(actor, team_id)
        await self._issue(team_id, issue_id)
        if owner_id not in await self.ctx.policy.eligible_owner_ids(team_id):
            raise Invalid("Owner must be an Admin or Team Member of this team", field="owner_id")
        cal = await self.ctx.calendar(team.company_id)
        now = self.ctx.now()
        todo = Todo(
            id=new_id("t"), team_id=team_id, title=title.strip(), owner_id=owner_id,
            due_date=cal.local_date(now) + timedelta(days=TODO_DUE_IN_DAYS),
            done_at=None, source_issue_id=issue_id, created_at=now,
        )
        self.ctx.session.add(todo)
        self.ctx.audit(actor, team_id, "todo.create", "todo", todo.id, {"issue_id": issue_id, "owner_id": owner_id})
        await self.ctx.session.commit()
        await self.ctx.notify(team_id, "todos", "issues")
        from app.services.todos import TodoService

        return await TodoService(self.ctx).todo_out(todo, cal)
