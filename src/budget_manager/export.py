"""Write analysis results and transaction data to CSV files."""
from pathlib import Path

import pandas as pd

from .analysis import category_ranking, monthly_summary
from .loader import REQUIRED_COLUMNS


def check_not_original(output, original):
    """Refuse to write over the original transaction file."""
    if Path(output).resolve() == Path(original).resolve():
        raise ValueError(f"refusing to overwrite the original transaction file {original}")


def export_reports(valid, invalid, source, out_dir="results"):
    """Save monthly summary, category ranking and invalid rows as CSV files.

    Returns the list of files written. Missing percentages are written as N/A.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tables = {
        "monthly_summary.csv": monthly_summary(valid),
        "category_ranking.csv": category_ranking(valid),
        "invalid_rows.csv": invalid,
    }
    written = []
    for name, table in tables.items():
        path = out_dir / name
        check_not_original(path, source)
        table.to_csv(path, index=False, na_rep="N/A", float_format="%.2f")
        written.append(path)
    return written


def transactions_to_csv(transactions, output, original):
    """Adapter from Practice 1: write the JSON transactions as a CSV with the six columns."""
    check_not_original(output, original)
    if not transactions:
        raise ValueError(f"no transactions in {original}; add some with the 'add' command first")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame([t.to_dict() for t in transactions], columns=REQUIRED_COLUMNS)
    table.to_csv(output, index=False, float_format="%.2f")
    return len(table)
