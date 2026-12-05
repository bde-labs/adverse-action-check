import contextlib
import csv
import datetime
import io
import os
from typing import Any, Dict, List
import unittest

from adverse_action_check import rules
from adverse_action_check.cli import check_text, main
from adverse_action_check.model import InputError, add_months, render

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEADER = ",".join(rules.COLUMNS) + chr(10)
CLEAN = [0, "findings: 0 errors, 0 warnings" + chr(10), ""]
BASE = {
    "app_id": "T-1", "kind": "application", "completed_date": "2026-03-02", "action": "adverse",
    "action_date": "2026-03-10", "notice_date": "2026-04-01", "notice_form": "written",
    "has_action_statement": "y", "has_creditor_name_address": "y", "has_ecoa_notice": "y", "has_agency": "y",
    "reasons_text": "Income insufficient", "right_to_reasons_disclosed": "n", "counteroffer_notice_date": "",
    "counteroffer_accepted": "", "retain_until": "2028-05-01", "small_volume_creditor": "n",
}


def sample(name: str) -> str:
    return os.path.join(ROOT, "samples", name)


def run(argv: List[str]) -> List[Any]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return [code, out.getvalue(), err.getvalue()]


def line(**changes: str) -> List[str]:
    values: Dict[str, str] = dict(BASE)
    values.update(changes)
    return [values[c] for c in rules.COLUMNS]


def text_of(*rows: List[str]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator=chr(10))
    for row in rows:
        writer.writerow(row)
    return HEADER + buf.getvalue()


def messages(*rows: List[str]) -> List[str]:
    return ["%s %s %s" % (f.check, f.where, f.severity) for f in check_text(text_of(*rows), "t.csv")]


