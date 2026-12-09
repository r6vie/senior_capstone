"""Times as one member reads them in an email, in their own zone (auth's `time_zone_of`): "Thursday, December 10",
"4:00 PM", "Eastern Time"."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from trove.notifications.email import When

# A zone's everyday name, by its abbreviation; elsewhere, its city ("Paris time").
ZONE_NAMES = {
    "EST": "Eastern Time",
    "EDT": "Eastern Time",
    "CST": "Central Time",
    "CDT": "Central Time",
    "MST": "Mountain Time",
    "MDT": "Mountain Time",
    "PST": "Pacific Time",
    "PDT": "Pacific Time",
    "AKST": "Alaska Time",
    "AKDT": "Alaska Time",
    "HST": "Hawaii Time",
}


def zone_name(zone: ZoneInfo, moment: datetime) -> str:
    abbreviation = moment.astimezone(zone).tzname() or ""
    if abbreviation in ZONE_NAMES:
        return ZONE_NAMES[abbreviation]
    city = zone.key.rsplit("/", 1)[-1].replace("_", " ")
    return f"{city} time" if city and city != "UTC" else "UTC"


def clock(moment: datetime, zone: ZoneInfo, half: bool = True) -> str:
    """ "4:00 PM", or "4:00" without the half of the day."""
    local = moment.astimezone(zone)
    time = f"{local.hour % 12 or 12}:{local:%M}"
    return f"{time} {'AM' if local.hour < 12 else 'PM'}" if half else time


def half_of(moment: datetime, zone: ZoneInfo) -> str:
    return "AM" if moment.astimezone(zone).hour < 12 else "PM"


def long_day(moment: datetime, zone: ZoneInfo) -> str:
    """ "Thursday, December 10"."""
    local = moment.astimezone(zone)
    return f"{local:%A, %B} {local.day}"


def short_day(moment: datetime, zone: ZoneInfo) -> str:
    """ "Thu, Dec 10"."""
    local = moment.astimezone(zone)
    return f"{local:%a, %b} {local.day}"


def when(start: datetime, end: datetime, zone: ZoneInfo) -> When:
    """A meeting's time for the hour blocks (M8, M9 to M12)."""
    return When(
        hour=clock(start, zone, half=False),
        half=half_of(start, zone),
        day=long_day(start, zone),
        end=clock(end, zone),
        zone=zone_name(zone, start),
        range=span(start, end, zone),
    )


def day_word(moment: datetime, zone: ZoneInfo, now: datetime) -> str:
    """How a reminder names the meeting's day, in the reader's zone as it is sent: "Today" or "Tomorrow" (reminders
    go out up to a day ahead), else the weekday."""
    days = (moment.astimezone(zone).date() - now.astimezone(zone).date()).days
    if days == 0:
        return "Today"
    if days == 1:
        return "Tomorrow"
    return moment.astimezone(zone).strftime("%A")


def short_when(start: datetime, zone: ZoneInfo) -> str:
    """ "Thursday at 4:00 PM", for a subject line."""
    return f"{start.astimezone(zone):%A} at {clock(start, zone)}"


def span(start: datetime, end: datetime, zone: ZoneInfo) -> str:
    """ "4:00 to 6:00 PM", or "10:00 AM to 12:00 PM" across noon; an end on another day names it."""
    local_start, local_end = start.astimezone(zone), end.astimezone(zone)
    # Ending at midnight still ends that day.
    if (local_end - timedelta(microseconds=1)).date() != local_start.date():
        return f"{clock(start, zone)} to {short_day(end, zone)}, {clock(end, zone)}"
    if local_end.date() == local_start.date() and half_of(start, zone) == half_of(end, zone):
        return f"{clock(start, zone, half=False)} to {clock(end, zone)}"
    return f"{clock(start, zone)} to {clock(end, zone)}"


def free_time_rows(
    stretches: list[tuple[datetime, datetime]], zone: ZoneInfo, now: datetime
) -> list[tuple[str, str]]:
    """Free time still ahead, as (day, range) rows in order: ("Thu, Dec 10", "4:00 to 6:00 PM")."""
    ahead = sorted((max(start, now), end) for start, end in stretches if end > now)
    return [(short_day(start, zone), span(start, end, zone)) for start, end in ahead]
