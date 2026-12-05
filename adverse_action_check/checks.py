import datetime
from typing import List, Optional, Tuple

from . import rules
from .model import Finding, Row, add_months, where


def counteroffer_of(row: Row, rows: List[Row]) -> Optional[Row]:
    fallback: Optional[Row] = None
    for other in rows:
        if other is not row and other.app_id == row.app_id and other.action == "counter" and other.counter_accepted == "n":
            if other.counter_date is not None:
                return other
            if fallback is None:
                fallback = other
    return fallback


def timing_rule(row: Row, rows: List[Row]) -> Optional[Tuple[Optional[datetime.date], str, int]]:
    if row.action == "adverse_incomplete" or (row.kind == "existing_account" and row.action == "adverse"):
        return row.action_date, "action_date", rules.NOTICE_DAYS
    if row.kind == "application" and row.action in ("adverse", "counter"):
        offer = counteroffer_of(row, rows) if row.action == "adverse" else None
        if offer is not None:
            return offer.counter_date, "counteroffer_notice_date", rules.COUNTEROFFER_DAYS
        return row.completed, "completed_date", rules.NOTICE_DAYS
    return None


def check_timing(rows: List[Row]) -> List[Finding]:
    found: List[Finding] = []
    for row in rows:
        rule = timing_rule(row, rows)
        if rule is None:
            continue
        start, label, limit = rule
        if row.notice is None or start is None:
            empty = [n for n, v in (("notice_date", row.notice), (label, start)) if v is None]
            found.append(Finding("timing", where(row), "warning", "%s %s empty, so the notice timing was not checked" % (" and ".join(empty), "is" if len(empty) == 1 else "are")))
            continue
        days = (row.notice - start).days
        if days < 0:
            found.append(Finding("timing", where(row), "warning", "notice_date is before %s, so the notice timing was not checked" % label))
        elif days > limit:
            found.append(Finding("timing", where(row), "error", "notice_date is %d days after %s (the limit is %d)" % (days, label, limit)))
    return found


def check_content(rows: List[Row]) -> List[Finding]:
    found: List[Finding] = []
    for row in rows:
        if row.action not in ("adverse", "adverse_incomplete"):
            continue
        if row.form == "":
            found.append(Finding("content", where(row), "warning", "notice_form is empty, so the notice content was not checked"))
        elif row.form == "oral":
            if row.small_volume != "y" and row.kind != "small_business":
                found.append(Finding("content", where(row), "error", "an oral notice is allowed only for a small-volume creditor (small_volume_creditor is y) or a small_business row"))
        else:
            for column, label in rules.PARTS:
                if row.flags[column] != "y":
                    found.append(Finding("content", where(row), "error", "the written notice is missing %s (%s is not y)" % (label, column)))
            if row.reasons.strip() == "" and row.reasons_right != "y":
                found.append(Finding("content", where(row), "error", "no reasons_text and right_to_reasons_disclosed is not y"))
    return found


def check_specificity(rows: List[Row]) -> List[Finding]:
    found: List[Finding] = []
    for row in rows:
        lowered = row.reasons.lower()
        hits = [p for p in rules.PHRASES if p in lowered]
        if hits:
            found.append(Finding("reason-specificity", where(row), "warning", "reasons_text uses a phrase the regulation names as not specific: %s" % ", ".join('"%s"' % p for p in hits)))
    return found


def check_retention(rows: List[Row]) -> List[Finding]:
    found: List[Finding] = []
    for row in rows:
        if row.notice is None:
            continue
        if row.retain is None:
            found.append(Finding("retention", where(row), "warning", "retain_until is empty, so the retention date was not checked"))
            continue
        months = rules.RETAIN_MONTHS_SMALL_BUSINESS if row.kind == "small_business" else rules.RETAIN_MONTHS
        needed = add_months(row.notice, months)
        if row.retain < needed:
            found.append(Finding("retention", where(row), "error", "retain_until %s is before %s, the notice_date plus %d months" % (row.retain.isoformat(), needed.isoformat(), months)))
    return found
