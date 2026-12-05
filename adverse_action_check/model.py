import calendar
import datetime
from typing import Dict, List, NamedTuple, Optional


class Finding(NamedTuple):
    check: str
    where: str
    severity: str
    message: str


class InputError(Exception):
    pass


class Row(NamedTuple):
    line: int
    app_id: str
    kind: str
    completed: Optional[datetime.date]
    action: str
    action_date: Optional[datetime.date]
    notice: Optional[datetime.date]
    form: str
    flags: Dict[str, str]
    reasons: str
    reasons_right: str
    counter_date: Optional[datetime.date]
    counter_accepted: str
    retain: Optional[datetime.date]
    small_volume: str


def show(text: str, limit: int = 40) -> str:
    out = "".join(c if " " <= c <= "~" else "?" for c in text)
    return out if len(out) <= limit else out[:limit] + "..."


def add_months(day: datetime.date, months: int) -> datetime.date:
    total = day.year * 12 + (day.month - 1) + months
    year, month0 = divmod(total, 12)
    month = month0 + 1
    return datetime.date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def where(row: Row) -> str:
    return "row %d (%s)" % (row.line, show(row.app_id))


def render(found: List[Finding], order: tuple) -> str:
    lines = ["%s %s: %s: %s" % (f.check, f.where, f.severity, f.message) for f in found]
    counts: Dict[str, int] = {}
    kinds = {"error": 0, "warning": 0}
    for f in found:
        counts[f.check] = counts.get(f.check, 0) + 1
        kinds[f.severity] += 1
    detail = ", ".join("%s %d" % (c, counts[c]) for c in order if c in counts)
    lines.append("findings: %d errors, %d warnings%s" % (kinds["error"], kinds["warning"], " (" + detail + ")" if detail else ""))
    return chr(10).join(lines) + chr(10)