class AdverseActionTests(unittest.TestCase):
    def test_clean_log_exits_0(self) -> None:
        self.assertEqual(run([sample("decisions-clean.csv")]), CLEAN)
        self.assertEqual(messages(line()), [])

    def test_day_30_passes_and_day_31_fails(self) -> None:
        self.assertEqual(messages(line(notice_date="2026-04-01")), [])
        self.assertEqual(messages(line(notice_date="2026-04-02", retain_until="2028-05-02")), ["timing row 2 (T-1) error"])
        found = check_text(text_of(line(notice_date="2026-04-02", retain_until="2028-05-02")), "t.csv")
        self.assertEqual(found[0].message, "notice_date is 31 days after completed_date (the limit is 30)")

    def test_counteroffer_91_days_fails_and_90_passes(self) -> None:
        offer = line(action="counter", notice_date="2026-03-12", counteroffer_notice_date="2026-03-12", counteroffer_accepted="n", retain_until="2028-04-12")
        late = line(notice_date="2026-06-11", retain_until="2028-07-11")
        ontime = line(notice_date="2026-06-10", retain_until="2028-07-10")
        self.assertEqual(messages(offer, late), ["timing row 3 (T-1) error"])
        self.assertEqual(messages(offer, ontime), [])
        accepted = line(action="counter", notice_date="2026-03-12", counteroffer_notice_date="2026-03-12", counteroffer_accepted="y", retain_until="2028-04-12")
        self.assertEqual(messages(accepted, late), ["timing row 3 (T-1) error"])
        self.assertEqual(check_text(text_of(accepted, late), "t.csv")[0].message, "notice_date is 101 days after completed_date (the limit is 30)")
        undated_offer = line(action="counter", notice_date="2026-03-12", counteroffer_notice_date="", counteroffer_accepted="n", retain_until="2028-04-12")
        day_60 = line(notice_date="2026-05-01", retain_until="2028-06-01")
        got_undated = check_text(text_of(undated_offer, day_60), "t.csv")
        self.assertEqual([(f.check, f.where, f.severity) for f in got_undated], [("timing", "row 3 (T-1)", "warning")])
        self.assertEqual(got_undated[0].message, "counteroffer_notice_date is empty, so the notice timing was not checked")

    def test_written_notice_missing_agency_fails(self) -> None:
        self.assertEqual(messages(line(has_agency="n")), ["content row 2 (T-1) error"])
        self.assertEqual(check_text(text_of(line(has_agency="")), "t.csv")[0].message, "the written notice is missing the name and address of the federal agency (has_agency is not y)")

    def test_each_missing_part_is_its_own_finding(self) -> None:
        got = check_text(text_of(line(has_action_statement="n", has_creditor_name_address="n", has_ecoa_notice="n", has_agency="n", reasons_text="")), "t.csv")
        self.assertEqual([f.check for f in got], ["content"] * 5)
        self.assertEqual(got[4].message, "no reasons_text and right_to_reasons_disclosed is not y")

    def test_oral_notice_fails_unless_small_volume(self) -> None:
        oral = dict(notice_form="oral", has_action_statement="", has_creditor_name_address="", has_ecoa_notice="", has_agency="", reasons_text="")
        self.assertEqual(messages(line(**oral)), ["content row 2 (T-1) error"])
        self.assertEqual(messages(line(small_volume_creditor="y", **oral)), [])

    def test_oral_small_business_row_passes_without_part_flags(self) -> None:
        row = line(kind="small_business", notice_form="oral", has_action_statement="", has_creditor_name_address="", has_ecoa_notice="", has_agency="", reasons_text="", retain_until="2027-04-01")
        self.assertEqual(messages(row), [])

    def test_reasons_and_right_to_reasons_both_missing_fails(self) -> None:
        self.assertEqual(messages(line(reasons_text="  ")), ["content row 2 (T-1) error"])
        self.assertEqual(messages(line(reasons_text="", right_to_reasons_disclosed="y")), [])

    def test_internal_standards_reason_warns(self) -> None:
        got = check_text(text_of(line(reasons_text="Failed INTERNAL Standards")), "t.csv")
        self.assertEqual([(f.check, f.severity) for f in got], [("reason-specificity", "warning")])
        self.assertEqual(got[0].message, 'reasons_text uses a phrase the regulation names as not specific: "internal standards"')
        both = check_text(text_of(line(reasons_text="Did not meet the credit scoring system cutoff, internal policies")), "t.csv")
        self.assertEqual(both[0].message, 'reasons_text uses a phrase the regulation names as not specific: "internal policies", "scoring system", "credit scoring system"')
        self.assertEqual(run([sample("decisions-bad.csv")])[0], 1)
        self.assertEqual(messages(line(reasons_text="Income insufficient")), [])

    def test_retention_24_months_fails_and_25_passes(self) -> None:
        self.assertEqual(messages(line(retain_until="2028-04-01")), ["retention row 2 (T-1) error"])
        self.assertEqual(messages(line(retain_until="2028-05-01")), [])
        self.assertEqual(check_text(text_of(line(retain_until="2028-04-01")), "t.csv")[0].message, "retain_until 2028-04-01 is before 2028-05-01, the notice_date plus 25 months")

    def test_small_business_12_months_passes(self) -> None:
        self.assertEqual(messages(line(kind="small_business", retain_until="2027-04-01")), [])
        self.assertEqual(messages(line(kind="small_business", retain_until="2027-03-31")), ["retention row 2 (T-1) error"])

    def test_month_end_clamping(self) -> None:
        self.assertEqual(add_months(datetime.date(2026, 1, 31), 1), datetime.date(2026, 2, 28))
        self.assertEqual(add_months(datetime.date(2027, 12, 31), 2), datetime.date(2028, 2, 29))
        row = line(completed_date="2026-12-15", notice_date="2026-12-31", retain_until="2029-01-31")
        self.assertEqual(messages(row), [])
        self.assertEqual(messages(line(completed_date="2026-12-15", notice_date="2026-12-31", retain_until="2029-01-30")), ["retention row 2 (T-1) error"])

    def test_adverse_incomplete_and_existing_account_count_from_action_date(self) -> None:
        late = dict(completed_date="", action_date="2026-04-01", notice_date="2026-05-02", retain_until="2028-06-02")
        self.assertEqual(messages(line(action="adverse_incomplete", **late)), ["timing row 2 (T-1) error"])
        self.assertEqual(messages(line(kind="existing_account", **late)), ["timing row 2 (T-1) error"])
        fine = dict(completed_date="", action_date="2026-04-01", notice_date="2026-05-01", retain_until="2028-06-01")
        self.assertEqual(messages(line(kind="existing_account", **fine)), [])

    def test_small_business_rows_have_no_timing_check(self) -> None:
        row = line(kind="small_business", completed_date="2026-01-02", notice_date="2026-04-02", retain_until="2027-04-02")
        self.assertEqual(messages(row), [])

    def test_missing_dates_give_warnings(self) -> None:
        got = check_text(text_of(line(completed_date="", notice_date=""), line(retain_until="", counteroffer_notice_date="")), "t.csv")
        self.assertEqual([(f.check, f.where, f.severity) for f in got], [("timing", "row 2 (T-1)", "warning"), ("retention", "row 3 (T-1)", "warning")])
        self.assertEqual(got[0].message, "notice_date and completed_date are empty, so the notice timing was not checked")
        self.assertEqual(got[1].message, "retain_until is empty, so the retention date was not checked")
        early = check_text(text_of(line(notice_date="2026-03-01", retain_until="2028-04-01")), "t.csv")
        self.assertEqual(early[0].message, "notice_date is before completed_date, so the notice timing was not checked")
        self.assertEqual(check_text(text_of(line(notice_form="")), "t.csv")[0].message, "notice_form is empty, so the notice content was not checked")

    def test_approve_rows_are_not_checked_for_content_or_timing(self) -> None:
        self.assertEqual(messages(line(action="approve", notice_date="", retain_until="", notice_form="", has_agency="")), [])

    def test_output_format_and_ordering(self) -> None:
        text = text_of(line(app_id="Z-1", notice_date="2026-04-02", has_agency="n", retain_until="2028-05-02"), line(app_id="Z-2", reasons_text="internal policy", retain_until="2028-01-01"))
        got = render(check_text(text, "t.csv"), rules.ID_ORDER)
        self.assertEqual(got, chr(10).join([
            "timing row 2 (Z-1): error: notice_date is 31 days after completed_date (the limit is 30)",
            "content row 2 (Z-1): error: the written notice is missing the name and address of the federal agency (has_agency is not y)",
            'reason-specificity row 3 (Z-2): warning: reasons_text uses a phrase the regulation names as not specific: "internal policy"',
            "retention row 3 (Z-2): error: retain_until 2028-01-01 is before 2028-05-01, the notice_date plus 25 months",
            "findings: 3 errors, 1 warnings (timing 1, content 1, reason-specificity 1, retention 1)",
            "",
        ]))

    def test_committed_samples(self) -> None:
        bad = run([sample("decisions-bad.csv")])
        self.assertEqual(bad[0], 1)
        self.assertEqual(bad[2], "")
        self.assertEqual(bad[1].splitlines()[-1], "findings: 8 errors, 1 warnings (timing 3, content 3, reason-specificity 1, retention 2)")
        self.assertEqual(bad[1].splitlines()[0], "timing row 2 (B-001): error: notice_date is 31 days after completed_date (the limit is 30)")
        self.assertEqual(bad[1].splitlines()[7], "retention row 8 (B-006): error: retain_until 2028-03-20 is before 2028-04-20, the notice_date plus 25 months")
        self.assertEqual(run([sample("decisions-clean.csv")]), CLEAN)

    def test_malformed_date_exits_2(self) -> None:
        got = run([sample("decisions-malformed.csv")])
        self.assertEqual(got, [2, "", "error: decisions-malformed.csv:2: completed_date: not a date written YYYY-MM-DD (years 1900 to 2200)" + chr(10)])
        with self.assertRaises(InputError):
            check_text(text_of(line(notice_date="2026-02-30")), "t.csv")
        with self.assertRaises(InputError):
            check_text(text_of(line(notice_date="1800-01-01")), "t.csv")
        with self.assertRaises(InputError):
            check_text(text_of(line(notice_date="2026-4-1")), "t.csv")

    def test_bad_values_exit_2(self) -> None:
        for bad in (line(kind="loan"), line(action="deny"), line(has_agency="yes"), line(notice_form="phone"), line(app_id=" "), line(counteroffer_accepted="maybe"), line(small_volume_creditor="x")):
            with self.assertRaises(InputError):
                check_text(text_of(bad), "t.csv")
        with self.assertRaises(InputError) as ctx:
            check_text(text_of(line(kind="loan")), "t.csv")
        self.assertEqual(str(ctx.exception), "t.csv:2: kind: must be application or existing_account or small_business")
        with self.assertRaises(InputError) as short:
            check_text(HEADER + "a,b" + chr(10), "t.csv")
        self.assertEqual(str(short.exception), "t.csv:2: expected 17 fields, found 2")
        with self.assertRaises(InputError) as head:
            check_text("app_id,kind" + chr(10), "t.csv")
        self.assertTrue(str(head.exception).startswith("t.csv: the header must be app_id,kind,completed_date"))
        with self.assertRaises(InputError) as empty:
            check_text(HEADER, "t.csv")
        self.assertEqual(str(empty.exception), "t.csv: no data rows")
        unclosed_quote = HEADER + ",".join(line()[:-1]) + ',"n' + chr(10)
        with self.assertRaises(InputError) as quoted:
            check_text(unclosed_quote, "t.csv")
        self.assertEqual(str(quoted.exception), "t.csv: not readable as CSV")

    def test_unreadable_and_wrong_files_exit_2(self) -> None:
        got = run(["no" + chr(233) + "/missing.csv"])
        self.assertEqual(got, [2, "", "error: no?/missing.csv: cannot read the file" + chr(10)])
        script = run([os.path.join(ROOT, "check")])
        self.assertEqual(script[0], 2)
        self.assertTrue(script[2].startswith("error: check: the header must be app_id,kind"))

    def test_usage_exits_2(self) -> None:
        usage = [2, "", "error: expected one argument: DECISIONS_CSV" + chr(10)]
        self.assertEqual(run([]), usage)
        self.assertEqual(run(["--bogus"]), usage)
        self.assertEqual(run(["a.csv", "b.csv"]), usage)
        self.assertEqual(run([""]), usage)


if __name__ == "__main__":
    unittest.main()
