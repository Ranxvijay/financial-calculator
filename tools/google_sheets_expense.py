"""
google_sheets_expense.py

Finds or creates a "💰 Expense Tracker" Google Spreadsheet, appends a new expense
row with professional color formatting, and returns the spreadsheet URL.

Sheet layout:
  - "💳 Expenses"  : raw data log — dark header, alternating rows, category chips
  - "📊 Dashboard" : live stats, visual spend bars, top drainers, bar + pie charts

Authentication:
  - Shares credentials.json / token.json with google_docs_writer.py
  - Spreadsheet ID is cached in .expense_config.json at the project root

Required Google OAuth scopes:
  https://www.googleapis.com/auth/spreadsheets
  https://www.googleapis.com/auth/drive
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

load_dotenv()

# ── Auth ───────────────────────────────────────────────────────────────────────

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

PROJECT_ROOT   = Path(__file__).parent.parent
CREDENTIALS_FILE = PROJECT_ROOT / "credentials.json"
TOKEN_FILE     = PROJECT_ROOT / "token.json"
CONFIG_FILE    = PROJECT_ROOT / ".expense_config.json"

# ── Sheet metadata ─────────────────────────────────────────────────────────────

SHEET_TITLE  = "💰 Expense Tracker"
EXPENSES_TAB = "💳 Expenses"
DASHBOARD_TAB = "📊 Dashboard"

HEADERS = ["Date", "Vendor", "Category", "Amount", "Currency", "Note", "Month", "Logged At"]

CATEGORIES = [
    "Food & Dining", "Transport", "Shopping", "Entertainment",
    "Health", "Travel", "Utilities", "Other",
]

# ── Color palette ──────────────────────────────────────────────────────────────

def _rgb(r: int, g: int, b: int) -> dict:
    return {"red": r / 255, "green": g / 255, "blue": b / 255}


# Expenses tab
HEADER_BG  = _rgb(13,  27,  42)   # #0D1B2A  deep navy
HEADER_FG  = _rgb(255, 255, 255)
ROW_ALT    = _rgb(241, 247, 255)   # #F1F7FF  pale blue
ROW_BASE   = _rgb(255, 255, 255)

# Dashboard
DASH_TITLE_BG  = _rgb(13,  27,  42)   # deep navy
DASH_TITLE_FG  = _rgb(255, 255, 255)
SNAP_BG        = _rgb(30,  58,  92)   # #1E3A5C  mid navy (stats section)
SNAP_FG        = _rgb(255, 255, 255)
STAT_VAL_BG    = _rgb(232, 240, 254)  # #E8F0FE  light blue card
STAT_LABEL_BG  = _rgb(210, 227, 252)  # slightly darker card header
CAT_HEADER_BG  = _rgb(21,  101, 192)  # #1565C0  blue section header
CAT_HEADER_FG  = _rgb(255, 255, 255)
COL_HEADER_BG  = _rgb(224, 235, 250)  # light column headers
TOTAL_BG       = _rgb(21,  101, 192)  # same blue for totals
TOTAL_FG       = _rgb(255, 255, 255)
DRAIN_BG       = _rgb(183, 28,  28)   # #B71C1C  deep red drainers header
DRAIN_FG       = _rgb(255, 255, 255)
GOLD           = _rgb(255, 193,  7)   # #FFC107
SILVER         = _rgb(189, 189, 189)
BRONZE         = _rgb(188, 143, 143)

# Category chips (text, background)
CATEGORY_STYLES = {
    "Food & Dining":  (_rgb(188, 42,  32),  _rgb(252, 232, 230)),
    "Transport":      (_rgb(21,  101, 192), _rgb(227, 242, 253)),
    "Shopping":       (_rgb(106, 27,  154), _rgb(243, 229, 245)),
    "Entertainment":  (_rgb(230, 81,   0),  _rgb(255, 248, 225)),
    "Health":         (_rgb(46,  125,  50), _rgb(232, 245, 233)),
    "Travel":         (_rgb(0,   105,  92), _rgb(224, 247, 250)),
    "Utilities":      (_rgb(69,  90,  100), _rgb(236, 239, 241)),
    "Other":          (_rgb(97,  97,   97), _rgb(245, 245, 245)),
}

# Bar chart accent color
CHART_BLUE = {"red": 0.082, "green": 0.396, "blue": 0.753}


# ── Auth helpers ───────────────────────────────────────────────────────────────

def _get_credentials() -> Credentials:
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                raise FileNotFoundError(
                    f"credentials.json not found at {CREDENTIALS_FILE}. "
                    "See workflows/expense_tracker.md for Google OAuth setup."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())
    return creds


# ── Config ─────────────────────────────────────────────────────────────────────

def _load_config() -> dict:
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text())
    return {}


def _save_config(data: dict) -> None:
    CONFIG_FILE.write_text(json.dumps(data, indent=2))


# ── Spreadsheet bootstrap ──────────────────────────────────────────────────────

def _find_or_create_spreadsheet(drive_svc, sheets_svc) -> tuple[str, int, int]:
    """Returns (spreadsheet_id, expenses_sheet_id, dashboard_sheet_id)."""
    cfg = _load_config()
    if "spreadsheet_id" in cfg:
        return cfg["spreadsheet_id"], cfg["expenses_sheet_id"], cfg["dashboard_sheet_id"]

    body = {
        "properties": {"title": SHEET_TITLE},
        "sheets": [
            {"properties": {"title": EXPENSES_TAB,   "index": 0}},
            {"properties": {"title": DASHBOARD_TAB,  "index": 1}},
        ],
    }
    sheet = sheets_svc.spreadsheets().create(body=body).execute()
    spreadsheet_id = sheet["spreadsheetId"]

    sheet_map = {s["properties"]["title"]: s["properties"]["sheetId"] for s in sheet["sheets"]}
    expenses_id  = sheet_map[EXPENSES_TAB]
    dashboard_id = sheet_map[DASHBOARD_TAB]

    _setup_expenses_sheet(sheets_svc, spreadsheet_id, expenses_id)
    _setup_dashboard_sheet(sheets_svc, spreadsheet_id, dashboard_id)

    cfg = {
        "spreadsheet_id": spreadsheet_id,
        "expenses_sheet_id": expenses_id,
        "dashboard_sheet_id": dashboard_id,
    }
    _save_config(cfg)
    return spreadsheet_id, expenses_id, dashboard_id


# ── Expenses sheet setup ───────────────────────────────────────────────────────

def _setup_expenses_sheet(sheets_svc, spreadsheet_id: str, sheet_id: int) -> None:
    sheets_svc.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range=f"'{EXPENSES_TAB}'!A1",
        valueInputOption="RAW",
        body={"values": [HEADERS]},
    ).execute()

    requests = []

    # Freeze header
    requests.append({
        "updateSheetProperties": {
            "properties": {"sheetId": sheet_id, "gridProperties": {"frozenRowCount": 1}},
            "fields": "gridProperties.frozenRowCount",
        }
    })

    # Header formatting
    requests.append({
        "repeatCell": {
            "range": {"sheetId": sheet_id, "startRowIndex": 0, "endRowIndex": 1},
            "cell": {
                "userEnteredFormat": {
                    "backgroundColor": HEADER_BG,
                    "textFormat": {
                        "foregroundColor": HEADER_FG,
                        "bold": True,
                        "fontSize": 10,
                        "fontFamily": "Google Sans",
                    },
                    "horizontalAlignment": "CENTER",
                    "verticalAlignment": "MIDDLE",
                }
            },
            "fields": "userEnteredFormat(backgroundColor,textFormat,horizontalAlignment,verticalAlignment)",
        }
    })

    # Header row height
    requests.append({
        "updateDimensionProperties": {
            "range": {"sheetId": sheet_id, "dimension": "ROWS", "startIndex": 0, "endIndex": 1},
            "properties": {"pixelSize": 42},
            "fields": "pixelSize",
        }
    })

    # Column widths
    for i, width in enumerate([105, 175, 140, 90, 85, 210, 75, 155]):
        requests.append({
            "updateDimensionProperties": {
                "range": {"sheetId": sheet_id, "dimension": "COLUMNS", "startIndex": i, "endIndex": i + 1},
                "properties": {"pixelSize": width},
                "fields": "pixelSize",
            }
        })

    # Amount column: number format, right-aligned
    requests.append({
        "repeatCell": {
            "range": {"sheetId": sheet_id, "startRowIndex": 1, "startColumnIndex": 3, "endColumnIndex": 4},
            "cell": {
                "userEnteredFormat": {
                    "numberFormat": {"type": "NUMBER", "pattern": "#,##0.00"},
                    "horizontalAlignment": "RIGHT",
                }
            },
            "fields": "userEnteredFormat(numberFormat,horizontalAlignment)",
        }
    })

    # Category color chips (conditional formatting)
    for category, (fg, bg) in CATEGORY_STYLES.items():
        requests.append({
            "addConditionalFormatRule": {
                "rule": {
                    "ranges": [{"sheetId": sheet_id, "startRowIndex": 1, "startColumnIndex": 2, "endColumnIndex": 3}],
                    "booleanRule": {
                        "condition": {"type": "TEXT_EQ", "values": [{"userEnteredValue": category}]},
                        "format": {
                            "backgroundColor": bg,
                            "textFormat": {"foregroundColor": fg, "bold": True},
                        },
                    },
                },
                "index": 0,
            }
        })

    # Alternating row banding
    requests.append({
        "addBanding": {
            "bandedRange": {
                "bandedRangeId": 1,
                "range": {"sheetId": sheet_id, "startRowIndex": 1, "startColumnIndex": 0, "endColumnIndex": len(HEADERS)},
                "rowProperties": {
                    "headerColor": HEADER_BG,
                    "firstBandColor": ROW_BASE,
                    "secondBandColor": ROW_ALT,
                },
            }
        }
    })

    # Default data row height + font
    requests.append({
        "updateDimensionProperties": {
            "range": {"sheetId": sheet_id, "dimension": "ROWS", "startIndex": 1, "endIndex": 1000},
            "properties": {"pixelSize": 34},
            "fields": "pixelSize",
        }
    })
    requests.append({
        "repeatCell": {
            "range": {"sheetId": sheet_id, "startRowIndex": 1},
            "cell": {
                "userEnteredFormat": {
                    "verticalAlignment": "MIDDLE",
                    "textFormat": {"fontFamily": "Google Sans", "fontSize": 10},
                }
            },
            "fields": "userEnteredFormat(verticalAlignment,textFormat)",
        }
    })

    sheets_svc.spreadsheets().batchUpdate(
        spreadsheetId=spreadsheet_id,
        body={"requests": requests},
    ).execute()


# ── Dashboard sheet setup ──────────────────────────────────────────────────────
#
# Row layout (1-indexed):
#   1   : Title bar
#   2   : empty
#   3   : "📋 MONTHLY SNAPSHOT" section header
#   4   : Stat labels  (THIS MONTH TOTAL | TRANSACTIONS)
#   5   : Stat values
#   6   : Stat labels  (AVG PER TRANSACTION | TOP CATEGORY THIS MONTH)
#   7   : Stat values
#   8   : empty
#   9   : "📊 SPENDING BY CATEGORY" section header
#   10  : Column headers
#   11-18: 8 categories  ← chart data range
#   19  : TOTAL row
#   20  : empty
#   21  : "🔥 TOP BUDGET DRAINERS" section header
#   22  : Drainer column headers
#   23-25: Top 3 drainers
#   26  : empty
#   27+ : Charts (bar + pie)

def _setup_dashboard_sheet(sheets_svc, spreadsheet_id: str, sheet_id: int) -> None:
    tabs = EXPENSES_TAB  # shorthand for formula strings

    # ── Values ─────────────────────────────────────────────────────────────────
    # Category formula helpers (reference category table rows 11-18)
    month_formula = f"=SUMPRODUCT((TEXT('{tabs}'!A2:A,\"YYYY-MM\")=TEXT(TODAY(),\"YYYY-MM\"))*('{tabs}'!D2:D))"
    tx_formula    = f"=COUNTIF('{tabs}'!G2:G,TEXT(TODAY(),\"YYYY-MM\"))"
    avg_formula   = "=IFERROR(B5/D5,0)"
    top_cat       = '=IFERROR(INDEX($A$11:$A$18,MATCH(MAX($C$11:$C$18),$C$11:$C$18,0)),"—")'

    def cat_month(cat):
        return (
            f"=SUMPRODUCT(('{tabs}'!C2:C=\"{cat}\")"
            f"*(TEXT('{tabs}'!A2:A,\"YYYY-MM\")=TEXT(TODAY(),\"YYYY-MM\"))"
            f"*('{tabs}'!D2:D))"
        )
    def cat_all(cat):
        return f"=SUMIF('{tabs}'!C2:C,\"{cat}\",'{tabs}'!D2:D)"
    def cat_bar(row):
        return f"=IFERROR(REPT(\"█\",MAX(1,ROUND(C{row}/MAX($C$11:$C$18+0.01)*15,0))),\"·\")"
    def cat_pct(row):
        return f"=IFERROR(C{row}/SUM($C$11:$C$18),0)"

    def drainer_name(rank):
        return f'=IFERROR(INDEX($A$11:$A$18,MATCH(LARGE($C$11:$C$18,{rank}),$C$11:$C$18,0)),"—")'
    def drainer_month(rank):
        return f"=IFERROR(LARGE($C$11:$C$18,{rank}),0)"
    def drainer_all(rank):
        return f"=IFERROR(INDEX($D$11:$D$18,MATCH(LARGE($C$11:$C$18,{rank}),$C$11:$C$18,0)),0)"

    cat_rows = {}
    for i, cat in enumerate(CATEGORIES):
        row_num = 11 + i  # 1-indexed row
        cat_rows[cat] = row_num

    values = [
        # Row 1: Title
        ["💰  EXPENSE TRACKER", "", "", "", ""],
        # Row 2: empty
        [],
        # Row 3: Snapshot header
        ["📋  MONTHLY SNAPSHOT", "", "", "", ""],
        # Row 4: Stat labels
        ["THIS MONTH TOTAL", "", "TRANSACTIONS", "", ""],
        # Row 5: Stat values
        [month_formula, "", tx_formula, "", ""],
        # Row 6: Stat labels
        ["AVG PER TRANSACTION", "", "TOP CATEGORY THIS MONTH", "", ""],
        # Row 7: Stat values
        [avg_formula, "", top_cat, "", ""],
        # Row 8: empty
        [],
        # Row 9: Category section header
        ["📊  SPENDING BY CATEGORY", "", "", "", ""],
        # Row 10: Column headers
        ["Category", "Visual (this month)", "This Month", "All Time", "% of Total"],
    ]

    # Rows 11-18: categories
    for cat in CATEGORIES:
        row_num = cat_rows[cat]
        values.append([
            cat,
            cat_bar(row_num),
            cat_month(cat),
            cat_all(cat),
            cat_pct(row_num),
        ])

    # Row 19: TOTAL
    values.append(["TOTAL", "", "=SUM(C11:C18)", "=SUM(D11:D18)", ""])
    # Row 20: empty
    values.append([])
    # Row 21: Drainers header
    values.append(["🔥  TOP BUDGET DRAINERS (This Month)", "", "", "", ""])
    # Row 22: Drainer column headers
    values.append(["Rank", "Category", "This Month", "All Time", ""])
    # Rows 23-25: Top 3
    for rank, medal in enumerate(["🥇  #1", "🥈  #2", "🥉  #3"], start=1):
        values.append([medal, drainer_name(rank), drainer_month(rank), drainer_all(rank), ""])

    sheets_svc.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range=f"'{DASHBOARD_TAB}'!A1",
        valueInputOption="USER_ENTERED",
        body={"values": values},
    ).execute()

    # ── Formatting ─────────────────────────────────────────────────────────────
    requests = []

    def merge(r1, r2, c1, c2):
        """Merge cells (0-indexed, end exclusive)."""
        return {
            "mergeCells": {
                "range": {"sheetId": sheet_id, "startRowIndex": r1, "endRowIndex": r2, "startColumnIndex": c1, "endColumnIndex": c2},
                "mergeType": "MERGE_ALL",
            }
        }

    def section_header(r1, r2, bg, fg, font_size=11):
        return {
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": r1, "endRowIndex": r2},
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": bg,
                        "textFormat": {
                            "foregroundColor": fg,
                            "bold": True,
                            "fontSize": font_size,
                            "fontFamily": "Google Sans",
                        },
                        "verticalAlignment": "MIDDLE",
                        "horizontalAlignment": "LEFT",
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat,verticalAlignment,horizontalAlignment)",
            }
        }

    def row_height(r1, r2, px):
        return {
            "updateDimensionProperties": {
                "range": {"sheetId": sheet_id, "dimension": "ROWS", "startIndex": r1, "endIndex": r2},
                "properties": {"pixelSize": px},
                "fields": "pixelSize",
            }
        }

    def col_width(c1, c2, px):
        return {
            "updateDimensionProperties": {
                "range": {"sheetId": sheet_id, "dimension": "COLUMNS", "startIndex": c1, "endIndex": c2},
                "properties": {"pixelSize": px},
                "fields": "pixelSize",
            }
        }

    # Merges
    requests += [
        merge(0, 1, 0, 5),   # Title: A1:E1
        merge(2, 3, 0, 5),   # Snapshot header: A3:E3
        merge(3, 4, 0, 2),   # Stat label 1: A4:C4
        merge(3, 4, 2, 5),   # Stat label 2: C4:E4
        merge(4, 5, 0, 2),   # Stat value 1: A5:C5
        merge(4, 5, 2, 5),   # Stat value 2: C5:E5
        merge(5, 6, 0, 2),   # Stat label 3: A6:C6
        merge(5, 6, 2, 5),   # Stat label 4: C6:E6
        merge(6, 7, 0, 2),   # Stat value 3: A7:C7
        merge(6, 7, 2, 5),   # Stat value 4: C7:E7
        merge(8, 9, 0, 5),   # Category header: A9:E9
        merge(20, 21, 0, 5), # Drainers header: A21:E21
    ]

    # Row 1: Title bar
    requests.append(section_header(0, 1, DASH_TITLE_BG, DASH_TITLE_FG, font_size=16))
    requests.append(row_height(0, 1, 60))

    # Row 3: Snapshot header
    requests.append(section_header(2, 3, SNAP_BG, SNAP_FG, font_size=11))
    requests.append(row_height(2, 3, 40))

    # Rows 4, 6: Stat labels
    for r in [3, 5]:
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": r, "endRowIndex": r + 1},
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": STAT_LABEL_BG,
                        "textFormat": {
                            "bold": True,
                            "fontSize": 9,
                            "fontFamily": "Google Sans",
                            "foregroundColor": _rgb(30, 58, 92),
                        },
                        "verticalAlignment": "MIDDLE",
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat,verticalAlignment)",
            }
        })
        requests.append(row_height(r, r + 1, 28))

    # Rows 5, 7: Stat values — big numbers
    for r in [4, 6]:
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": r, "endRowIndex": r + 1},
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": STAT_VAL_BG,
                        "textFormat": {
                            "bold": True,
                            "fontSize": 18,
                            "fontFamily": "Google Sans",
                            "foregroundColor": _rgb(13, 27, 42),
                        },
                        "verticalAlignment": "MIDDLE",
                        "horizontalAlignment": "CENTER",
                        "numberFormat": {"type": "NUMBER", "pattern": "#,##0.00"},
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat,verticalAlignment,horizontalAlignment,numberFormat)",
            }
        })
        requests.append(row_height(r, r + 1, 52))

    # Row 9: Category section header
    requests.append(section_header(8, 9, CAT_HEADER_BG, CAT_HEADER_FG, font_size=11))
    requests.append(row_height(8, 9, 40))

    # Row 10: Column headers
    requests.append({
        "repeatCell": {
            "range": {"sheetId": sheet_id, "startRowIndex": 9, "endRowIndex": 10},
            "cell": {
                "userEnteredFormat": {
                    "backgroundColor": COL_HEADER_BG,
                    "textFormat": {
                        "bold": True,
                        "fontSize": 9,
                        "fontFamily": "Google Sans",
                        "foregroundColor": _rgb(30, 58, 92),
                    },
                    "horizontalAlignment": "CENTER",
                    "verticalAlignment": "MIDDLE",
                }
            },
            "fields": "userEnteredFormat(backgroundColor,textFormat,horizontalAlignment,verticalAlignment)",
        }
    })
    requests.append(row_height(9, 10, 32))

    # Rows 11-18: Category data — alternating + chip coloring
    for i, (cat, (fg, bg)) in enumerate(CATEGORY_STYLES.items()):
        r = 10 + i  # 0-indexed
        row_bg = ROW_BASE if i % 2 == 0 else ROW_ALT
        # Full row
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": r, "endRowIndex": r + 1},
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": row_bg,
                        "textFormat": {"fontFamily": "Google Sans", "fontSize": 10},
                        "verticalAlignment": "MIDDLE",
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat,verticalAlignment)",
            }
        })
        # Category chip (col A)
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": r, "endRowIndex": r + 1, "startColumnIndex": 0, "endColumnIndex": 1},
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": bg,
                        "textFormat": {"foregroundColor": fg, "bold": True, "fontFamily": "Google Sans", "fontSize": 10},
                        "horizontalAlignment": "LEFT",
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat,horizontalAlignment)",
            }
        })
        # Visual bar (col B): monospace-ish, dark color
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": r, "endRowIndex": r + 1, "startColumnIndex": 1, "endColumnIndex": 2},
                "cell": {
                    "userEnteredFormat": {
                        "textFormat": {"foregroundColor": fg, "fontSize": 9, "fontFamily": "Courier New"},
                    }
                },
                "fields": "userEnteredFormat(textFormat)",
            }
        })
        # Amount columns (C, D): number format, right-aligned
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": r, "endRowIndex": r + 1, "startColumnIndex": 2, "endColumnIndex": 4},
                "cell": {
                    "userEnteredFormat": {
                        "numberFormat": {"type": "NUMBER", "pattern": "#,##0.00"},
                        "horizontalAlignment": "RIGHT",
                    }
                },
                "fields": "userEnteredFormat(numberFormat,horizontalAlignment)",
            }
        })
        # % column (E): percent format
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": r, "endRowIndex": r + 1, "startColumnIndex": 4, "endColumnIndex": 5},
                "cell": {
                    "userEnteredFormat": {
                        "numberFormat": {"type": "PERCENT", "pattern": "0.0%"},
                        "horizontalAlignment": "CENTER",
                    }
                },
                "fields": "userEnteredFormat(numberFormat,horizontalAlignment)",
            }
        })
        requests.append(row_height(r, r + 1, 34))

    # Row 19: TOTAL row
    requests.append({
        "repeatCell": {
            "range": {"sheetId": sheet_id, "startRowIndex": 18, "endRowIndex": 19},
            "cell": {
                "userEnteredFormat": {
                    "backgroundColor": TOTAL_BG,
                    "textFormat": {
                        "foregroundColor": TOTAL_FG,
                        "bold": True,
                        "fontSize": 11,
                        "fontFamily": "Google Sans",
                    },
                    "horizontalAlignment": "RIGHT",
                    "verticalAlignment": "MIDDLE",
                    "numberFormat": {"type": "NUMBER", "pattern": "#,##0.00"},
                }
            },
            "fields": "userEnteredFormat(backgroundColor,textFormat,horizontalAlignment,verticalAlignment,numberFormat)",
        }
    })
    requests.append({
        "repeatCell": {
            "range": {"sheetId": sheet_id, "startRowIndex": 18, "endRowIndex": 19, "startColumnIndex": 0, "endColumnIndex": 1},
            "cell": {
                "userEnteredFormat": {"horizontalAlignment": "LEFT"}
            },
            "fields": "userEnteredFormat(horizontalAlignment)",
        }
    })
    requests.append(row_height(18, 19, 38))

    # Row 21: Drainers header
    requests.append(section_header(20, 21, DRAIN_BG, DRAIN_FG, font_size=11))
    requests.append(row_height(20, 21, 40))

    # Row 22: Drainer column headers
    requests.append({
        "repeatCell": {
            "range": {"sheetId": sheet_id, "startRowIndex": 21, "endRowIndex": 22},
            "cell": {
                "userEnteredFormat": {
                    "backgroundColor": _rgb(255, 235, 238),  # light red
                    "textFormat": {
                        "bold": True,
                        "fontSize": 9,
                        "fontFamily": "Google Sans",
                        "foregroundColor": DRAIN_BG,
                    },
                    "horizontalAlignment": "CENTER",
                    "verticalAlignment": "MIDDLE",
                }
            },
            "fields": "userEnteredFormat(backgroundColor,textFormat,horizontalAlignment,verticalAlignment)",
        }
    })
    requests.append(row_height(21, 22, 30))

    # Rows 23-25: Top 3 drainers
    drainer_colors = [
        (_rgb(255, 248, 225), GOLD),   # gold tint
        (_rgb(245, 245, 245), SILVER), # silver tint
        (_rgb(255, 240, 235), BRONZE), # bronze tint
    ]
    for i, (bg, medal_color) in enumerate(drainer_colors):
        r = 22 + i
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": r, "endRowIndex": r + 1},
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": bg,
                        "textFormat": {"fontFamily": "Google Sans", "fontSize": 11},
                        "verticalAlignment": "MIDDLE",
                        "numberFormat": {"type": "NUMBER", "pattern": "#,##0.00"},
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat,verticalAlignment,numberFormat)",
            }
        })
        # Rank cell: bold + medal color
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": r, "endRowIndex": r + 1, "startColumnIndex": 0, "endColumnIndex": 1},
                "cell": {
                    "userEnteredFormat": {
                        "textFormat": {"bold": True, "fontSize": 12, "foregroundColor": medal_color},
                    }
                },
                "fields": "userEnteredFormat(textFormat)",
            }
        })
        requests.append(row_height(r, r + 1, 38))

    # Column widths: A|B|C|D|E
    for i, px in enumerate([165, 145, 125, 125, 80]):
        requests.append(col_width(i, i + 1, px))

    # Default font for all non-formatted cells
    requests.append({
        "repeatCell": {
            "range": {"sheetId": sheet_id},
            "cell": {
                "userEnteredFormat": {
                    "textFormat": {"fontFamily": "Google Sans"},
                }
            },
            "fields": "userEnteredFormat(textFormat)",
        }
    })

    # ── Charts ─────────────────────────────────────────────────────────────────

    # Chart 1: Horizontal bar — This Month by Category (rows 11-18 = idx 10-18)
    requests.append({
        "addChart": {
            "chart": {
                "spec": {
                    "title": "This Month — Spending by Category",
                    "titleTextFormat": {
                        "bold": True,
                        "fontSize": 13,
                        "fontFamily": "Google Sans",
                    },
                    "basicChart": {
                        "chartType": "BAR",
                        "legendPosition": "NO_LEGEND",
                        "axis": [
                            {"position": "LEFT_AXIS",   "title": ""},
                            {"position": "BOTTOM_AXIS", "title": "Amount"},
                        ],
                        "domains": [{
                            "domain": {
                                "sourceRange": {
                                    "sources": [{
                                        "sheetId": sheet_id,
                                        "startRowIndex": 10,  # row 11 (0-indexed)
                                        "endRowIndex": 18,    # row 18 inclusive
                                        "startColumnIndex": 0,
                                        "endColumnIndex": 1,
                                    }]
                                }
                            }
                        }],
                        "series": [{
                            "series": {
                                "sourceRange": {
                                    "sources": [{
                                        "sheetId": sheet_id,
                                        "startRowIndex": 10,
                                        "endRowIndex": 18,
                                        "startColumnIndex": 2,  # col C (This Month)
                                        "endColumnIndex": 3,
                                    }]
                                }
                            },
                            "targetAxis": "BOTTOM_AXIS",
                            "color": CHART_BLUE,
                        }],
                        "headerCount": 0,
                    },
                },
                "position": {
                    "overlayPosition": {
                        "anchorCell": {"sheetId": sheet_id, "rowIndex": 27, "columnIndex": 0},
                        "widthPixels": 440,
                        "heightPixels": 320,
                    }
                },
            }
        }
    })

    # Chart 2: Pie chart — All-Time distribution
    requests.append({
        "addChart": {
            "chart": {
                "spec": {
                    "title": "All-Time Spending Distribution",
                    "titleTextFormat": {
                        "bold": True,
                        "fontSize": 13,
                        "fontFamily": "Google Sans",
                    },
                    "pieChart": {
                        "legendPosition": "RIGHT_LEGEND",
                        "domain": {
                            "sourceRange": {
                                "sources": [{
                                    "sheetId": sheet_id,
                                    "startRowIndex": 10,
                                    "endRowIndex": 18,
                                    "startColumnIndex": 0,
                                    "endColumnIndex": 1,
                                }]
                            }
                        },
                        "series": {
                            "sourceRange": {
                                "sources": [{
                                    "sheetId": sheet_id,
                                    "startRowIndex": 10,
                                    "endRowIndex": 18,
                                    "startColumnIndex": 3,  # col D (All Time)
                                    "endColumnIndex": 4,
                                }]
                            }
                        },
                        "threeDimensional": False,
                    },
                },
                "position": {
                    "overlayPosition": {
                        "anchorCell": {"sheetId": sheet_id, "rowIndex": 27, "columnIndex": 3},
                        "widthPixels": 380,
                        "heightPixels": 320,
                    }
                },
            }
        }
    })

    sheets_svc.spreadsheets().batchUpdate(
        spreadsheetId=spreadsheet_id,
        body={"requests": requests},
    ).execute()


# ── Public API ─────────────────────────────────────────────────────────────────

def log_expense(expense: dict) -> str:
    """
    Appends a new expense row to the Expenses tab and returns the spreadsheet URL.
    Dashboard auto-updates via live formulas — no extra API call needed.
    """
    creds = _get_credentials()
    sheets_svc = build("sheets", "v4", credentials=creds)
    drive_svc  = build("drive",  "v3", credentials=creds)

    spreadsheet_id, expenses_sheet_id, _ = _find_or_create_spreadsheet(drive_svc, sheets_svc)

    month     = expense["date"][:7]
    logged_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    row = [
        expense["date"],
        expense["vendor"],
        expense["category"],
        float(expense["amount"]),
        expense.get("currency", "INR"),
        expense.get("note", ""),
        month,
        logged_at,
    ]

    sheets_svc.spreadsheets().values().append(
        spreadsheetId=spreadsheet_id,
        range=f"'{EXPENSES_TAB}'!A:H",
        valueInputOption="USER_ENTERED",
        insertDataOption="INSERT_ROWS",
        body={"values": [row]},
    ).execute()

    _format_new_row(sheets_svc, spreadsheet_id, expenses_sheet_id, expense["category"])
    return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"


def refresh_dashboard() -> str:
    """
    Rebuilds the Dashboard tab from scratch (clears values, formatting, charts,
    then re-applies everything). Expense data is untouched.
    Returns the spreadsheet URL.
    """
    creds = _get_credentials()
    sheets_svc = build("sheets", "v4", credentials=creds)
    drive_svc  = build("drive",  "v3", credentials=creds)

    cfg = _load_config()
    if "spreadsheet_id" not in cfg:
        raise RuntimeError("No expense spreadsheet found. Log an expense first to initialize.")

    spreadsheet_id = cfg["spreadsheet_id"]
    dashboard_id   = cfg["dashboard_sheet_id"]

    # 1. Clear all values
    sheets_svc.spreadsheets().values().clear(
        spreadsheetId=spreadsheet_id,
        range=f"'{DASHBOARD_TAB}'!A1:Z200",
    ).execute()

    # 2. Get and delete existing charts on the dashboard sheet
    info = sheets_svc.spreadsheets().get(
        spreadsheetId=spreadsheet_id,
        includeGridData=False,
    ).execute()
    chart_delete_requests = []
    for sheet in info.get("sheets", []):
        if sheet["properties"]["sheetId"] == dashboard_id:
            for chart in sheet.get("charts", []):
                chart_delete_requests.append({
                    "deleteEmbeddedObject": {"objectId": chart["chartId"]}
                })
    if chart_delete_requests:
        sheets_svc.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body={"requests": chart_delete_requests},
        ).execute()

    # 3. Re-setup dashboard
    _setup_dashboard_sheet(sheets_svc, spreadsheet_id, dashboard_id)

    return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"


def _format_new_row(sheets_svc, spreadsheet_id: str, sheet_id: int, category: str) -> None:
    result = sheets_svc.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id,
        range=f"'{EXPENSES_TAB}'!A:A",
    ).execute()
    row_count = len(result.get("values", []))
    row_idx   = row_count - 1  # 0-based

    row_bg = ROW_BASE if row_idx % 2 == 0 else ROW_ALT

    sheets_svc.spreadsheets().batchUpdate(
        spreadsheetId=spreadsheet_id,
        body={
            "requests": [{
                "repeatCell": {
                    "range": {"sheetId": sheet_id, "startRowIndex": row_idx, "endRowIndex": row_idx + 1},
                    "cell": {
                        "userEnteredFormat": {
                            "backgroundColor": row_bg,
                            "verticalAlignment": "MIDDLE",
                            "textFormat": {"fontFamily": "Google Sans", "fontSize": 10},
                        }
                    },
                    "fields": "userEnteredFormat(backgroundColor,verticalAlignment,textFormat)",
                }
            }]
        },
    ).execute()


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--refresh":
        url = refresh_dashboard()
        print(f"Dashboard refreshed: {url}")
    else:
        sample = {
            "date": "2026-03-08",
            "vendor": "Zomato",
            "category": "Food & Dining",
            "amount": 349.00,
            "currency": "INR",
            "note": "Dinner order",
        }
        url = log_expense(sample)
        print(f"Expense logged: {url}")
