"""Load a transaction CSV into pandas and separate valid rows from invalid rows.

Rules (the same as Practice 1, plus USD as a second currency):
- id:       "T" followed by digits (for example T001), unique in the file
- date:     a real calendar date written exactly as YYYY-MM-DD
- kind:     "income" or "expense" (lowercase)
- category: one of the categories in validation.CATEGORIES
- amount:   a number greater than 0 and finite (not inf), with "." as decimal point
- currency: one of validation.CURRENCIES (EUR or USD)

Nothing is corrected automatically: a row that breaks any rule is reported as
invalid together with every reason, and the original file is never modified.
"""
from pathlib import Path

import pandas as pd

from .validation import CATEGORIES, CURRENCIES, KINDS

REQUIRED_COLUMNS = ["id", "date", "kind", "category", "amount", "currency"]


def read_transactions_csv(path):
    """Read the CSV as text, check that the six required columns exist and
    add a "line" column with the line number of each row in the file.

    Raises FileNotFoundError if the file does not exist and ValueError if the
    file is empty, has no transactions, or is missing columns.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"file not found: {path}")
    try:
        # dtype=str and keep_default_na=False keep every value exactly as written:
        # an empty cell stays "" and "abc" stays "abc", so we can report it.
        raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError:
        raise ValueError(f"{path} is empty (no header and no transactions)") from None

    missing = [column for column in REQUIRED_COLUMNS if column not in raw.columns]
    if missing:
        raise ValueError(
            f"{path} is missing column(s): {', '.join(missing)}. "
            f"Required columns: {', '.join(REQUIRED_COLUMNS)}"
        )
    if raw.empty:
        raise ValueError(f"{path} has a header but no transactions (empty dataset)")
    raw = raw[REQUIRED_COLUMNS].copy()
    raw.insert(0, "line", file_line_numbers(path, len(raw)))  # where each row is in the file
    return raw


def file_line_numbers(path, row_count):
    """Line number in the file of each data row.

    pandas skips blank lines, so "index + 2" is wrong when the file has blank lines.
    Here we count the non-blank lines of the file instead: the first one is the header
    and the next ones are the rows. If the count does not match (for example a quoted
    value spanning two lines), we fall back to index + 2.
    """
    lines = [number for number, text in
             enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1)
             if text.strip()]
    if len(lines) - 1 == row_count:
        return lines[1:]
    return list(range(2, row_count + 2))


def find_problems(raw):
    """Return a Series with one text per row explaining why it is invalid ("" = valid)."""
    ids = raw["id"]
    amounts = pd.to_numeric(raw["amount"], errors="coerce")
    dates = pd.to_datetime(raw["date"], format="%Y-%m-%d", errors="coerce")
    duplicated = ids.ne("") & ids.duplicated(keep=False)
    id_counts = ids.map(ids.value_counts())

    # Each check is a boolean mask (True = problem) and the message to show.
    checks = [
        (ids.eq(""), "missing id"),
        (ids.ne("") & ~ids.str.fullmatch(r"T\d+"),
         "invalid id '" + ids + "' (expected T followed by digits, e.g. T001)"),
        (duplicated,
         "duplicate id " + ids + " (appears " + id_counts.astype(str) + " times; all copies rejected)"),
        (raw["date"].eq(""), "missing date"),
        (raw["date"].ne("") & (dates.isna() | ~raw["date"].str.fullmatch(r"\d{4}-\d{2}-\d{2}")),
         "invalid date '" + raw["date"] + "' (expected a real date as YYYY-MM-DD)"),
        (~raw["kind"].isin(KINDS),
         "invalid kind '" + raw["kind"] + "' (expected income or expense)"),
        (~raw["category"].isin(CATEGORIES),
         "unknown category '" + raw["category"] + "' (allowed: " + ", ".join(sorted(CATEGORIES)) + ")"),
        (raw["amount"].eq(""), "missing amount"),
        (raw["amount"].ne("") & amounts.isna(),
         "amount '" + raw["amount"] + "' is not a number (use . as decimal point)"),
        (amounts.notna() & (amounts.abs().eq(float("inf")) | amounts.le(0)),
         "amount " + raw["amount"] + " must be a finite number greater than 0"),
        (raw["currency"].eq(""), "missing currency"),
        (raw["currency"].ne("") & ~raw["currency"].isin(CURRENCIES),
         "unsupported currency '" + raw["currency"] + "' (allowed: " + ", ".join(sorted(CURRENCIES)) + ")"),
    ]

    problems = pd.Series([[] for _ in range(len(raw))], index=raw.index)
    for mask, message in checks:
        text = message if isinstance(message, pd.Series) else pd.Series(message, index=raw.index)
        for index in raw.index[mask]:
            problems[index].append(text[index])
    return problems.map("; ".join)


def validate_transactions(raw):
    """Split the raw text DataFrame into (valid, invalid).

    valid:   typed columns (date as datetime, amount as float), ready for analysis.
    invalid: the CSV line number, the original text values and the reason.
    """
    problems = find_problems(raw)
    is_valid = problems.eq("")

    invalid = raw.loc[~is_valid].copy()
    invalid["reason"] = problems[~is_valid]

    valid = raw.loc[is_valid].drop(columns="line")
    valid["date"] = pd.to_datetime(valid["date"], format="%Y-%m-%d")
    valid["amount"] = valid["amount"].astype(float)
    return valid.reset_index(drop=True), invalid.reset_index(drop=True)


def load_transactions_csv(path):
    """Read and validate a CSV file. Returns (valid, invalid) DataFrames."""
    return validate_transactions(read_transactions_csv(path))
