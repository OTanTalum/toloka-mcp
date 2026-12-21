"""Normalize dates reported by trackers to YYYY-MM-DD."""

import re
from datetime import datetime
from email.utils import parsedate_to_datetime


def release_date(value: object) -> str | None:
    if not isinstance(value, str) or not (value := value.strip()):
        return None
    try:
        return datetime.fromisoformat(value).date().isoformat()
    except ValueError:
        pass
    match = re.fullmatch(r"(\d{1,2}\.\d{1,2}\.\d{4})(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?", value)
    if match:
        try:
            return datetime.strptime(match[1], "%d.%m.%Y").date().isoformat()
        except ValueError:
            return None
    try:
        return parsedate_to_datetime(value).date().isoformat()
    except (ValueError, OverflowError):
        return None
