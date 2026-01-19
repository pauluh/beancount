"""Importer for Raiffeisen Credit Card Excel files - Machine Learning version.

This importer creates incomplete transactions (single posting)
for smart_importer to complete using machine learning.
"""

import re
from datetime import datetime
from decimal import Decimal
from beangulp import Importer
from beancount.core import data, amount, flags

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False


class RaibaCreditCardML(Importer):
    """Importer for Raiffeisen Credit Card Excel export files (ML-enabled version)."""

    def __init__(self, account_name):
        self.account_name = account_name

    def identify(self, filepath):
        """Check if this file is a Raiffeisen credit card export."""
        filename = filepath.name if hasattr(filepath, 'name') else str(filepath)

        if not filename.endswith('.xlsx'):
            return False

        # Check if filename contains 'kreditkarten'
        if 'kreditkarten' in filename.lower():
            return True

        return False

    def account(self, filepath):
        """Return the account associated with this file."""
        return self.account_name

    def extract(self, filepath, existing):
        """Extract transactions from the Excel file.

        Creates incomplete transactions with only the credit card posting.
        smart_importer will add the second posting using ML.
        """
        if not PANDAS_AVAILABLE:
            raise ImportError("pandas and openpyxl are required for Excel import")

        entries = []
        filename = filepath.name if hasattr(filepath, 'name') else str(filepath)

        # Read Excel, skipping header rows (actual headers at row 5, index 4)
        df = pd.read_excel(filepath, header=None, skiprows=5)

        # Column mapping based on the file structure:
        # 0: Status, 1: Eingangsdatum, 2: Belegdatum, 3: Verwendungszweck
        # 4: Währung, 5: Originalbetrag, 6: Währung, 7: Abrechnungsbetrag
        COL_STATUS = 0
        COL_ENTRY_DATE = 1
        COL_RECEIPT_DATE = 2
        COL_DESCRIPTION = 3
        COL_CURRENCY = 6
        COL_AMOUNT = 7

        for index, row in df.iterrows():
            status = str(row[COL_STATUS]) if pd.notna(row[COL_STATUS]) else ""

            # Skip cancelled transactions
            if status == 'Storniert':
                continue

            # Skip non-transaction rows
            if status != 'Erfolgreich':
                continue

            # Parse date (use Belegdatum - receipt date)
            try:
                if pd.isna(row[COL_RECEIPT_DATE]):
                    continue
                date = pd.to_datetime(row[COL_RECEIPT_DATE]).date()
            except (ValueError, TypeError):
                continue

            # Parse amount
            try:
                if pd.isna(row[COL_AMOUNT]):
                    continue
                amount_value = Decimal(str(row[COL_AMOUNT]))
            except:
                continue

            # Get currency
            currency = str(row[COL_CURRENCY]) if pd.notna(row[COL_CURRENCY]) else 'EUR'

            # Get description
            description = str(row[COL_DESCRIPTION]) if pd.notna(row[COL_DESCRIPTION]) else ""

            # Skip card payment settlements (these need special handling)
            if 'Abbuchung Kartenabrechnung' in description:
                continue

            # Extract payee and narration
            payee = self._extract_payee(description)
            narration = description

            # Create metadata
            meta = data.new_metadata(filename, index)

            # For credit card: amounts in Excel are from card perspective
            # Negative = charge (liability increases)
            # We use the amount as-is for the liability posting
            txn = data.Transaction(
                meta=meta,
                date=date,
                flag=flags.FLAG_OKAY,
                payee=payee,
                narration=narration,
                tags=set(),
                links=set(),
                postings=[
                    data.Posting(
                        account=self.account_name,
                        units=amount.Amount(amount_value, currency),
                        cost=None,
                        price=None,
                        flag=None,
                        meta={}
                    ),
                ]
            )

            entries.append(txn)

        return entries

    def _extract_payee(self, description):
        """Extract payee name from description."""
        if not description:
            return ""

        # Common patterns in credit card descriptions:
        # "EasyPark Austria GmbH, easypark.at"
        # "AMAZON PRIM* Z70BV2US4, LUXEMBOURG"
        # "Amazon.de*Z70T66K14, LUXEMBOURG"
        # "OEBB 53600000024442110, Wien"

        # Remove transaction IDs and location suffixes
        payee = description

        # Remove trailing location after comma
        if ',' in payee:
            payee = payee.split(',')[0].strip()

        # Remove Amazon order IDs (e.g., *Z70BV2US4)
        payee = re.sub(r'\*\s*[A-Z0-9]+$', '', payee).strip()

        # Remove OEBB ticket numbers
        payee = re.sub(r'\s+\d{10,}$', '', payee).strip()

        # Clean up common prefixes
        payee = re.sub(r'^AMZN Mktp DE', 'Amazon Marketplace', payee)
        payee = re.sub(r'^AMAZON\.DE', 'Amazon.de', payee)
        payee = re.sub(r'^AMAZON PRIM', 'Amazon Prime', payee)
        payee = re.sub(r'^Prime Video Shop', 'Prime Video', payee)

        return payee
