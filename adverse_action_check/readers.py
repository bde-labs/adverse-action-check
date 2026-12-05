import csv
import datetime
import io
from typing import Dict, List, Optional

from . import rules
from .model import InputError, Row


def pick(fields: Dict[str, str], column: str, allowed: tuple, name: str, line: int, blank_ok: bool) -> str:
    value = fields[column]
    if value == "" and blank_ok:
        return ""
    if value not in allowed:
        raise InputError("%s:%d: %s: must be %s%s" % (name, line, column, " or ".join(allowed), " (or empty)" if blank_ok else ""))
    return value


def pick_date(fields: Dict[str, str], column: str, name: str, line: int) -> Optional[datetime.date]:
    text = fields[column]
    if text == "":
        return None
    try:
        if len(text) != 10 or text[4] != "-" or text[7] != "-":
            raise ValueError(text)
        day = datetime.date.fromisoformat(text)
        if not rules.MIN_YEAR <= day.year <= rules.MAX_YEAR:
            raise ValueError(text)
        return day
    except ValueError:
        raise InputError("%s:%d: %s: not a date written YYYY-MM-DD (years %d to %d)" % (name, line, column, rules.MIN_YEAR, rules.MAX_YEAR))


def load_rows(text: str, name: str) -> List[Row]:
    reader = csv.reader(io.StringIO(text), strict=True)
    rows: List[Row] = []
    try:
        header = next(reader, None)
        if header is None or tuple(header) != rules.COLUMNS:
            raise InputError("%s: the header must be %s" % (name, ",".join(rules.COLUMNS)))
        for record in reader:
            line = reader.line_num
            if len(record) != len(rules.COLUMNS):
                raise InputError("%s:%d: expected %d fields, found %d" % (name, line, len(rules.COLUMNS), len(record)))
            fields = dict(zip(rules.COLUMNS, record))
            if fields["app_id"].strip() == "":
                raise InputError("%s:%d: app_id: must not be empty" % (name, line))
            rows.append(Row(
                line=line,
                app_id=fields["app_id"],
                kind=pick(fields, "kind", rules.KINDS, name, line, False),
                completed=pick_date(fields, "completed_date", name, line),
                action=pick(fields, "action", rules.ACTIONS, name, line, False),
                action_date=pick_date(fields, "action_date", name, line),
                notice=pick_date(fields, "notice_date", name, line),
                form=pick(fields, "notice_form", rules.FORMS, name, line, True),
                flags={c: pick(fields, c, ("y", "n"), name, line, True) for c in rules.FLAG_COLUMNS},
                reasons=fields["reasons_text"],
                reasons_right=pick(fields, "right_to_reasons_disclosed", ("y", "n"), name, line, True),
                counter_date=pick_date(fields, "counteroffer_notice_date", name, line),
                counter_accepted=pick(fields, "counteroffer_accepted", ("y", "n"), name, line, True),
                retain=pick_date(fields, "retain_until", name, line),
                small_volume=pick(fields, "small_volume_creditor", ("y", "n"), name, line, True),
            ))
    except csv.Error:
        raise InputError("%s: not readable as CSV" % name)
    if not rows:
        raise InputError("%s: no data rows" % name)
    return rows
