"""Level 10 Meeting endpoints. Every control action returns the new state and
also broadcasts it to the team's WebSocket channel."""

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict

from app.api.deps import ActorDep, CtxDep
from app.schemas import MeetingListItemOut, MeetingStateOut, MeetingSummaryOut, RatingIn, Section
from app.services.meetings import MeetingService

router = APIRouter(prefix="/teams/{team_id}/meetings", tags=["meetings"])


class AdvanceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Optional guard against a double click advancing twice.
    from_section: Section | None = None


@router.get("", response_model=list[MeetingListItemOut], summary="Ended meetings")
async def list_meetings(team_id: str, actor: ActorDep, ctx: CtxDep) -> list[MeetingListItemOut]:
    return await MeetingService(ctx).list_ended(actor, team_id)


@router.get("/active", response_model=MeetingStateOut | None)
async def active_meeting(team_id: str, actor: ActorDep, ctx: CtxDep) -> MeetingStateOut | None:
    return await MeetingService(ctx).active(actor, team_id)


@router.post("", response_model=MeetingStateOut, status_code=status.HTTP_201_CREATED, summary="Start; caller becomes facilitator")
async def start_meeting(team_id: str, actor: ActorDep, ctx: CtxDep) -> MeetingStateOut:
    return await MeetingService(ctx).start(actor, team_id)


@router.get("/{meeting_id}", response_model=MeetingStateOut)
async def get_meeting(team_id: str, meeting_id: str, actor: ActorDep, ctx: CtxDep) -> MeetingStateOut:
    return await MeetingService(ctx).get(actor, team_id, meeting_id)


@router.post("/{meeting_id}/join", response_model=MeetingStateOut)
async def join_meeting(team_id: str, meeting_id: str, actor: ActorDep, ctx: CtxDep) -> MeetingStateOut:
    return await MeetingService(ctx).join(actor, team_id, meeting_id)


@router.post("/{meeting_id}/advance", response_model=MeetingStateOut)
async def advance_meeting(team_id: str, meeting_id: str, actor: ActorDep, ctx: CtxDep, body: AdvanceIn | None = None) -> MeetingStateOut:
    return await MeetingService(ctx).advance(actor, team_id, meeting_id, body.from_section if body else None)


@router.post("/{meeting_id}/end", response_model=MeetingStateOut)
async def end_meeting(team_id: str, meeting_id: str, actor: ActorDep, ctx: CtxDep) -> MeetingStateOut:
    return await MeetingService(ctx).end(actor, team_id, meeting_id)


@router.put("/{meeting_id}/rating", response_model=MeetingStateOut)
async def rate_meeting(team_id: str, meeting_id: str, body: RatingIn, actor: ActorDep, ctx: CtxDep) -> MeetingStateOut:
    return await MeetingService(ctx).rate(actor, team_id, meeting_id, body.rating)


@router.get("/{meeting_id}/summary", response_model=MeetingSummaryOut)
async def meeting_summary(team_id: str, meeting_id: str, actor: ActorDep, ctx: CtxDep) -> MeetingSummaryOut:
    return await MeetingService(ctx).summary(actor, team_id, meeting_id)
