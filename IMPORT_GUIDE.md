# CSV Import Guide for Beancount

## Overview

This setup uses **machine learning** to automatically categorize your bank transactions. The more you use it, the smarter it gets!

## Workflow

```
Download CSV → Extract to review/ → ML predicts categories → Review → Copy to main.bean → Validate
```

## Step-by-Step Instructions

### 1. Download CSV from your bank
Place the CSV file in the `downloads/` folder.

### 2. Extract transactions with ML predictions

```bash
python extract.py downloads/your_file.csv
```

This creates a timestamped review file in `review/` folder with:
- All extracted transactions
- ML-predicted categories (trained on your existing transactions)
- Instructions for review

### 3. Review and adjust categories

Open the generated review file (e.g., `review/review_meinElba_umsaetze_20260111_132158.bean`)

**What to check:**
- Are expense categories correct?
  - The ML learns from your existing transactions in `main.bean`
  - Accuracy improves as you add more data
- Are payee names reasonable?
- Are amounts correct?

**Example transaction:**
```beancount
2026-01-02 * "VAV Versicherung-Aktiengesellschaft" "HH6/932231002 01.2026..."
  Assets:RaiBa:IP:Giro  -7.22 EUR
  Expenses:HK30T6:Versicherungen    # ← ML predicted this!
```

**If ML prediction is wrong:**
Simply change the account to the correct one:
```beancount
2026-01-02 * "Some Merchant" "Purchase description"
  Assets:RaiBa:IP:Giro  -50.00 EUR
  Expenses:Shopping:Groceries    # ← Changed from ML's prediction
```

### 4. Copy reviewed transactions to main.bean

Once you're satisfied with the categorization, copy the transactions (not the comment headers) from the review file and paste them at the end of `main.bean`.

### 5. Validate your ledger

```bash
bean-check main.bean
```

If there are errors, fix them before proceeding.

### 6. View your finances (optional)

Use Fava for a visual interface:

```bash
pip install fava
fava main.bean
```

Then open http://localhost:5000 in your browser.

## Directory Structure

```
beancount/
├── main.bean              # Your main Beancount file
├── import_config.py       # Import configuration with ML
├── extract.py             # Extraction script
├── importers/             # Importer scripts
│   └── elba_csv_ml.py    # RaiBa Elba ML importer
├── downloads/             # Place CSV files here (not in git)
├── review/                # Review files (not in git)
└── documents/             # Store receipts/statements
```

## How Machine Learning Works

### Training:
- The ML model trains on ALL transactions in your `main.bean` file
- Currently trained on: **75 transactions**
- Extracts features from payee names, descriptions, and amounts

### Prediction:
- When you import new transactions, ML predicts the expense/income account
- Uses scikit-learn's classification model
- Predictions are based on similar transactions you've categorized before

### Improving Accuracy:
1. **Import more transactions** - More training data = better predictions
2. **Be consistent** - Always use the same account names for similar merchants
3. **Correct mistakes** - When ML is wrong, fix it and copy to main.bean
4. **The ML retrains** on every import with your latest data

### Example Predictions:

The ML learned these patterns from your existing data:
- **VAV Versicherung** → `Expenses:HK30T6:Versicherungen`
- **Allianz** (different addresses) → Correct apartment-specific insurance accounts
- **Plasser Fitness** → `Expenses:Fitness`
- **Hofer/Spar/Unimarkt** → `Expenses:Lebensmittel`
- **Google Store/PayPal** → `Expenses:Shopping:Online`

## Account Categories

Your current expense categories:
- `Expenses:Lebensmittel` - Groceries
- `Expenses:HK30T6:Strom` - Electricity (apartment 37/6)
- `Expenses:HK30T6:Betriebskosten` - Operating costs
- `Expenses:HK30T1:*` - Apartment 37/1 expenses
- `Expenses:Satori:*` - Satori apartment expenses
- `Expenses:Wohnung:Miete` - Rent
- `Expenses:Versicherungen` - Insurance
- `Expenses:Fitness` - Gym memberships
- `Expenses:Transport` - Transportation
- `Expenses:Shopping:Online` - Online shopping
- `Expenses:Shopping:Kleidung` - Clothing
- `Expenses:Abonnements:Cloud` - Subscriptions
- `Expenses:Restaurant` - Dining out
- `Expenses:BankGebuehren` - Bank fees
- `Expenses:Telekom` - Phone/Internet
- `Expenses:Sonstige` - Miscellaneous

Income categories:
- `Income:Familienbeihilfe` - Child benefits
- `Income:Sonstige` - Other income

## Tips

- **Review files are timestamped** - You can keep them for reference or delete after importing
- **The ML learns from your choices** - Every correction you make improves future predictions
- **Use balance assertions** - After importing, add a balance assertion to catch any missing transactions:
  ```beancount
  2026-01-31 balance Assets:RaiBa:IP:Giro   1234.56 EUR
  ```
- **Git commits** - After successfully importing and validating, commit your changes:
  ```bash
  git add main.bean
  git commit -m "Import January 2026 transactions"
  ```

## Troubleshooting

### ML predictions seem inaccurate
- Check if you have enough training data (need at least 2 examples per category)
- Ensure consistency in account names
- Add more transactions to improve the model

### Warning about "unique classes > 50% of samples"
- This is normal when starting out
- You have many expense categories but few training samples
- Predictions will improve as you add more data

## Installing Dependencies

If you haven't installed the required packages yet:

```bash
pip install beancount beangulp smart_importer
```

## Need More Help?

- Check `ML_SETUP.md` for technical details
- Visit [smart_importer GitHub](https://github.com/beancount/smart_importer)
- See [Beancount Documentation](https://beancount.github.io/docs/)
