# Design

## 1. Cleaning decision: report invalid rows, never fix them

A row that breaks any rule (id, date, kind, category, amount, currency) is **left out of the
analysis and listed with its line number and every reason**. Nothing is corrected
automatically and the original file is only read, never changed.

- **Ambiguous values are rejected, not guessed.** `12,50` could mean 12.50 or 1,250, and
  `Expense` breaks the lowercase rule. A guess could make the totals look right when they are not.
- **Duplicate IDs: all copies are rejected.** T103 appears twice in `sample_invalid.csv` with
  different data, and the program cannot know which one is real, so both are listed for the
  user to fix (`duplicated(keep=False)`).

```mermaid
flowchart LR
    csv[("CSV file<br/>only read")] --> check["check every row<br/>against the rules"]
    check -- "no problems" --> valid["valid rows<br/>→ analysis"]
    check -- "1 or more problems" --> invalid["invalid rows<br/>line + reason"]
    invalid --> report["shown to the user<br/>and exported to invalid_rows.csv"]
```

**Trade-off:** until the file is fixed, a few real transactions are missing from the reports,
but they are visible in the invalid list, while a wrong correction would be invisible.

## 2. Architectural choice: one job per module

Release 2 adds three modules next to the Release 1 code. Only `cli.py` talks to the terminal.

```mermaid
flowchart TD
    cli["cli.py<br/>commands and printing"] --> loader["loader.py<br/>read CSV, split valid / invalid"]
    cli --> analysis["analysis.py<br/>overview, monthly, ranking, filter"]
    cli --> export["export.py<br/>write CSV reports"]
    export --> analysis
    loader --> rules["validation.py<br/>allowed kinds, categories, currencies"]
    analysis --> rules
```

- **Easy to test:** the analysis functions take a DataFrame and return a DataFrame, so the tests
  check exact numbers (for example EUR balance 1381.85) without running the terminal.
- **Screen and files always agree:** `analyze`, `filter` and `export` call the same functions.
- **One set of rules:** allowed values live only in `validation.py`, shared with the Release 1
  `add` command. Adding USD was a one-line change.
- **Currencies never mix:** every calculation groups by `currency` first.

## Release 1

I separated the command-line interface from the calculation and storage code so each part has a clear responsibility. `cli.py` reads commands and prints results; `services.py` adds transactions and calculates balances; `validation.py` rejects bad inputs; and `storage.py` handles JSON persistence. This structure makes the program easier to test without repeatedly typing commands, and it helps prevent invalid records from being saved. I chose JSON for the working file because it preserves structured records and can be read again after the program exits.
