"""Tests for Practice 2: pandas loading, validation, analysis and export.

Expected values were calculated by hand from data/sample_valid.csv:
EUR income  = 1500 + 120 + 1500                                  = 3120.00
EUR expense = Oct 853.15 + Nov 885.00                             = 1738.15
USD income  = 400.00, USD expense = 30 + 25                       = 55.00
"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from budget_manager.analysis import category_ranking, filter_transactions, monthly_summary, overview
from budget_manager.cli import main
from budget_manager.export import export_reports
from budget_manager.loader import load_transactions_csv

DATA = Path(__file__).resolve().parent.parent / "data"
VALID_CSV = DATA / "sample_valid.csv"
INVALID_CSV = DATA / "sample_invalid.csv"


def write_csv(folder, text):
    """Create a small CSV file inside a temporary folder and return its path."""
    path = Path(folder) / "test.csv"
    path.write_text(text, encoding="utf-8")
    return path


class TestNormalSummary(unittest.TestCase):
    def setUp(self):
        self.valid, self.invalid = load_transactions_csv(VALID_CSV)

    def test_all_sample_rows_are_valid(self):
        self.assertEqual(len(self.valid), 24)
        self.assertEqual(len(self.invalid), 0)

    def test_overview_per_currency(self):
        result = overview(self.valid).set_index("currency")
        self.assertEqual(result.loc["EUR", "transactions"], 21)
        self.assertAlmostEqual(result.loc["EUR", "total_income"], 3120.00)
        self.assertAlmostEqual(result.loc["EUR", "total_expenses"], 1738.15)
        self.assertAlmostEqual(result.loc["EUR", "balance"], 1381.85)
        self.assertEqual(result.loc["USD", "transactions"], 3)
        self.assertAlmostEqual(result.loc["USD", "total_income"], 400.00)
        self.assertAlmostEqual(result.loc["USD", "total_expenses"], 55.00)
        self.assertAlmostEqual(result.loc["USD", "balance"], 345.00)

    def test_monthly_summary(self):
        result = monthly_summary(self.valid)
        self.assertEqual(result[["currency", "month"]].values.tolist(),
                         [["EUR", "2026-10"], ["EUR", "2026-11"], ["USD", "2026-11"]])
        october = result[(result["currency"] == "EUR") & (result["month"] == "2026-10")].iloc[0]
        self.assertAlmostEqual(october["income"], 1620.00)
        self.assertAlmostEqual(october["expenses"], 853.15)
        self.assertAlmostEqual(october["balance"], 766.85)

    def test_category_ranking_and_percentages(self):
        result = category_ranking(self.valid)
        eur = result[result["currency"] == "EUR"]
        self.assertEqual(eur["category"].tolist(),
                         ["housing", "food", "entertainment", "transport", "other"])
        housing = eur.iloc[0]
        self.assertAlmostEqual(housing["total_expenses"], 1200.00)
        self.assertAlmostEqual(housing["currency_total_expenses"], 1738.15)  # the denominator
        self.assertAlmostEqual(housing["share_of_expenses_pct"], 69.04)
        usd = result[result["currency"] == "USD"]
        self.assertEqual(usd["share_of_expenses_pct"].tolist(), [54.55, 45.45])

    def test_currencies_are_never_added_together(self):
        result = overview(self.valid)
        self.assertEqual(sorted(result["currency"]), ["EUR", "USD"])
        self.assertNotIn(3520.00, result["total_income"].tolist())  # 3120 EUR + 400 USD


class TestFilter(unittest.TestCase):
    def setUp(self):
        self.valid, _ = load_transactions_csv(VALID_CSV)

    def test_filter_month_and_category(self):
        result = filter_transactions(self.valid, month="2026-11", category="food")
        self.assertEqual(result["id"].tolist(), ["T014", "T019", "T021", "T024"])
        self.assertAlmostEqual(result["amount"].sum(), 167.40)

    def test_filter_month_only(self):
        result = filter_transactions(self.valid, month="2026-10")
        self.assertEqual(len(result), 11)

    def test_filter_rejects_bad_month_and_category(self):
        with self.assertRaises(ValueError):
            filter_transactions(self.valid, month="2026-13")
        with self.assertRaises(ValueError):
            filter_transactions(self.valid, category="shopping")


class TestBoundaryCases(unittest.TestCase):
    def setUp(self):
        self.valid, _ = load_transactions_csv(VALID_CSV)

    def test_zero_expenses_gives_na_not_division_by_zero(self):
        salary_only = filter_transactions(self.valid, category="salary")
        result = category_ranking(salary_only)
        self.assertEqual(result["currency_total_expenses"].tolist(), [0.0, 0.0])
        self.assertTrue(result["share_of_expenses_pct"].isna().all())  # printed as N/A

    def test_filter_with_no_matches_is_empty(self):
        result = filter_transactions(self.valid, month="2025-01")
        self.assertTrue(result.empty)
        self.assertTrue(overview(result).empty)

    def test_smallest_amount_is_valid_and_zero_is_not(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_csv(folder, "id,date,kind,category,amount,currency\n"
                                     "T001,2026-11-01,expense,food,0.01,EUR\n"
                                     "T002,2026-11-01,expense,food,0,EUR\n")
            valid, invalid = load_transactions_csv(path)
        self.assertEqual(valid["id"].tolist(), ["T001"])
        self.assertEqual(invalid["id"].tolist(), ["T002"])

    def test_leap_day_is_valid_only_in_leap_year(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_csv(folder, "id,date,kind,category,amount,currency\n"
                                     "T001,2028-02-29,expense,food,5,EUR\n"
                                     "T002,2026-02-29,expense,food,5,EUR\n")
            valid, invalid = load_transactions_csv(path)
        self.assertEqual(valid["id"].tolist(), ["T001"])
        self.assertEqual(invalid["id"].tolist(), ["T002"])


class TestInvalidData(unittest.TestCase):
    def test_invalid_sample_rows_and_reasons(self):
        before = INVALID_CSV.read_bytes()
        valid, invalid = load_transactions_csv(INVALID_CSV)
        self.assertEqual(valid["id"].tolist(), ["T101", "T102", "T119"])
        self.assertEqual(len(invalid), 18)
        reasons = dict(zip(invalid["line"], invalid["reason"]))
        self.assertIn("duplicate id T103", reasons[4])
        self.assertIn("duplicate id T103", reasons[5])
        self.assertIn("invalid date '2026-02-30'", reasons[6])
        self.assertIn("amount -20.00 must be a finite number greater than 0", reasons[9])
        self.assertIn("amount '12,50' is not a number", reasons[13])
        self.assertIn("unsupported currency 'GBP'", reasons[18])
        self.assertEqual(INVALID_CSV.read_bytes(), before)  # original file not changed

    def test_row_with_several_problems_lists_all_reasons(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_csv(folder, "id,date,kind,category,amount,currency\n"
                                     "T001,2026-02-30,expense,shopping,abc,EUR\n")
            _, invalid = load_transactions_csv(path)
        reason = invalid.loc[0, "reason"]
        self.assertIn("invalid date", reason)
        self.assertIn("unknown category 'shopping'", reason)
        self.assertIn("amount 'abc' is not a number", reason)

    def test_line_numbers_are_correct_with_blank_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_csv(folder, "\n"
                                     "id,date,kind,category,amount,currency\n"
                                     "T001,2026-11-01,income,salary,10,EUR\n"
                                     "\n"
                                     "T002,2026-11-02,expense,food,-5,EUR\n")
            _, invalid = load_transactions_csv(path)
        self.assertEqual(invalid["line"].tolist(), [5])  # line 5 in the file, not 3

    def test_missing_column_is_reported(self):
        with self.assertRaisesRegex(ValueError, "missing column\\(s\\): currency"):
            load_transactions_csv(DATA / "sample_missing_column.csv")

    def test_empty_dataset_is_reported(self):
        with self.assertRaisesRegex(ValueError, "no transactions"):
            load_transactions_csv(DATA / "sample_empty.csv")

    def test_missing_file_is_reported(self):
        with self.assertRaises(FileNotFoundError):
            load_transactions_csv(DATA / "does_not_exist.csv")


class TestExport(unittest.TestCase):
    def test_export_and_read_back(self):
        valid, invalid = load_transactions_csv(VALID_CSV)
        with tempfile.TemporaryDirectory() as folder:
            export_reports(valid, invalid, VALID_CSV, folder)
            monthly = pd.read_csv(Path(folder) / "monthly_summary.csv")
            ranking = pd.read_csv(Path(folder) / "category_ranking.csv")
        self.assertEqual(list(monthly.columns), ["currency", "month", "income", "expenses", "balance"])
        self.assertEqual(monthly["balance"].tolist(), [766.85, 615.00, 345.00])
        self.assertEqual(list(ranking.columns), ["currency", "category", "total_expenses",
                                                 "currency_total_expenses", "share_of_expenses_pct"])
        self.assertEqual(ranking.loc[0, "category"], "housing")
        self.assertAlmostEqual(ranking.loc[0, "share_of_expenses_pct"], 69.04)

    def test_na_is_written_and_read_back(self):
        valid, invalid = load_transactions_csv(VALID_CSV)
        salary_only = filter_transactions(valid, category="salary")
        with tempfile.TemporaryDirectory() as folder:
            export_reports(salary_only, invalid, VALID_CSV, folder)
            text = (Path(folder) / "category_ranking.csv").read_text(encoding="utf-8")
            ranking = pd.read_csv(Path(folder) / "category_ranking.csv")
        self.assertIn("N/A", text)
        self.assertTrue(ranking["share_of_expenses_pct"].isna().all())

    def test_export_never_overwrites_original(self):
        with tempfile.TemporaryDirectory() as folder:
            original = Path(folder) / "monthly_summary.csv"
            original.write_text(VALID_CSV.read_text(encoding="utf-8"), encoding="utf-8")
            before = original.read_bytes()
            valid, invalid = load_transactions_csv(original)
            with self.assertRaises(ValueError):
                export_reports(valid, invalid, original, folder)
            self.assertEqual(original.read_bytes(), before)

    def test_cli_export_command(self):
        with tempfile.TemporaryDirectory() as folder:
            result = main(["export", str(VALID_CSV), "--out-dir", folder])
            self.assertEqual(result, 0)
            self.assertTrue((Path(folder) / "monthly_summary.csv").exists())
            self.assertTrue((Path(folder) / "category_ranking.csv").exists())

    def test_json_to_csv_adapter(self):
        records = [
            {"id": "T001", "date": "2026-11-21", "kind": "income", "category": "salary",
             "amount": 1500.0, "currency": "EUR"},
            {"id": "T002", "date": "2026-11-21", "kind": "expense", "category": "food",
             "amount": 20.0, "currency": "EUR"},
        ]
        with tempfile.TemporaryDirectory() as folder:
            json_file = Path(folder) / "transactions.json"
            csv_file = Path(folder) / "transactions.csv"
            json_file.write_text(json.dumps(records), encoding="utf-8")
            self.assertEqual(main(["--file", str(json_file), "to-csv", str(csv_file)]), 0)
            valid, invalid = load_transactions_csv(csv_file)
        self.assertEqual(valid["id"].tolist(), ["T001", "T002"])
        self.assertTrue(invalid.empty)
        self.assertAlmostEqual(overview(valid).loc[0, "balance"], 1480.00)

    def test_release1_report_keeps_currencies_separate(self):
        records = [
            {"id": "T001", "date": "2026-11-01", "kind": "income", "category": "salary",
             "amount": 100.0, "currency": "EUR"},
            {"id": "T002", "date": "2026-11-01", "kind": "income", "category": "salary",
             "amount": 50.0, "currency": "USD"},
        ]
        with tempfile.TemporaryDirectory() as folder:
            json_file = Path(folder) / "transactions.json"
            json_file.write_text(json.dumps(records), encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["--file", str(json_file), "report"]), 0)
        text = output.getvalue()
        self.assertIn("Total income:   100.00 EUR", text)
        self.assertIn("Total income:   50.00 USD", text)
        self.assertNotIn("150.00", text)

    def test_json_to_csv_refuses_empty_json(self):
        with tempfile.TemporaryDirectory() as folder:
            csv_file = Path(folder) / "out.csv"
            result = main(["--file", str(Path(folder) / "none.json"), "to-csv", str(csv_file)])
            self.assertEqual(result, 1)
            self.assertFalse(csv_file.exists())


if __name__ == "__main__":
    unittest.main()
