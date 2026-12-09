from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from pymongo.asynchronous.database import AsyncDatabase

from trove.auth.service import full_names_of, get_current_user
from trove.core.database import get_database
from trove.meetings import service
from trove.meetings.models import (
    ConfirmRequest,
    DetailsUpdate,
    FreeTimeUpdate,
    MeetingView,
    PickRequest,
    Stretch,
    TimesUpdate,
)
from trove.meetings.service import MeetingRefused
from trove.messaging.service import event, post_note
from trove.notifications.service import notify_free_time_changed, notify_time_picked

router = APIRouter(prefix="/meetings", tags=["Meetings"])


def refused(error: MeetingRefused) -> HTTPException:
    return HTTPException(status_code=error.status_code, detail=error.detail)


async def view(database: AsyncDatabase, checkout: dict, meeting: dict | None, user_id: str) -> MeetingView:
    other = service.other_person(checkout, user_id)
    name = (await full_names_of(database, [other])).get(other) or "a former member"
    now = datetime.now(UTC)
    if meeting:
        # Every write hands back the stored meeting; the author's own free time goes on it here.
        await service.with_free_time(database, [meeting])
    return MeetingView(
        checkout_id=checkout["_id"],
        book_title=checkout["book_title"],
        other_name=name,
        **service.view_parts(
            meeting, checkout, user_id, now, await service.busy_times(database, checkout, now)
        ),
    )


