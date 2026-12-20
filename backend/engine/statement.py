"""Read a person's real payment history: money in, money out, and who paid.

Accepts the CSV or Excel statement of a bank or UPI app. Only work income is counted. Every credit that is left out
keeps a reason, so that the worker and the lender can see why.
"""

import csv
import io
import re
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from xml.etree import ElementTree

import numpy as np

from engine.forecast import HISTORY_DAYS, MONTH, EarningPattern
from engine.workers import Budget

# Registered names of companies that pay gig workers, with the kind of work they pay for.
# They are matched on the sender, never on the note, because anyone can type a note.
PLATFORMS = {
    "BUNDL TECHNOLOGIES": ("Swiggy", "Delivery and rides"),
    "SWIGGY": ("Swiggy", "Delivery and rides"),
    "ETERNAL LIMITED": ("Zomato", "Delivery and rides"),
    "ZOMATO": ("Zomato", "Delivery and rides"),
    "BLINK COMMERCE": ("Blinkit", "Delivery and rides"),
    "KIRANAKART": ("Zepto", "Delivery and rides"),
    "UBER INDIA": ("Uber", "Delivery and rides"),
    "ANI TECHNOLOGIES": ("Ola", "Delivery and rides"),
    "ROPPEN TRANSPORTATION": ("Rapido", "Delivery and rides"),
    "SMARTSHIFT LOGISTICS": ("Porter", "Delivery and rides"),
    "URBAN COMPANY": ("Urban Company", "Home services"),
    "URBANCLAP": ("Urban Company", "Home services"),
    "NOBROKER": ("NoBroker", "Home services"),
    "UPWORK": ("Upwork", "Freelancer"),
    "FIVERR": ("Fiverr", "Freelancer"),
    "PAYONEER": ("Payoneer", "Freelancer"),
    "GOOGLE ASIA": ("YouTube", "Creator"),
    "GOOGLE IRELAND": ("YouTube", "Creator"),
    "META PLATFORMS": ("Instagram", "Creator"),
    "FACEBOOK INDIA": ("Instagram", "Creator"),
}
COMPANY_WORDS = re.compile(r"\b(PVT|PRIVATE|LTD|LIMITED|LLP|INC|MEDIA|STUDIOS?|AGENCY|ENTERPRISES?|SOLUTIONS|BRANDS?)\b")
LENDER_WORDS = re.compile(r"\b(LOANS?|FINANCE|FINSERV|FINCORP|CAPITAL|CREDIT|BANK|KREDIT\w*|KREDITBEE|MPOKKET|LENDING)\b")
REFUND_WORDS = re.compile(r"\b(REFUND|REVERSAL|REVERSED|CASHBACK|INTEREST|REWARD)\b")

ROUND_TRIP_DAYS = 3
REGULAR_PAYMENTS = 3
MANY_CUSTOMERS = 10  # Different people who paid. Fewer than this looks like friends and family.
LEAST_LIVING_SHARE = 0.5  # Nobody is assumed to live on less than this share of their income.
MOST_ROWS = 20_000


class StatementError(ValueError):
    """The file cannot be read as a statement."""


@dataclass(frozen=True)
class Transaction:
    date: date
    party: str
    note: str
    amount: int  # Positive is money in, negative is money out.
    balance: int | None = None
    reference: str = ""


@dataclass
class Reading:
    """What a payment history says about someone's work."""

    daily_income: np.ndarray  # The last 180 days, or fewer for a new user
    by_source: dict[str, int]
    work_type: str
    ignored: list[dict]
    budget: Budget
    other_loans: int  # Paid to other lenders in the last 30 days


# Understanding the history

