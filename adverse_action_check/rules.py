MAX_BYTES = 1000000
USAGE = "error: expected one argument: DECISIONS_CSV"
COLUMNS = (
    "app_id", "kind", "completed_date", "action", "action_date", "notice_date", "notice_form",
    "has_action_statement", "has_creditor_name_address", "has_ecoa_notice", "has_agency",
    "reasons_text", "right_to_reasons_disclosed", "counteroffer_notice_date", "counteroffer_accepted",
    "retain_until", "small_volume_creditor",
)
KINDS = ("application", "existing_account", "small_business")
ACTIONS = ("approve", "counter", "adverse", "adverse_incomplete")
FORMS = ("written", "oral")
FLAG_COLUMNS = ("has_action_statement", "has_creditor_name_address", "has_ecoa_notice", "has_agency")
PARTS = (
    ("has_action_statement", "the statement of the action taken"),
    ("has_creditor_name_address", "the creditor name and address"),
    ("has_ecoa_notice", "the ECOA notice"),
    ("has_agency", "the name and address of the federal agency"),
)
PHRASES = ("internal standards", "internal policy", "internal policies", "qualifying score", "scoring system", "credit scoring system")
NOTICE_DAYS = 30
COUNTEROFFER_DAYS = 90
RETAIN_MONTHS = 25
RETAIN_MONTHS_SMALL_BUSINESS = 12
MIN_YEAR = 1900
MAX_YEAR = 2200
ID_ORDER = ("timing", "content", "reason-specificity", "retention")
