"""pandas analysis of valid transactions.

Every function expects the "valid" DataFrame returned by loader.load_transactions_csv
(columns: id, date, kind, category, amount, currency).

Currencies are never added together: every total, balance and percentage is
grouped by currency first.
"""
import re

import pandas as pd

from .validation import CATEGORIES


def add_derived_columns(transactions):
    """Return a copy with month, income and expenses columns.

    income   = amount if the row is income, otherwise 0
    expenses = amount if the row is an expense, otherwise 0
    This lets us use a plain sum() in every groupby below.
    """
    data = transactions.copy()
    data["month"] = data["date"].dt.to_period("M").astype(str)  # e.g. "2026-11"
    data["income"] = data["amount"].where(data["kind"] == "income", 0.0)
    data["expenses"] = data["amount"].where(data["kind"] == "expense", 0.0)
    return data


def overview(transactions):
    """Number of transactions, total income, total expenses and balance per currency."""
    data = add_derived_columns(transactions)
    result = data.groupby("currency", as_index=False).agg(
        transactions=("id", "count"),
        total_income=("income", "sum"),
        total_expenses=("expenses", "sum"),
    )
    result["balance"] = result["total_income"] - result["total_expenses"]
    return result.round(2)


def monthly_summary(transactions):
    """Income, expenses and balance for each currency and year-month."""
    data = add_derived_columns(transactions)
    result = data.groupby(["currency", "month"], as_index=False).agg(
        income=("income", "sum"),
        expenses=("expenses", "sum"),
    )
    result["balance"] = result["income"] - result["expenses"]
    return result.sort_values(["currency", "month"]).reset_index(drop=True).round(2)


def category_ranking(transactions):
    """Total spending per category, highest first, with each category's share.

    Denominator: share_of_expenses_pct = total_expenses of the category
                 / total expenses of the SAME currency * 100.
    The denominator is included as the column currency_total_expenses.
    If a currency has no expenses at all, its share is NaN (shown as "N/A")
    instead of dividing by zero.
    """
    data = add_derived_columns(transactions)
    result = data.groupby(["currency", "category"], as_index=False).agg(
        total_expenses=("expenses", "sum"),
    )
    result["currency_total_expenses"] = result.groupby("currency")["total_expenses"].transform("sum")

    has_expenses = result["currency_total_expenses"] > 0
    result["share_of_expenses_pct"] = (
        result["total_expenses"] / result["currency_total_expenses"] * 100
    ).where(has_expenses)  # NaN where the denominator is 0 -> printed as N/A

    # Keep categories that have spending; for a currency without any expenses keep
    # its rows so the N/A is visible instead of the currency silently disappearing.
    result = result[(result["total_expenses"] > 0) | ~has_expenses]
    result = result.sort_values(["currency", "total_expenses"], ascending=[True, False])
    return result.reset_index(drop=True).round(2)


def filter_transactions(transactions, month=None, category=None):
    """Return only the transactions of a year-month ("YYYY-MM") and/or category."""
    result = transactions.copy()
    if month is not None:
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            raise ValueError(f"invalid month '{month}'; use YYYY-MM, for example 2026-11")
        result = result[result["date"].dt.to_period("M").astype(str) == month]
    if category is not None:
        if category not in CATEGORIES:
            raise ValueError(f"unknown category '{category}'; allowed: {', '.join(sorted(CATEGORIES))}")
        result = result[result["category"] == category]
    return result.reset_index(drop=True)