def read_history(transactions: list[Transaction], owner: str = "", skip: str = "", today: date | None = None) -> Reading:
    """`owner` is the account holder's name. `skip` is the name on our own debits, which are not living costs.

    `today` is the last day to read. Without it, the history ends on the day of the latest payment.
    """
    if not transactions:
        raise StatementError("There are no payments to read yet")
    today = today or max(item.date for item in transactions)
    first = max(min(item.date for item in transactions), today - timedelta(days=HISTORY_DAYS - 1))
    recent = sorted((item for item in transactions if item.date >= first), key=lambda item: item.date)
    sources, reasons = _sort_credits(recent, owner.upper())

    income = np.zeros((today - first).days + 1)
    by_source, kinds, ignored = defaultdict(int), defaultdict(int), []
    for item, source, reason in zip(recent, sources, reasons):
        if source:
            name, kind = source
            income[(item.date - first).days] += item.amount
            by_source[name] += item.amount
            kinds[kind] += item.amount
        elif reason:
            ignored.append({"date": item.date.isoformat(), "party": item.party, "note": item.note,
                            "amount": item.amount, "reason": reason})
    returned = {(item["party"], item["amount"]) for item in ignored if item["reason"] == ROUND_TRIP}
    spending = [item for item in recent if item.amount < 0 and (item.party, -item.amount) not in returned
                and item.party != skip and item.party.upper() != owner.upper()]
    month_ago = today - timedelta(days=MONTH)
    return Reading(
        daily_income=income, by_source=dict(sorted(by_source.items(), key=lambda pair: -pair[1])),
        work_type=_kind_of_work(kinds), ignored=ignored,
        budget=_learn_budget(income, spending, recent, first),
        other_loans=-sum(item.amount for item in spending
                         if item.date > month_ago and LENDER_WORDS.search(item.party.upper())),
    )


ROUND_TRIP = "Money went out and came back"


def _sort_credits(items, owner):
    """For each payment: where the work income came from, or why it does not count. Both are None for money out."""
    sent, received, payments, people = defaultdict(int), defaultdict(int), defaultdict(int), set()
    outgoing = defaultdict(list)
    for item in items:
        name = item.party.upper()
        if item.amount < 0:
            sent[name] -= item.amount
            outgoing[name].append(item)
        else:
            received[name] += item.amount
            payments[name] += 1
            if not (_platform(name) or COMPANY_WORDS.search(name) or LENDER_WORDS.search(name)):
                people.add(name)
    customers = {name for name in people if not sent[name] and name != owner}
    has_customers = len(customers) >= MANY_CUSTOMERS

    def judge(item):
        name, note = item.party.upper(), item.note.upper()
        if item.amount < 0:
            return None, None
        if any(abs(other.date - item.date).days <= ROUND_TRIP_DAYS and abs(other.amount + item.amount) <= 0.05 * item.amount
               for other in outgoing[name]):
            return None, ROUND_TRIP
        if REFUND_WORDS.search(note) or REFUND_WORDS.search(name):
            return None, "Refund or cashback"
        if platform := _platform(name):
            # Riders are customers too. A refund for one order must not look like work.
            is_work = payments[name] >= REGULAR_PAYMENTS and received[name] > sent[name]
            return (platform, None) if is_work else (None, "Too few payments to be work")
        if LENDER_WORDS.search(name):
            return None, "Loan or bank credit"
        if COMPANY_WORDS.search(name):
            if sent[name] > received[name]:
                return None, "A shop you pay, not a client"
            return ("Company clients", "Freelancer"), None
        if any(platform.upper() in note for platform, _ in PLATFORMS.values()):
            return None, "Note says payout, sender is a person"
        if name == owner:
            return None, "Your own transfer"
        if has_customers and name in customers:
            return ("Direct customers", "Home services"), None
        return None, "Personal transfer"

    judged = [judge(item) for item in items]
    return [source for source, _ in judged], [reason for _, reason in judged]


def _kind_of_work(kinds) -> str:
    """Brands and other companies pay all kinds of workers, so an app that pays the person says more."""
    known = {kind: total for kind, total in kinds.items() if kind != "Freelancer"} or kinds
    return max(known, key=known.get, default="Not known yet")


def _platform(name: str):
    return next((platform for registered, platform in PLATFORMS.items() if registered in name), None)


def _learn_budget(income, spending, items, first) -> Budget:
    """Living cost is what the cheaper months cost, because that is what the person can live on when money is tight."""
    days = len(income)
    spent = np.zeros(days)
    for item in spending:
        spent[(item.date - first).days] -= item.amount
    window = min(MONTH, days)
    months = np.convolve(spent, np.ones(window), "valid") / window
    daily_income = max(income.mean(), 50.0)
    living_cost = max(float(np.quantile(months, 0.25)), LEAST_LIVING_SHARE * daily_income)

    gap = EarningPattern.from_history(income).payout_gap
    balances = [item.balance for item in items if item.balance is not None]
    usual_cushion = float(np.median(balances)) / living_cost if balances else 1.2 * gap
    return Budget(living_cost=round(living_cost), cushion_days=float(np.clip(usual_cushion, 5, 35)),
                  spend_rate=0.12 if gap < 10 else 0.05)