@router.get("/free-time", response_model=list[Stretch])
async def my_free_time(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> list[Stretch]:
    """Your own free time as an author, the same in all your checkouts, so a yes starts from it rather than
    from an empty week. Stretches already over are left out."""
    now = datetime.now(UTC)
    mine = (await service.free_time_of(database, [user["_id"]])).get(user["_id"], [])
    return [Stretch(start=start, end=end) for start, end in mine if end > now]


@router.get("/{checkout_id}", response_model=MeetingView)
async def get_meeting(
    checkout_id: str,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MeetingView:
    """The times each of you offered, where they overlap, and the confirmed meeting if there is one."""
    try:
        checkout = await service.accepted_checkout(database, checkout_id, user["_id"])
    except MeetingRefused as error:
        raise refused(error) from None
    background_tasks.add_task(service.send_reminders, database)
    return await view(database, checkout, await service.get_meeting(database, checkout_id), user["_id"])


async def name_of(database: AsyncDatabase, user: dict) -> str:
    return (await full_names_of(database, [user["_id"]])).get(user["_id"]) or user["first_name"]


@router.put("/{checkout_id}/free-time", response_model=MeetingView)
async def share_free_time(
    checkout_id: str,
    data: FreeTimeUpdate,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MeetingView:
    """Share when you're free, as stretches of time; it replaces what you shared before. The other person
    picks a half-hour inside it. An author's free time is hers, so it's the same in all her checkouts.

    If you leave out a half-hour already picked from your free time, it's off, and they pick again. This
    conversation gets a line, and so does any other whose time this put off."""
    now = datetime.now(UTC)
    try:
        checkout = await service.accepted_checkout(database, checkout_id, user["_id"])
        meeting, off, had = await service.share_free_time(
            database, checkout, user["_id"], [(s.start, s.end) for s in data.stretches], now
        )
    except MeetingRefused as error:
        raise refused(error) from None
    name = await name_of(database, user)
    if not had:
        await post_note(
            database, checkout_id, f"{name} shared when they're free.", event("free_time_shared", user["_id"])
        )
    for changed in {checkout_id, *off} if had else set(off):
        line = f"{name} changed their free time." + (
            " The time you'd picked is off." if changed in off else ""
        )
        await post_note(database, changed, line, event("free_time_changed", user["_id"], off.get(changed)))
    # The readers whose picked half-hour this put off pick again: each hears it (M8).
    for changed, start in off.items():
        background_tasks.add_task(
            notify_free_time_changed,
            database,
            checkout_id=changed,
            author_id=user["_id"],
            author_name=name,
            put_off=start,
        )
    return await view(database, checkout, meeting, user["_id"])


@router.put("/{checkout_id}/pick", response_model=MeetingView)
async def pick(
    checkout_id: str,
    data: PickRequest,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MeetingView:
    """Confirm a half-hour inside the other person's free time, from 2 hours ahead to 3 weeks out, or move the
    confirmed one: no second yes. 409 "That time was just taken." when it was confirmed in another checkout of
    either of you a moment ago. The conversation gets a note."""
    now = datetime.now(UTC)
    try:
        checkout = await service.accepted_checkout(database, checkout_id, user["_id"])
        meeting, previous = await service.pick(database, checkout, user["_id"], data.start, now)
    except MeetingRefused as error:
        raise refused(error) from None
    if previous != data.start:
        name = await name_of(database, user)
        moved = previous is not None
        await post_note(
            database,
            checkout_id,
            f"{name} moved the meeting." if moved else f"{name} confirmed a time.",
            event("time_moved" if moved else "time_confirmed", user["_id"], data.start),
        )
        background_tasks.add_task(
            notify_time_picked,
            database,
            checkout_id=checkout_id,
            picker_id=user["_id"],
            picker_name=name,
            start=data.start,
            moved=moved,
        )
    return await view(database, checkout, meeting, user["_id"])


@router.put("/{checkout_id}/times", response_model=MeetingView, deprecated=True)
async def offer_times(
    checkout_id: str,
    data: TimesUpdate,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MeetingView:
    """Deprecated: use PUT /free-time. Replace the times you offer (up to five, 30 minutes each)."""
    try:
        checkout = await service.accepted_checkout(database, checkout_id, user["_id"])
        meeting = await service.offer_times(database, checkout, user["_id"], data.times, datetime.now(UTC))
    except MeetingRefused as error:
        raise refused(error) from None
    return await view(database, checkout, meeting, user["_id"])


@router.put("/{checkout_id}/confirm", response_model=MeetingView, deprecated=True)
async def confirm(
    checkout_id: str,
    data: ConfirmRequest,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MeetingView:
    """Deprecated: use PUT /pick. Settle on one of the offered times. Either of you can."""
    try:
        checkout = await service.accepted_checkout(database, checkout_id, user["_id"])
        meeting = await service.confirm(database, checkout, user["_id"], data.start, datetime.now(UTC))
    except MeetingRefused as error:
        raise refused(error) from None
    return await view(database, checkout, meeting, user["_id"])


@router.put("/{checkout_id}/details", response_model=MeetingView)
async def set_details(
    checkout_id: str,
    data: DetailsUpdate,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MeetingView:
    """The video link and, if you're both nearby, a place to meet."""
    try:
        checkout = await service.accepted_checkout(database, checkout_id, user["_id"])
        meeting = await service.set_details(
            database, checkout, data.video_link, data.place_note, datetime.now(UTC)
        )
    except MeetingRefused as error:
        raise refused(error) from None
    # No line in the conversation: the rail shows the link or the place (board D).
    return await view(database, checkout, meeting, user["_id"])


@router.get("/{checkout_id}/invite.ics", response_class=Response)
async def invite(
    checkout_id: str,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> Response:
    """A calendar file for the confirmed meeting. Downloading it turns Update my calendar back into Add."""
    try:
        checkout = await service.accepted_checkout(database, checkout_id, user["_id"])
    except MeetingRefused as error:
        raise refused(error) from None
    meeting = await service.get_meeting(database, checkout_id)
    if not meeting or not meeting.get("start"):
        raise HTTPException(status_code=404, detail="No time has been confirmed yet.")
    name = (await view(database, checkout, meeting, user["_id"])).other_name
    await service.calendar_downloaded(database, checkout_id, user["_id"], meeting["start"])
    return Response(
        service.calendar_invite(checkout, meeting, name),
        media_type="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="trove-meeting.ics"'},
    )
