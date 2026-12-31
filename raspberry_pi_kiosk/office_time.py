from datetime import datetime, timezone, timedelta


IST = timezone(timedelta(hours=5, minutes=30))


def office_time(value):
    if not value:
        return "Not specified"
    try:
        instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, TypeError, AttributeError):
        return "Not specified"
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=timezone.utc)
    return instant.astimezone(IST).strftime("%d %b, %I:%M %p IST")
