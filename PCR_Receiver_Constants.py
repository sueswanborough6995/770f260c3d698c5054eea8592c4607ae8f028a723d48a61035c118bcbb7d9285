import re
from sqlglot import dialects

SQL_DDL_PATTERNS = {
    "CREATE": re.compile(r"\bCREATE\s+TABLE\s*(?P<table_name>\S+)"),
    "DROP": re.compile(r"\bDROP\s+TABLE\s*(?P<table_name>\S+)"),
    "ALTER": re.compile(r"\bALTER\s+TABLE\s*(?P<table_name>\S+)"),
    "INSERT": [
        # (?P<table_name>[\w\.]+)\s*(?P<table_alias>(?:AS\s+)?\w+)?\s*(\((?P<insert_columns>.*?)\))?\s*(WITH\s*.*?)?VALUES\s*\(((?P<insert_values>[\s\S]+))\)"),
        re.compile(r"INSERT\s+INTO\s+.*;"),
        # (?P<table_name>[\w\.]+)\s*(?P<table_alias>(?:AS\s+)?\w+)?\s*(\((?P<insert_columns>.*?)\))?\s*(WITH\s*.*?)?SELECT\s*((?P<insert_values>[\s\S]+?))\s*FROM"),
        re.compile(r"INSERT\s+INTO\s+.*;"),
        # (?P<table_name>[\w\.]+)\s+(?P<table_alias>(?:AS\s+)?\w+)?\s*(\((?:(?P<insert_columns>.*?))\))?\s*VALUES\s*\((?P<insert_values>.+)\)")
        re.compile(r"INSERT\s+ALL\s+INTO\s+.*;")
    ],
    # "INSERT ALL": [
    #             # Pattern for the 1st to second to last insert
    #             re.compile(r"(?P<table_name>[\w\.]+)\s+(?P<table_alias>(?:AS\s+)?\w+)?\s*(\((?:(?P<insert_columns>.*?))\))?\s*VALUES\s*\((?P<insert_values>.+)\)"),
    #             # Pattern for the last insert
    #             re.compile(r"(?P<table_name>[\w\.]+)\s+(?P<table_alias>(?:AS\s+)?\w+)?\s*(\((?:(?P<insert_columns>.*?))\))?\s*VALUES\s*\((?P<insert_values>.+)\)\s*SELECT\s*(?P<select_values>.+)FROM")
    # ],
    "DELETE": re.compile(r"DELETE\s+(FROM)?\s*(?P<table_name>\S+)"),
    "UPDATE": re.compile(r"UPDATE\s+(?P<table_name>[\w\.]+)\s*(?P<table_alias>(?:AS\s+)?\w+)?\s*SET\s+(?P<set_and_where_clause>[\w\.].*)"),
    "MERGE": re.compile(r"\bMERGE\s+INTO\s*(?P<table_name>\S+)"),
}

WF_DDL_PATTERNS = {
    "INSERT INTO WF_": r"\bINSERT\s+INTO\s+WF_\w*",
    "DELETE FROM WF_": r"\bDELETE\s+FROM\s+WF_\w*",
    "UPDATE WF_": r"\bUPDATE\s+WF_\w*",
    "MERGE INTO WF_": r"\bMERGE\s+INTO\s+WF_\w*",
}

LOV_TABLE_PATTERNS = {
    "INSERT INTO LOV_": r"\bINSERT\s+INTO\s+LOV_\w*",
    "DELETE LOV_": r"\bDELETE\s+LOV_\w*",
    "UPDATE LOV_": r"\bUPDATE\s+LOV_\w*",
    "MERGE LOV_": r"\bMERGE\s+LOV_\w*",
}

REF_TABLE_PATTERNS = {
    "INSERT INTO REF_": r"\bINSERT\s+INTO\s+REF_\w*",
    "DELETE REF_": r"\bDELETE\s+REF_\w*",
    "UPDATE REF_": r"\bUPDATE\s+REF_\w*",
    "MERGE REF_": r"\bMERGE\s+REF_\w*",
}

