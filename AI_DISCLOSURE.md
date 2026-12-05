# AI Disclosure

## Release 1 (Practice 1)

ChatGPT was used to check and validated an initial implementation of the five Python modules, package entry point, sample CSV, unit tests, and draft documentation, based on the Practice 1 assignment and an example argparse CLI script.

The design separates validation, transaction logic, file persistence, and terminal interaction was created and ideated by me. After this I conducted review, run, and understood the code, note any changes that were needed to be made, and verified the claims about tests before submitting.

## Release 2 (Practice 2)

### Tool used and what it generated or modified and why 

I uesed Claude (Anthropic), after having ideated the design and the code I used the in chat cabaility to go through the code that i did, step by step, to understand if there was anyhthin i need to change or was inccorect. After each step I then re-read the files, ran the commands and tests myself, and made the git commit and push myself. I used it mostly for a congitve partner to talk to and understnad the problem well and also to better understand the code and mistakes as a code reviewer.  

As in release 1: The design separates validation, transaction logic, file persistence, and terminal interaction was created and ideated by me. After this I conducted review, run, and understood the code, note any changes that were needed to be made, and verified the tests before submitting.

| File | Generated or modified by Claude |
|---|---|
| `data/sample_valid.csv`, `data/sample_invalid.csv`, `data/sample_missing_column.csv`, `data/sample_empty.csv` | modified |
| `src/budget_manager/loader.py` (`read_transactions_csv`, `file_line_numbers`, `find_problems`, `validate_transactions`, `load_transactions_csv`) | modified |
| `src/budget_manager/analysis.py` (`add_derived_columns`, `overview`, `monthly_summary`, `category_ranking`, `filter_transactions`) | modified |
| `src/budget_manager/export.py` (`export_reports`, `transactions_to_csv`, `check_not_original`) | modified |
| `src/budget_manager/cli.py` | modified: `analyze`, `filter`, `export`, `to-csv` commands |
| `src/budget_manager/validation.py` | modified: `CURRENCIES = {"EUR", "USD"}` |
| `tests/test_analysis.py` (25 tests) | modified |
| `README.md`, `DESIGN.md` | drafted |

### Two AI outputs I checked

**Example 1 — monthly summary**
- Input: `data/sample_valid.csv` with `uv run python -m budget_manager analyze data/sample_valid.csv`, row `EUR 2026-10` of the monthly summary.
- Expected result: I added the October EUR expenses by hand (T002, T003, T004, T005, T006, T008, T009, T010, T011): 600 + 45.30 + 20 + 32.50 + 58.75 + 15.40 + 38.20 + 18 + 25 = 853.15. Income was 1500 + 120 = 1620, so the balance should be 1620 − 853.15 = 766.85.
- Actual result: the program printed `EUR 2026-10 1620.00 853.15 766.85`.
- Correction: no correction needed as the values match.

**Example 2 — duplicate IDs and invalid rows**
- Input: `data/sample_invalid.csv` with `uv run python -m budget_manager analyze data/sample_invalid.csv`. T103 appears twice (lines 4 and 5) with different data.
- Expected result: both T103 rows should be rejected, because the program cannot know which one is correct, and only T101, T102 and T119 should be used: income 1500.00, expenses 25.50 + 30.00 = 55.50, balance 1444.50.
- Actual result: lines 4 and 5 were both listed as `duplicate id T103 (appears 2 times; all copies rejected)`, 3 rows were valid and 18 invalid, and the overview showed `EUR 3 1500.00 55.50 1444.50`.
- Correction: in an earlier version the reported line numbers were wrong when a CSV contains blank lines (for example `data/sample_transactions.csv`, which starts with an empty line). This was fixed by counting the real lines of the file, and a test was added (`test_line_numbers_are_correct_with_blank_lines`).

### How it works, in my own words

**Monthly grouping:**
Each date is turned into its year and month with `to_period("M")`, so 2026-11-05 becomes 2026-11. Two extra columns are added: `income` keeps the amount only for income rows and `expenses` only for expense rows, with 0 otherwise. Then the rows are grouped by currency and month and these columns are summed, and the balance is income minus expenses. Because currency is part of the group, EUR and USD are never added together.

**Category percentage:**
Only expenses are used. For each currency, the program adds up the expenses of each category and also the total expenses of that currency, which is the denominator (column `currency_total_expenses`). The share is the category total divided by that denominator, times 100. If a currency has no expenses, the denominator is 0, so the share is left empty and shown as N/A instead of dividing by zero.

**Invalid-row handling:**
The CSV is read as text so that wrong values like `abc` or an empty amount stay visible and can be reported. Every rule is a True/False check on each row, and every broken rule adds a message, so a row can have several reasons. Rows with at least one message are left out of the analysis and shown with their line number and reason. If an ID appears more than once, all copies are rejected, nothing is corrected automatically, and the original file is never changed.
