"""Extract transactions from CSV to a review file using beangulp with smart_importer."""

import sys
from pathlib import Path
from import_config import CONFIG, HOOKS
from beancount import parser, loader
from datetime import datetime


if len(sys.argv) < 2:
    print("Usage: python extract.py <csv_file>")
    print("\nThis will create a review file in the 'review/' folder.")
    print("After reviewing and adjusting categories, copy the transactions to main.bean")
    sys.exit(1)

csv_file = Path(sys.argv[1])

if not csv_file.exists():
    print(f"Error: File not found: {csv_file}")
    sys.exit(1)

# Create review directory if it doesn't exist
review_dir = Path('review')
review_dir.mkdir(exist_ok=True)

# Generate review filename with timestamp
timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
review_file = review_dir / f"review_{csv_file.stem}_{timestamp}.bean"

# Load existing entries from main.bean for ML training
existing_entries = []
main_bean_path = Path('main.bean')
if main_bean_path.exists():
    try:
        existing_entries, _, _ = loader.load_file(str(main_bean_path))
        if HOOKS:
            print(f"[ML] Loaded {len(existing_entries)} existing transactions for training")
    except Exception as e:
        print(f"[Warning] Could not load main.bean for ML training: {e}")

# Find the right importer
for importer in CONFIG:
    if importer.identify(csv_file):
        # Extract transactions
        entries = importer.extract(csv_file, existing=existing_entries)

        # Apply hooks (smart_importer predictions)
        if HOOKS:
            for hook in HOOKS:
                # Hook expects: list of (filename, entries, account, importer) tuples
                imported_entries = [(csv_file, entries, importer.account(csv_file), importer)]
                result = hook(imported_entries, existing_entries)
                # Extract entries from result
                entries = result[0][1] if result else entries
            print(f"[ML] Applied {len(HOOKS)} smart_importer hook(s)")

        # Write to review file
        with open(review_file, 'w', encoding='utf-8') as f:
            f.write(f"; Review file generated from: {csv_file.name}\n")
            f.write(f"; Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"; Total transactions: {len(entries)}\n")

            f.write(f"; ML Training: {len(existing_entries)} existing transactions\n")
            f.write(";\n")
            f.write("; Categories predicted using MACHINE LEARNING\n")
            f.write("; The more transactions you have in main.bean, the better predictions get!\n")
            f.write(";\n")
            f.write("; INSTRUCTIONS:\n")
            f.write("; 1. Review each transaction below\n")
            f.write("; 2. Adjust expense categories as needed\n")
            f.write("; 3. When satisfied, copy transactions to main.bean\n")
            f.write("; 4. Run: bean-check main.bean\n")
            f.write(";\n\n")

            # Print each transaction
            printer = parser.printer

            for entry in entries:
                printer.print_entry(entry, file=f)
                f.write('\n')

        print(f"[OK] Extracted {len(entries)} transactions")
        print(f"[OK] Review file created: {review_file}")
        print()
        print("Next steps:")
        print(f"  1. Open and review: {review_file}")
        print("  2. Adjust categories as needed")
        print("  3. Copy reviewed transactions to main.bean")
        print("  4. Validate: bean-check main.bean")
        break
else:
    print(f"Error: No importer found for {csv_file}", file=sys.stderr)
    sys.exit(1)