FINANCIAL_TABLES = [
    "AUTO_PAYMENT_AUTHRZ",
    "FIN_DOC",
    "FIN_DOC_BALANCE",
    "FIN_DOC_DTL",
    "FIN_FISCAL_YEAR_CLOSE",
    "FIN_INSTITUTION",
    "FIN_ITEM",
    "FIN_RECON_RP_PRAM",
    "FIN_SYS_CUS_ADDRESS",
    "FIN_SYS_CUSTOMER",
    "HLTH_COMMON_PCR.CREATE_LIABILITY_ADJUSTMENT",
    "HLTH_COMMON_PCR.CHG_LIAB_PMT_METHOD_TO_MAN_CHK",
    "INBOUND_FUND_BALANCE",
    "INBOUND_GL_TRANS_LINE",
    "INBOUND_RCVBL_TRAN_LINE",
    "INCOMING_PMT_FIN_ACCT",
    "OUTBOUND_GL_TRANS_HDR",
    "OUTBOUND_GL_TRANS_LINE",
    "OUTBOUND_RCVBL_TRANS",
    "PAYMENT",
    "PAYMENT_PLAN",
    "PAYMENT_PLAN_DTL",
    "PAYROLL_MBR_REC_CORRECTION",
    "PAYROLL_RPT_FIN_ITEM",
    "PMG_AUTHORIZATION",
    "SYS_TRANSFER_FIN_DOC",
    "RATE_PLAN_RISK_POOL",
    "RISK_POOL",
    "RISK_POOL_TRANS",
    "RP_FIN_RECON_STAT",
    "RP_GL_TRANS_RECON",
    "RP_MBR_CONTRIB_BAL",
    "RP_MBR_CONTRIB_BAL_DTL",
    "RP_RCVBL_TRANS_RECON",
    "RP_RISK_POOL_BAL",
    "RP_RISK_POOL_BAL_DTL",
    "TP_AIE_RISK_POOL",
    "TP_ALLOCATE_INVSTMT_ERNG",
    "TP_RISK_POOL_WGTD_AVG_SUMM",
    "TP_WEIGHTED_AVG_ATTEMPT",
]

SQL_STATEMENT_TYPES = [
    "INSERT",
    "UPDATE",
    "MERGE",
    "SELECT",
    "CREATE",
    "DROP",
    "ALTER",
    "DELETE"
]

SET_STATEMENT_LINES = {
    "SET ECHO ON",
    "SET FEEDBACK ON",
    "SET DEFINE OFF",
    "SET SERVEROUTPUT ON"
}

PCR_RITM_PATTERN = re.compile(r"RITM\d{7}")
REQUIRED_STARTING_STATEMENTS = [
    ("SET ECHO ON", re.compile(r"SET\s+ECHO\s+ON;?", re.IGNORECASE)),
    ("SET FEEDBACK ON", re.compile(r"SET\s+FEEDBACK\s+ON;?", re.IGNORECASE)),
    ("SET DEFINE OFF", re.compile(r"SET\s+DEFINE\s+OFF;?", re.IGNORECASE)),
    ("SET SERVEROUTPUT ON", re.compile(r"SET\s+SERVEROUTPUT\s+ON;?", re.IGNORECASE)),
]
SERVEROUTPUT_PATTERN = re.compile(".*SET SERVEROUTPUT OFF;?")
COMMIT_PATTERN = r"COMMIT\b"
UPDATE_DATE_PATTERN = re.compile(r"UPDATE_DATE\s*=\s*SYSDATE\b")
# UPDATED_BY_PATTERN = re.compile(r"UPDATED_BY\s*=\s*(')?(?P<pcr_number>-\s*99\d{6})(?(1)')")
UPDATED_BY_PATTERN = re.compile(
    r"UPDATED_BY\s*=\s*(?:(?:(')?(?P<pcr_number>-\s*99\d{6})(?(1)'))|(?P<var_name>[a-zA-Z][a-zA-Z0-9_$#]*))")
# UPDATED_BY\s*=\s*(?:'-99\d{6}'|-99\d{6}|[a-zA-Z][a-zA-Z0-9_$#]*) need to name capturing group
CREATED_BY_PATTERN = r"CREATED_BY\s*=\s*(\s.{8})"
CREATE_DATE_PATTERN = r"CREATED_DATE\s*=\s*(\s.{8})"
SEC_USER_ID_PATTERN = r"SEC_USER_ID\s*=\s*['\"]?(\w+)['\"]?"
DEL_WARR_INSTR_PATTERN = r"DELETE FROM.*?WARR_INSTR"
TRUNC_SYSDATE_PATTERN = r"\s*TRUNC\s*\(.*SYSDATE.*\)"
TRUNC_SYSDATE_SQLGLOT_PATTERN = r"\s*DATE_TRUNC\(.*CURRENT_TIMESTAMP\(\).*\)"
TO_DATE_PATTERN = re.compile(r"TO_DATE\s*\(\s*'.*'\s*,\s*'.*'\s*\)")
DAY_FIRST_PATTERN = re.compile(
    r"STR_TO_DATE\s*\(\s*"
    r"'(?P<day>\d{1,2})(?P<sep>[-./])(?P<month>\d{1,2})(?P=sep)(?P<year>\d{4})'\s*,\s*"
    r"'%d(?P=sep)%m(?P=sep)%Y'"
    r"\s*\)",
    re.I
)
MONTH_ABBREVIATIONS = ["JAN", "FEB", "MAR", "APR",
                       "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DAY_FIRST_ABBR_PATTERN = re.compile(
    r"STR_TO_DATE\s*\(\s*"
    r"'(?P<day>\d{1,2})(?P<sep>[-./])(?P<month>[a-z]{3})(?P=sep)(?P<year>\d{4})'\s*,\s*"
    r"'%d(?P=sep)%b(?P=sep)%Y'"
    r"\s*\)",
    re.I
)
INCORRECT_DAY_FIRST_ABBR_PATTERN = re.compile(
    r"STR_TO_DATE\s*\(\s*"
    r"'(?P<day>\d{1,2})(?P<sep>[-./])(?P<month>[a-z]{3})(?P=sep)(?P<year>\d{4})'\s*,\s*"
    r"'%d(?P=sep)%m(?P=sep)%Y'"
    r"\s*\)",
    re.I
)
MONTH_FIRST_PATTERN = re.compile(
    r"STR_TO_DATE\s*\(\s*"
    r"'(?P<month>\d{1,2})(?P<sep>[-./])(?P<day>\d{1,2})(?P=sep)(?P<year>\d{4})'\s*,\s*"
    r"'%m(?P=sep)%d(?P=sep)%Y'"
    r"\s*\)",
    re.I
)

