"""Importer for Elba CSV files - Machine Learning version.

This importer creates incomplete transactions (single posting)
for smart_importer to complete using machine learning.
"""

import csv
import re
from datetime import datetime
from decimal import Decimal
from beangulp import Importer
from beancount.core import data, amount, flags


class ElbaImporterML(Importer):
    """Importer for Elba CSV export files (ML-enabled version)."""

    def __init__(self, account_name):
        self.account_name = account_name

    def identify(self, filepath):
        """Check if this file is an Elba CSV."""
        filename = filepath.name if hasattr(filepath, 'name') else str(filepath)

        if not filename.endswith('.csv'):
            return False

        # Check if filename contains 'elba'
        if 'elba' in filename.lower():
            return True

        return False

    def account(self, filepath):
        """Return the account associated with this file."""
        return self.account_name

    def extract(self, filepath, existing):
        """Extract transactions from the CSV file.

        Creates incomplete transactions with only the bank account posting.
        smart_importer will add the second posting using ML.
        """
        entries = []
        filename = filepath.name if hasattr(filepath, 'name') else str(filepath)

        with open(filepath, 'r', encoding='utf-8-sig') as f:
            # Elba CSV has no header, semicolon separator
            reader = csv.reader(f, delimiter=';')

            for index, row in enumerate(reader):
                if len(row) < 5:
                    continue

                # Parse the row
                # Format: booking_date;description;value_date;amount;currency;timestamp
                booking_date_str = row[0]
                description = row[1]
                value_date_str = row[2]
                amount_str = row[3]
                currency = row[4]

                # Parse dates (format: DD.MM.YYYY)
                try:
                    date = datetime.strptime(booking_date_str, '%d.%m.%Y').date()
                except ValueError:
                    continue

                # Parse amount (format: -16,20 or 50,00)
                try:
                    amount_value = Decimal(amount_str.replace(',', '.'))
                except:
                    continue

                # Extract payee and narration from description
                payee = self._extract_payee(description)
                narration = self._clean_narration(description)

                # Create metadata
                meta = data.new_metadata(filename, index)

                # Create INCOMPLETE transaction with only ONE posting
                # smart_importer will add the second posting
                txn = data.Transaction(
                    meta=meta,
                    date=date,
                    flag=flags.FLAG_OKAY,
                    payee=payee,
                    narration=narration,
                    tags=set(),
                    links=set(),
                    postings=[
                        # Only one posting - the bank account
                        data.Posting(
                            account=self.account_name,
                            units=amount.Amount(amount_value, currency),
                            cost=None,
                            price=None,
                            flag=None,
                            meta={}
                        ),
                        # No second posting! smart_importer will add it
                    ]
                )

                entries.append(txn)

        return entries

    def _extract_payee(self, description):
        """Extract payee name from description."""
        # Try to extract payee from common patterns

        # Pattern 1: "Zahlungsempfänger: NAME Verwendungszweck:"
        match = re.search(r'Zahlungsempfänger:\s*(.+?)\s+Verwendungszweck:', description)
        if match:
            return match.group(1).strip()

        # Pattern 2: "Auftraggeber: NAME Zahlungsreferenz:"
        match = re.search(r'Auftraggeber:\s*(.+?)\s+Zahlungsreferenz:', description)
        if match:
            return match.group(1).strip()

        # Pattern 3: "Verwendungszweck: MERCHANT NAME" (for card payments)
        match = re.search(r'Verwendungszweck:\s*([A-Z][A-Z\s&\*]+?)(?:\s+[A-Z]{2,}\s+\d|Zahlungsreferenz:|$)', description)
        if match:
            payee = match.group(1).strip()
            # Clean up trailing location info
            payee = re.sub(r'\s+[A-Z]{2,}\s+\d+$', '', payee)
            return payee

        # Pattern 4: "Zahlungsreferenz: NAME" (for simple references)
        match = re.search(r'Zahlungsreferenz:\s*([A-Z][A-Z\s]+?)(?:\s+\d{4}\s+[A-Z]\d)', description)
        if match:
            return match.group(1).strip()

        # Pattern 5: "Dauerauftrag vom" (standing order)
        if 'Dauerauftrag' in description:
            match = re.search(r'Empfänger:\s*([^Z]+?)(?:\s+Zahlungsreferenz:|$)', description)
            if match:
                return match.group(1).strip()

        return ""

    def _clean_narration(self, description):
        """Extract a clean narration from description."""
        # Start with the full description
        narration = description

        # Try to extract Verwendungszweck (purpose) if available
        match = re.search(r'Verwendungszweck:\s*(.+?)(?:\s+IBAN\s|$)', description)
        if match:
            purpose = match.group(1).strip()
            # Limit length
            if len(purpose) > 100:
                purpose = purpose[:97] + "..."
            return purpose

        # For standing orders (Dauerauftrag)
        if 'Dauerauftrag' in description:
            match = re.search(r'Zahlungsreferenz:\s*(.+?)(?:\s+IBAN\s|$)', description)
            if match:
                return "Dauerauftrag: " + match.group(1).strip()

        # For card payments, extract the key info
        if 'Kartenzahlung' in description:
            # Extract merchant and amount
            match = re.search(r'Verwendungszweck:\s*(.+?)\s+Zahlungsreferenz:', description)
            if match:
                return match.group(1).strip()

        # Fallback: truncate the description
        if len(narration) > 100:
            narration = narration[:97] + "..."

        return narration
