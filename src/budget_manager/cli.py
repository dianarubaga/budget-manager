
"""Command-line interface for the personal budget manager."""
import argparse
from datetime import date
import sys
from pathlib import Path
from .services import add_transaction, report, undo_transaction
from .storage import load_transactions, save_transactions
from .loader import load_transactions_csv
from .analysis import overview, monthly_summary, category_ranking, filter_transactions
from .export import export_reports, transactions_to_csv

DEFAULT_DATA = Path("data/transactions.json")


def show(title, table):
    """Print a titled pandas table with 2 decimals; missing percentages appear as N/A."""
    print(f"\n== {title} ==")
    print(table.to_string(index=False, na_rep="N/A", float_format="{:.2f}".format))


def show_invalid(invalid):
    """Print how many rows were rejected and why."""
    if invalid.empty:
        print("All rows are valid.")
    else:
        print(f"{len(invalid)} invalid row(s) were skipped (the file was not changed):")
        print(invalid[["line", "id", "reason"]].to_string(index=False))


def run_analyze(args):
    valid, invalid = load_transactions_csv(args.csv)
    print(f"File: {args.csv} | valid rows: {len(valid)} | invalid rows: {len(invalid)}")
    show_invalid(invalid)
    if valid.empty:
        print("No valid transactions to analyse.")
        return 1
    show("Overview per currency", overview(valid))
    show("Monthly summary", monthly_summary(valid))
    show("Expense ranking by category "
         "(share = category expenses / total expenses of the same currency)", category_ranking(valid))
    return 0


def run_filter(args):
    if args.month is None and args.category is None:
        raise ValueError("give at least --month YYYY-MM or --category NAME")
    valid, invalid = load_transactions_csv(args.csv)
    if not invalid.empty:
        print(f"Note: {len(invalid)} invalid row(s) skipped; run 'analyze' to see why.")
    selected = filter_transactions(valid, month=args.month, category=args.category)
    label = ", ".join(f"{name}={value}" for name, value in
                      [("month", args.month), ("category", args.category)] if value)
    if selected.empty:
        print(f"No valid transactions match {label}.")
        return 0
    show(f"Transactions where {label}", selected.assign(date=selected["date"].dt.strftime("%Y-%m-%d")))
    show("Overview of the selection", overview(selected))
    show("Expense share within the selection "
         "(share = category expenses / selection's total expenses of the same currency)",
         category_ranking(selected))
    return 0


def run_export(args):
    valid, invalid = load_transactions_csv(args.csv)
    if valid.empty:
        raise ValueError("no valid transactions to export")
    for path in export_reports(valid, invalid, args.csv, args.out_dir):
        print(f"Wrote {path}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Personal Budget Manager")
    parser.add_argument("--file", default=str(DEFAULT_DATA), help="JSON transaction file")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="Add a transaction")
    add.add_argument("kind", choices=["income", "expense"])
    add.add_argument("amount")
    add.add_argument("category")
    add.add_argument("--date", default=date.today().isoformat())
    commands.add_parser("list", help="List transactions")
    commands.add_parser("report", help="Show balance")
    commands.add_parser("undo", help="Undo last transaction")

    # Practice 2: pandas analysis of a CSV file
    analyze = commands.add_parser("analyze", help="Validate a CSV file and show summaries")
    analyze.add_argument("csv", help="CSV file with id,date,kind,category,amount,currency")
    filt = commands.add_parser("filter", help="Show transactions of a month and/or category")
    filt.add_argument("csv", help="CSV transaction file")
    filt.add_argument("--month", help="year-month, e.g. 2026-11")
    filt.add_argument("--category", help="category, e.g. food")
    export = commands.add_parser("export", help="Export monthly summary and category ranking to CSV")
    export.add_argument("csv", help="CSV transaction file")
    export.add_argument("--out-dir", default="results", help="folder for the exported CSV files")
    to_csv = commands.add_parser("to-csv", help="Convert the JSON transaction file (--file) to CSV")
    to_csv.add_argument("output", help="CSV file to create, e.g. data/my_transactions.csv")
    args = parser.parse_args(argv)

    try:
        if args.command == "analyze":
            return run_analyze(args)
        if args.command == "filter":
            return run_filter(args)
        if args.command == "export":
            return run_export(args)

        transactions = load_transactions(args.file)
        if args.command == "to-csv":
            count = transactions_to_csv(transactions, args.output, args.file)
            print(f"Wrote {count} transaction(s) from {args.file} to {args.output}")
        elif args.command == "add":
            transactions, transaction = add_transaction(transactions, args.kind, args.category, args.amount, args.date)
            save_transactions(args.file, transactions)
            print(f"Added transaction {transaction.id}")
        elif args.command == "list":
            if not transactions:
                print("No transactions yet.")
            for item in transactions:
                print(f"{item.id} | {item.date} | {item.kind:7} | {item.category:13} | {item.amount:.2f} {item.currency}")
        elif args.command == "report":
            if not transactions:
                print("No transactions yet.")
            # one report per currency, so EUR and USD are never added together
            for currency in sorted({t.currency for t in transactions}):
                same_currency = [t for t in transactions if t.currency == currency]
                income, expenses, balance = report(same_currency)
                print(f"Total income:   {income:.2f} {currency}")
                print(f"Total expenses: {expenses:.2f} {currency}")
                print(f"Balance:        {balance:.2f} {currency}")
        elif args.command == "undo":
            transactions, removed = undo_transaction(transactions)
            save_transactions(args.file, transactions)
            print(f"Undid transaction {removed.id}")
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
