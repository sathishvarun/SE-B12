"""Meeting slots and .ics invites (opens in Google Calendar, Outlook, Apple Calendar)."""
import uuid
from datetime import datetime, timedelta, timezone

IST = timedelta(hours=5, minutes=30)
MODES = ["Google Meet", "Zoom", "Microsoft Teams", "In person", "Phone call"]


def next_free_slot(busy_utc: list[datetime], start_utc: datetime, hour_ist: int = 11, minutes: int = 30) -> datetime:
    """Next working day (Mon–Sat) at hour_ist that doesn't clash with busy slots. Returns UTC (naive)."""
    day_ist = (start_utc + IST).date() + timedelta(days=1)
    for _ in range(30):
        if day_ist.weekday() == 6:  # Sunday
            day_ist += timedelta(days=1)
            continue
        for hour in (hour_ist, hour_ist + 1, 15, 16):
            slot_utc = datetime(day_ist.year, day_ist.month, day_ist.day, hour) - IST
            clash = any(abs((slot_utc - b).total_seconds()) < minutes * 60 for b in busy_utc)
            if not clash:
                return slot_utc
        day_ist += timedelta(days=1)
    return start_utc + timedelta(days=1)


def ics_invite(subject: str, start_utc: datetime, minutes: int, organizer: str, attendee: str, location: str, description: str) -> bytes:
    fmt = "%Y%m%dT%H%M%SZ"
    end = start_utc + timedelta(minutes=minutes)

    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SK Mini Mart//CRM//EN", "METHOD:REQUEST", "BEGIN:VEVENT",
        f"UID:{uuid.uuid4()}@skminimart.com", f"DTSTAMP:{datetime.now(timezone.utc).strftime(fmt)}",
        f"DTSTART:{start_utc.strftime(fmt)}", f"DTEND:{end.strftime(fmt)}",
        f"SUMMARY:{esc(subject)}", f"LOCATION:{esc(location)}", f"DESCRIPTION:{esc(description)}",
        f"ORGANIZER:mailto:{organizer}", f"ATTENDEE;RSVP=TRUE:mailto:{attendee}",
        "END:VEVENT", "END:VCALENDAR",
    ]
    return ("\r\n".join(lines) + "\r\n").encode()


def fmt_ist(dt_utc: datetime) -> str:
    return (dt_utc + IST).strftime("%a %d %b, %I:%M %p")