# Reading files

DATE_FORMATS = ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%y", "%d %b %Y", "%d-%b-%Y", "%d-%b-%y",
                "%d %b %y", "%b %d %Y", "%d %B %Y", "%d.%m.%Y")
COLUMNS = {  # Our name for each column, and what banks and UPI apps call it
    "date": ("date", "txn date", "transaction date", "value date", "tran date", "date & time"),
    "party": ("name", "paid to", "received from", "other party", "counterparty", "payee"),
    "description": ("narration", "description", "particulars", "transaction details", "remarks", "details",
                    "transaction remarks"),
    "note": ("note", "comment", "message", "tags"),
    "out": ("debit", "withdrawal", "withdrawals", "withdrawal amt", "debit amount", "withdrawal amount", "paid out", "dr"),
    "in": ("credit", "deposit", "deposits", "deposit amt", "credit amount", "deposit amount", "paid in", "cr"),
    "amount": ("amount", "transaction amount", "txn amount"),
    "direction": ("type", "dr/cr", "cr/dr", "transaction type", "debit/credit", "dr / cr"),
    "balance": ("balance", "closing balance", "available balance", "running balance", "balance amount"),
    "reference": ("upi ref no", "utr", "ref no", "reference no", "transaction id", "chq/ref no", "chq./ref.no", "rrn",
                  "reference"),
}
HEADER_ROWS = 40  # Statements often start with the account holder's details.


def read_file(content: bytes) -> list[Transaction]:
    rows = _read_excel(content) if content[:2] == b"PK" else _read_csv(content)
    for position, row in enumerate(rows[:HEADER_ROWS]):
        columns = _find_columns(row)
        if "date" in columns and columns.keys() & {"amount", "in"} and columns.keys() & {"party", "description"}:
            break
    else:
        raise StatementError("We could not find the date, name and amount columns. Download the CSV or Excel statement "
                             "from your bank or UPI app and try again")
    if len(rows) > MOST_ROWS:
        raise StatementError("This file is too long. Choose the last 6 months")
    found = [item for row in rows[position + 1:] if (item := _read_row(row, columns))]
    if not found:
        raise StatementError("We found no payments in this file")
    return found


def merge(known: list[Transaction], new: list[Transaction]) -> list[Transaction]:
    """Payments that are not known yet. The same payment shows in both a bank statement and a UPI app's history."""
    references = {item.reference for item in known if item.reference}
    seen = defaultdict(int)
    for item in known:
        seen[item.date, item.amount] += 1
    fresh = []
    for item in new:
        if item.reference and item.reference in references:
            continue
        if seen[item.date, item.amount]:
            seen[item.date, item.amount] -= 1
            continue
        fresh.append(item)
    return fresh


def _find_columns(row) -> dict[str, int]:
    columns = {}
    for position, cell in enumerate(row):
        title = re.sub(r"\((inr|rs\.?|₹)\)|[₹.:*]|\binr\b", "", str(cell).lower()).strip()
        for name, titles in COLUMNS.items():
            if name not in columns and title in {item.replace(".", "") for item in titles}:
                columns[name] = position
                break
    return columns


def _read_row(row, columns) -> Transaction | None:
    cell = {name: str(row[position]).strip() if position < len(row) else "" for name, position in columns.items()}
    day = _read_date(cell["date"])
    if not day:
        return None
    if "amount" in cell:
        amount = _read_money(cell["amount"])
        direction = cell.get("direction", "").upper()
        money_out = direction.startswith(("D", "PAID", "SENT")) or cell["amount"].upper().rstrip(" .").endswith("DR")
        amount = -abs(amount) if amount and money_out else amount
    else:
        amount = (_read_money(cell["in"]) or 0) - abs(_read_money(cell.get("out", "")) or 0)
    if not amount:
        return None
    party, note = cell.get("party", ""), cell.get("note", "")
    reference = cell.get("reference", "")
    if not party:
        party, hidden_note, hidden_reference = _split_narration(cell["description"])
        note, reference = note or hidden_note, reference or hidden_reference
    balance = _read_money(cell.get("balance", ""))
    return Transaction(day, party[:80], note[:80], round(amount), None if balance is None else round(balance),
                       reference.lstrip("0")[:40])


