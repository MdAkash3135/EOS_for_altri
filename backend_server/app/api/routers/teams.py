"""Team page resources: scorecard, issues, to-dos, rocks."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Query, Response, status
from sqlalchemy import select

from app.api.deps import ActorDep, CtxDep
from app.db.models import Membership, User
from app.schemas import (
    CalendarOut,
    IssueCreateIn,
    IssueOut,
    IssuePatchIn,
    IssueSolveIn,
    MakeIssueOut,
    RocksOut,
    ScoreCellOut,
    ScorecardOut,
    ScoreIn,
    TeamDetailOut,
    TeamMemberOut,
    TodoCreateIn,
    TodoListOut,
    TodoOut,
    TodoPatchIn,
)
from app.services.issues import IssueService
from app.services.rocks import RockService
from app.services.scorecard import ScorecardService
from app.services.todos import TodoService

router = APIRouter(prefix="/teams", tags=["teams"])


@router.get("/{team_id}", response_model=TeamDetailOut)
async def get_team(team_id: str, actor: ActorDep, ctx: CtxDep) -> TeamDetailOut:
    team = await ctx.policy.readable_team(actor, team_id)
    cal = await ctx.calendar(team.company_id)
    now = ctx.now()
    members = (
        await ctx.session.execute(
            select(User.id, User.name, User.role).join(Membership, Membership.user_id == User.id).where(Membership.team_id == team_id).order_by(User.name)
        )
    ).all()
    return TeamDetailOut(
        id=team.id, name=team.name,
        members=[TeamMemberOut(id=m.id, name=m.name, role=m.role) for m in members],
        eligible_owner_ids=sorted(await ctx.policy.eligible_owner_ids(team_id)),
        calendar=CalendarOut(
            now=now, timezone=cal.tz.key, today=cal.local_date(now), current_week=cal.week_of(now),
            last_closed_week=cal.last_closed_week(now), current_quarter=cal.current_quarter(now),
        ),
        can_write=actor.can_write,
    )


# ------------------------------------------------------------------ scorecard
@router.get("/{team_id}/scorecard", response_model=ScorecardOut)
async def get_scorecard(team_id: str, actor: ActorDep, ctx: CtxDep) -> ScorecardOut:
    return await ScorecardService(ctx).get(actor, team_id)


@router.put("/{team_id}/scorecard/{measurable_id}/weeks/{week_start}", response_model=ScoreCellOut)
async def put_score(team_id: str, measurable_id: str, week_start: date, body: ScoreIn, actor: ActorDep, ctx: CtxDep) -> ScoreCellOut:
    return await ScorecardService(ctx).set_score(actor, team_id, measurable_id, week_start, body.value, body.expected_version)


@router.delete("/{team_id}/scorecard/{measurable_id}/weeks/{week_start}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_score(team_id: str, measurable_id: str, week_start: date, actor: ActorDep, ctx: CtxDep) -> Response:
    await ScorecardService(ctx).clear_score(actor, team_id, measurable_id, week_start)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{team_id}/scorecard/{measurable_id}/weeks/{week_start}/issue",
    response_model=MakeIssueOut,
    summary="Make it an Issue (idempotent: returns the existing unsolved Issue)",
    responses={201: {"description": "Issue created"}, 200: {"description": "Existing unsolved Issue returned"}},
)
async def make_issue(team_id: str, measurable_id: str, week_start: date, actor: ActorDep, ctx: CtxDep, response: Response) -> MakeIssueOut:
    result = await ScorecardService(ctx).make_issue(actor, team_id, measurable_id, week_start)
    response.status_code = status.HTTP_201_CREATED if result.created else status.HTTP_200_OK
    return result


# --------------------------------------------------------------------- issues
@router.get("/{team_id}/issues", response_model=list[IssueOut], summary="Unsolved Issues in Issue order, or solved ones")
async def list_issues(
    team_id: str, actor: ActorDep, ctx: CtxDep, state: Literal["open", "solved"] = Query("open")
) -> list[IssueOut]:
    return await IssueService(ctx).list(actor, team_id, solved=state == "solved")


@router.post("/{team_id}/issues", response_model=IssueOut, status_code=status.HTTP_201_CREATED)
async def create_issue(team_id: str, body: IssueCreateIn, actor: ActorDep, ctx: CtxDep) -> IssueOut:
    return await IssueService(ctx).create(actor, team_id, body.title, body.priority)


@router.patch("/{team_id}/issues/{issue_id}", response_model=IssueOut, summary="Set priority (null clears it)")
async def patch_issue(team_id: str, issue_id: str, body: IssuePatchIn, actor: ActorDep, ctx: CtxDep) -> IssueOut:
    return await IssueService(ctx).set_priority(actor, team_id, issue_id, body.priority, body.expected_version)


@router.post("/{team_id}/issues/{issue_id}/solve", response_model=IssueOut)
async def solve_issue(team_id: str, issue_id: str, body: IssueSolveIn, actor: ActorDep, ctx: CtxDep) -> IssueOut:
    return await IssueService(ctx).solve(actor, team_id, issue_id, body.note)


@router.post("/{team_id}/issues/{issue_id}/todos", response_model=TodoOut, status_code=status.HTTP_201_CREATED)
async def add_issue_todo(team_id: str, issue_id: str, body: TodoCreateIn, actor: ActorDep, ctx: CtxDep) -> TodoOut:
    return await IssueService(ctx).add_todo(actor, team_id, issue_id, body.title, body.owner_id)


# ---------------------------------------------------------------------- todos
@router.get("/{team_id}/todos", response_model=TodoListOut)
async def list_todos(team_id: str, actor: ActorDep, ctx: CtxDep) -> TodoListOut:
    return await TodoService(ctx).list(actor, team_id)


@router.patch("/{team_id}/todos/{todo_id}", response_model=TodoOut, summary="Mark done or undo")
async def patch_todo(team_id: str, todo_id: str, body: TodoPatchIn, actor: ActorDep, ctx: CtxDep) -> TodoOut:
    return await TodoService(ctx).set_done(actor, team_id, todo_id, body.done)


# ---------------------------------------------------------------------- rocks
@router.get("/{team_id}/rocks", response_model=RocksOut)
async def list_rocks(team_id: str, actor: ActorDep, ctx: CtxDep) -> RocksOut:
    return await RockService(ctx).list(actor, team_id)
