# adverse-action-check

Offline checker for synthetic credit-decision logs against Regulation B notice rules.

[![Checks](https://github.com/bde-labs/adverse-action-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/adverse-action-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing on your own CSV
uvx --from git+https://github.com/bde-labs/adverse-action-check adverse-action-check path/to/decisions.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/adverse-action-check
adverse-action-check path/to/decisions.csv

# Or clone the repository and run on a bundled sample
git clone https://github.com/bde-labs/adverse-action-check.git && cd adverse-action-check
python3 -B -m adverse_action_check samples/decisions-clean.csv
```

The bundled sample exits 0:

```
findings: 0 errors, 0 warnings
```

The command is `python3 -B -m adverse_action_check DECISIONS_CSV`. One CSV path. A flag, a missing file, or no path exits 2.

A small offline checker for a made-up CSV log of credit decisions. It reads the file and checks it against the written Regulation B (12 CFR 1002.9 and 1002.12) rules for notice timing, notice content, the reason examples the regulation names as not specific, and record retention. It only reads the file you give it. It uses no real applicants and makes no fairness or legal-compliance claim.

## What a clean result does not mean

- This is a data-shape and date check for a made-up log. It is not legal advice, a fairness test or a compliance certification, and it does not generate notices.
- A clean result does not mean a notice is correct, complete in substance, or that a reason is specific. The `reason-specificity` check is a phrase heuristic: it finds only the examples the regulation names ("internal standards or policies" and "failed to achieve a qualifying score on the creditor's credit scoring system") and does not judge whether any other reason is specific.
- The rules are those of the eCFR text of 12 CFR 1002.9 and 1002.12 as read on Dec 1, 2026 (title 12 up to date as of Nov 27, 2026). The CFPB final rule of Apr 22, 2026 (91 FR 21620, effective Jul 21, 2026) was not found to change these sections; a later change is not checked. The Appendix C sample forms, the retention exceptions for business credit in 1002.12(b)(5), and the longer hold when an investigation or enforcement action is known are out of scope.
- Calendar days are counted from the start date: a notice on day 30 passes and day 31 fails (day 90 and day 91 for a counteroffer). The start date itself is day 0.
- A `small_business` row (revenue of $1 million or less) is not timing-checked, because this tool states only the 30-day and 90-day rules for the other kinds; business credit over $1 million is out of scope.
- All sample rows are invented: application ids such as `A-001`, no names, addresses or account numbers.

## Run

From this folder: `python3 -B -m adverse_action_check DECISIONS_CSV`. `bash check` runs the unit tests and the committed samples, offline.

## Input

One CSV file with this header: `app_id,kind,completed_date,action,action_date,notice_date,notice_form,has_action_statement,has_creditor_name_address,has_ecoa_notice,has_agency,reasons_text,right_to_reasons_disclosed,counteroffer_notice_date,counteroffer_accepted,retain_until,small_volume_creditor`.

- `kind`: `application`, `existing_account` or `small_business`. `action`: `approve`, `counter`, `adverse` or `adverse_incomplete`.
- Dates are `YYYY-MM-DD` (years 1900 to 2200) or empty. `notice_form` is `written`, `oral` or empty. The flag columns and `counteroffer_accepted` are `y`, `n` or empty; an empty flag counts as not `y`.
- A counteroffer and the adverse action that follows it are two rows with the same `app_id`: a `counter` row with `counteroffer_accepted` `n` and a `counteroffer_notice_date`, and an `adverse` row.

## Output and exit codes

One line per finding, `CHECK-ID row N (APP_ID): SEVERITY: message`, where N is the file line the row ends on, then `findings: E errors, W warnings (CHECK-ID count, ...)`. Findings are grouped by check id, then by row. Exit 1 if any finding is an error, 0 otherwise (warnings do not fail). Exit 2, with one line on standard error and nothing on standard output, for an unreadable, too large (over 1,000,000 bytes) or malformed file and a bad command line.

## Checks

| Check id | Severity | Meaning |
|---|---|---|
| `timing` | error, warning | `application` rows with action `adverse` or `counter`: `notice_date` more than 30 days after `completed_date` is an error; an `adverse` row of an application that has a `counter` row with `counteroffer_accepted` `n` is measured instead from that row's `counteroffer_notice_date`, with a limit of 90 days (1002.9(a)(1)(iv)). `adverse_incomplete` rows (any kind) and `adverse` rows of `existing_account`: more than 30 days from `action_date` to `notice_date` is an error. A missing date needed for the test, or a notice before the start date, is a warning. |
| `content` | error, warning | `adverse` and `adverse_incomplete` rows. `written`: each of `has_action_statement`, `has_creditor_name_address`, `has_ecoa_notice` and `has_agency` that is not `y` is its own error, and so is no `reasons_text` with `right_to_reasons_disclosed` not `y` (1002.9(a)(2)). `oral` is an error unless `small_volume_creditor` is `y` (1002.9(d): a creditor that did not receive more than 150 applications in the preceding calendar year may satisfy the section orally) or `kind` is `small_business` (1002.9(a)(3)(i)(A): the statement of action taken may be given orally or in writing); part flags are not checked for an oral row. An empty `notice_form` is a warning. |
| `reason-specificity` | warning | `reasons_text` contains, case-insensitively, `internal standards`, `internal policy`, `internal policies`, `qualifying score`, `scoring system` or `credit scoring system` (1002.9(b)(2)). |
| `retention` | error, warning | For a row with a `notice_date`: `retain_until` before `notice_date` plus 25 calendar months (12 for `small_business`), with month-end clamping (Jan 31 plus 1 month is Feb 28 or 29), is an error (1002.12(b)(1)-(2)); an empty `retain_until` is a warning. |

## Contributing

Bug reports and sanitized decision logs are welcome. Open an [issue](https://github.com/bde-labs/adverse-action-check/issues) or start a [discussion](https://github.com/bde-labs/adverse-action-check/discussions). Run `bash check` from the repository root to verify all tests offline.