def _split_narration(text: str) -> tuple[str, str, str]:
    """Banks pack everything in one line, such as UPI/CR/534512345678/BUNDL TECHNOLOGIES/HDFC/name@bank/note.

    The payer's name comes before the user's own note, so a name typed in the note is never read as the payer.
    """
    text = re.sub(r"^(paid to|received from|money sent to|transfer to|transfer from)\s+", "", text.strip(), flags=re.I)
    parts = [part.strip() for part in re.split(r"[/\-*]", text) if part.strip()]
    reference = next((part for part in parts if re.fullmatch(r"\d{12}", part)), "")
    names = [part for part in parts if re.search(r"[A-Za-z]{3}", part) and "@" not in part
             and not re.fullmatch(r"(UPI\w*|NEFT\w*|IMPS\w*|RTGS\w*|ACH|NACH|P2[AMVP]|CR|DR|[A-Z]{4}0\w{6})", part, re.I)]
    return (names[0] if names else text), (names[-1] if len(names) > 1 else ""), reference


def _read_date(text: str) -> date | None:
    if re.fullmatch(r"\d{5}(\.\d+)?", text):  # Excel counts days from this date.
        return date(1899, 12, 30) + timedelta(days=int(float(text)))
    text = re.sub(r"[T ]\d{1,2}:\d{2}.*$", "", text.replace(",", " ")).strip()
    text = re.sub(r"\s+", " ", text)
    for style in DATE_FORMATS:
        try:
            return datetime.strptime(text, style).date()
        except ValueError:
            continue
    return None


def _read_money(text: str) -> float | None:
    found = re.search(r"(-?)\s*\D*?(\d[\d,]*\.?\d*)", text.replace("₹", "").replace("Rs.", ""))
    if not found:
        return None
    value = float(found[2].replace(",", ""))
    return -value if "-" in text.split(found[2])[0] else value


def _read_csv(content: bytes) -> list[list[str]]:
    for encoding in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise StatementError("This file is not a CSV or Excel statement")
    if "\x00" in text or text.startswith("%PDF"):
        raise StatementError("PDF statements are not supported yet. Download the CSV or Excel statement")
    separator = max(",;\t|", key=text[:5000].count)
    return list(csv.reader(io.StringIO(text), delimiter=separator))


SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
LARGEST_SHEET = 30_000_000  # Bytes, after unpacking


def _read_excel(content: bytes) -> list[list[str]]:
    """An .xlsx file is a zip of XML files. Uses the sheet with the most data."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as book:
            sheets = [item for item in book.infolist() if item.filename.startswith("xl/worksheets/sheet")]
            largest = max(sheets, key=lambda item: item.file_size)
            names = {item.filename: item.file_size for item in book.infolist()}
            texts_file = "xl/sharedStrings.xml"
            if largest.file_size + names.get(texts_file, 0) > LARGEST_SHEET:
                raise StatementError("This file is too long. Choose the last 6 months")
            texts = []
            if texts_file in names:
                texts = ["".join(part.text or "" for part in item.iter(f"{SHEET}t"))
                         for item in ElementTree.fromstring(book.read(texts_file))]
            sheet = ElementTree.fromstring(book.read(largest.filename))
    except (zipfile.BadZipFile, ValueError, KeyError, ElementTree.ParseError) as error:
        if isinstance(error, StatementError):
            raise
        raise StatementError("This Excel file cannot be read. Remove its password or download the CSV") from error
    return [_read_excel_row(row, texts) for row in sheet.iter(f"{SHEET}row")]


def _read_excel_row(row, texts) -> list[str]:
    cells = {}
    for cell in row.iter(f"{SHEET}c"):
        letters = re.match(r"[A-Z]+", cell.get("r", "A"))[0]
        position = 0
        for letter in letters:
            position = position * 26 + ord(letter) - 64
        value = cell.find(f"{SHEET}v")
        text = "".join(part.text or "" for part in cell.iter(f"{SHEET}t")) if value is None else value.text or ""
        cells[position - 1] = texts[int(text)] if cell.get("t") == "s" and text else text
    return [cells.get(position, "") for position in range(max(cells, default=-1) + 1)]
