
import unittest
import tempfile
from pathlib import Path


from budget_manager.models import Transaction
from budget_manager.validation import validate_transaction
from budget_manager.services import report, undo_transaction
from budget_manager.storage import save_transactions, load_transactions
from budget_manager.cli import main

class TestBudgetManager(unittest.TestCase):

    # Test 1: Normal balance calculation
    def test_balance(self):
        transactions = [
            Transaction("T001", "2026-11-21", "income", "salary", 1500),
            Transaction("T002", "2026-11-21", "expense", "food", 20)
        ]

        income, expenses, balance = report(transactions)

        self.assertEqual(income, 1500)
        self.assertEqual(expenses, 20)
        self.assertEqual(balance, 1480)

    # Test 2: Reject negative amounts
    def test_negative_amount(self):
        with self.assertRaises(ValueError):
            validate_transaction("expense", "food", -20, "2026-11-21")

    # Test 3: Reject invalid categories
    def test_invalid_category(self):
        with self.assertRaises(ValueError):
            validate_transaction("expense", "shopping", 20, "2026-11-21")

    # Test 4: Reject invalid dates
    def test_invalid_date(self):
        with self.assertRaises(ValueError):
            validate_transaction("expense", "food", 20, "2026-02-30")

    # Test 5: Save and load transactions
    def test_save_and_load(self):
        transactions = [
            Transaction("T001", "2026-11-21", "expense", "food", 20)
        ]

        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "transactions.json"

            save_transactions(file, transactions)
            loaded = load_transactions(file)

            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].amount, 20)
            self.assertEqual(loaded[0].category, "food")

    
    # Test 6: Undo removes the last transaction
    def test_undo(self):
        transactions = [
            Transaction("T001", "2026-11-21", "income", "salary", 1500),
            Transaction("T002", "2026-11-21", "expense", "food", 20)
        ]

        updated, removed = undo_transaction(transactions)

        self.assertEqual(len(updated), 1)
        self.assertEqual(removed.id, "T002")
        self.assertEqual(updated[0].id, "T001")

    # Test 7: Undo with an empty list
    def test_undo_empty(self):
        with self.assertRaises(ValueError):
            undo_transaction([])

    # Test 8: Undo is saved to JSON
    def test_undo_persistence(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "transactions.json"

            transactions = [
                Transaction("T001", "2026-11-21", "income", "salary", 1500),
                Transaction("T002", "2026-11-21", "expense", "food", 20)
            ]

            save_transactions(file, transactions)

            # Run the undo command
            result = main(["--file", str(file), "undo"])

            self.assertEqual(result, 0)

            # Reload the JSON file
            loaded = load_transactions(file)

            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].id, "T001")


if __name__ == "__main__":
    unittest.main()
