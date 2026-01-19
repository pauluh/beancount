# Machine Learning Import Setup

## What Was Implemented

Your Beancount import system uses **smart_importer** with machine learning to automatically categorize transactions based on your historical data.

## How It Works

### The Process:

1. **Importer creates incomplete transactions**
   - Only the bank account posting is created (e.g., `Assets:RaiBa:IP:Giro`)
   - The expense/income account is left blank

2. **Machine learning predicts the missing account**
   - Trains on your existing transactions in `main.bean`
   - Uses scikit-learn classifier to predict accounts
   - Learns patterns from payee names, narrations, and amounts

3. **Predictions improve over time**
   - More transactions = better predictions
   - Currently trained on 75 transactions
   - Accuracy improves as you add more data

### Architecture:

```
CSV File → ElbaImporterML (creates single-posting transactions)
         → PredictPostings Hook (adds ML-predicted second posting)
         → Review File (for manual verification)
         → main.bean (after review)
```

## Usage

### Extract with ML predictions:

```bash
python extract.py downloads/your_file.csv
```

Output:
```
[ML] Loaded 75 existing transactions for training
[ML] Applied 1 smart_importer hook(s)
[OK] Extracted 40 transactions
[OK] Review file created: review\review_..._.bean
```

### Review the predictions:

Open the review file and check if categories are correct. Examples of what ML predicted:

- VAV Versicherung → `Expenses:HK30T6:Versicherungen`
- Allianz (Satori) → `Expenses:Satori:Versicherungen`
- Plasser Fitness → `Expenses:Fitness`
- Hofer/Spar → `Expenses:Lebensmittel`

### Copy to main.bean:

After reviewing, copy the transactions to your main ledger and validate:

```bash
bean-check main.bean
```

## How ML Learns

### Training Data:
- Uses all transactions in `main.bean` as training data
- Currently: **75 transactions**
- Extracts features from:
  - Payee names
  - Transaction narrations
  - Transaction amounts
  - Date patterns

### Prediction Model:
- Uses scikit-learn's Support Vector Machine (SVM) classifier
- Tokenizes text into features
- Predicts the most likely expense/income account

### Improving Accuracy:

1. **Add more transactions** - More data = better predictions
2. **Be consistent** - Use the same account names for similar transactions
3. **Review corrections** - Fix wrong predictions and copy to main.bean
4. **The ML retrains** on every import, learning from your corrections

## Warning Note

You may see this warning:
```
UserWarning: The number of unique classes is greater than 50% of the number of samples.
```

This is normal when starting out - you have many different expense categories (30+) but only 75 training samples. The predictions will improve as you add more transactions.

## Technical Details

### Files:

- `importers/elba_csv_ml.py` - ML-enabled importer (creates single-posting transactions)
- `import_config.py` - Configuration with smart_importer hooks
- `extract.py` - Extraction script that applies ML predictions

### Dependencies:

- `smart_importer` - ML framework for Beancount
- `scikit-learn` - Machine learning library
- `beangulp` - Import framework

### Hook System:

```python
HOOKS = [
    PredictPostings().hook,  # Predicts expense/income accounts
    # PredictPayees().hook,  # Optional: Also predict payee names
]
```

## Resources

- [smart_importer GitHub](https://github.com/beancount/smart_importer)
- [smart_importer PyPI](https://pypi.org/project/smart-importer/)
- [Beancount Documentation](https://beancount.github.io/docs/importing_external_data.html)

## Next Steps

1. Continue importing your bank statements
2. Review and correct any mispredictions
3. Watch the accuracy improve over time
4. Consider enabling `PredictPayees()` for payee name predictions too

The more you use it, the smarter it gets!