YEAR_FIRST_PATTERN = re.compile(
    r"STR_TO_DATE\s*\(\s*"
    r"'(?P<year>\d{4})(?P<sep>[-./])(?P<month>\d{1,2})(?P=sep)(?P<day>\d{1,2})'\s*,\s*"
    r"'%Y(?P=sep)%m(?P=sep)%d'"
    r"\s*\)",
    re.I
)

# TO_DATE_PATTERN = r"TO_DATE\s*\(\s*'[\w\d\/-]+'\s*,\s*'[\w\/-]+'\s*\)"
ALTER_SESSION_PATTERN = re.compile(
    r"ALTER\s*SESSION\s*SET\s*CURRENT_SCHEMA\s*=\s*(?P<target_schema>.+);")
APP_CTX_PATTERN_BASE = re.compile(
    r"(?:EXEC)?\s*(?:APPS_OWNER\.)?SET_PSR_APP_CTX")
APP_CTX_PATTERN_WITH_RITM = re.compile(APP_CTX_PATTERN_BASE.pattern
                                       + r"\s*\(\s*(')?\s*(?P<pcr_number>-\s*99\d{6})\s*(?(1)\1|)\s*\)")

# Base: HLTH schema + procedure name, flexible spacing/case
HLTH_SET_CMMN_PATTERN_BASE = re.compile(r"""
    \bHLTH_COMMON_PCR\s*\.\s*       # schema with optional spaces around '.'
    SET_PCR_NUMBER\b                # procedure name
""", re.VERBOSE)

# With Ritm: parentheses + PCR number (same rule as APP_CTX)
HLTH_SET_CMMN_PATTERN_WITH_RITM = re.compile(HLTH_SET_CMMN_PATTERN_BASE.pattern + r"""
    \s*\(                           # opening paren
        \s*
        (?P<pcr_number>99\d{6})    # strict PCR: 99 + six digits
        \s*
    \)                              # closing paren
""", re.VERBOSE)


# With variable: parentheses + identifier or bind variable
# Accepts: v_pcr_num, vPCRNum, p99_ctx, :pcr_num
# (Oracle unquoted identifiers allow letters, digits, _ , $, #)
HLTH_SET_VAR_PATTERN_WITH_RITM = re.compile(HLTH_SET_CMMN_PATTERN_BASE.pattern + r"""
    \s*\(                           # opening paren
        \s*
        (?:
            (?P<bind>:[A-Za-z][A-Za-z0-9_#$]*)  # Oracle-style bind variable
            |
            (?P<var>[A-Za-z][A-Za-z0-9_#$]*)    # plain identifier
        )
        \s*
    \)                              # closing paren
""", re.VERBOSE)


INLINE_COMMENT_PATTERN = re.compile(r"^(?!\s*--).*?--(.*)$")
PL_SQL_END_PATTERN = re.compile(r"(END\s*;)\s*(\S+)")

PCR_HISTORY_PATTERN_BASE = re.compile(r"INSERT_PCR_HISTORY\s*")
PCR_HISTORY_PATTERN_WITH_RITM = re.compile(PCR_HISTORY_PATTERN_BASE.pattern
                                           + r"\(\s*P_PCR_IDENTIFIER\s*=>\s*'\s*(?P<ritm_number>RITM\d{7})\s*'\s*,\s*P_DESCR\s*=>\s*'(?P<description>([^']|'')*)'\s*\)")

EFF_DATES_PATTERN = r"\b(EFF_BEGIN_DATE|EFF_END_DATE)\b\s*=\s*SYSDATE"
PL_SQL_VARIABLES_PATTERN = re.compile(
    r"\s*(?P<var_name>\w+)\s*(?:.*)\s*:=\s*(?P<var_value>.+?)\s*;")
HLTH_PROCEDURE_PATTERN = re.compile(r"HLTH_COMMON_PCR\.([\S]*)\((.*)\)")
# INSERT_ALL_NOT_LAST_PATTERN = SQL_DDL_PATTERNS.get("INSERT ALL")[0]
# INSERT_ALL_LAST_PATTERN = SQL_DDL_PATTERNS.get("INSERT ALL")[1]

DISCARD_STATEMENT_STARTING_WORDS = [
    "IF", "BEGIN", "END", "DECLARE", "/", "HLTH_COMMON_PCR"]

ORACLE = dialects.Oracle
SQLGLOT_SYSDATE = re.compile(r"CURRENT_TIMESTAMP\(.*\)")
