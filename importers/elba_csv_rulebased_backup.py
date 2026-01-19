"""Importer for Elba CSV files (Austrian banking system)."""

import csv
import re
from datetime import datetime
from decimal import Decimal
from beangulp import Importer
from beancount.core import data, amount, flags


class ElbaImporter(Importer):
    """Importer for Elba CSV export files."""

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
        """Extract transactions from the CSV file."""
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

                # Extract payee from description
                payee = self._extract_payee(description)
                narration = self._clean_narration(description)

                # Create metadata
                meta = data.new_metadata(filename, index)

                # Determine the category account based on payee/narration
                category = self._categorize_transaction(payee, narration, amount_value)

                # Create transaction with two postings (double-entry)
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
                        data.Posting(
                            account=category,
                            units=None,  # Let Beancount infer the amount (negative of first posting)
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

    def _categorize_transaction(self, payee, narration, amount_value):
        """Categorize transaction based on payee and narration."""
        from decimal import Decimal

        # Convert to lowercase for matching
        payee_lower = payee.lower()
        narration_lower = narration.lower()
        combined = (payee_lower + " " + narration_lower).lower()

        # Income (positive amounts)
        if amount_value > Decimal('0'):
            if 'familienbeihilfe' in combined or 'kinderabsetzbetrag' in combined:
                return 'Income:Familienbeihilfe'
            if 'auftraggeber' in combined:
                return 'Income:Sonstige'
            return 'Income:Sonstige'

        # Expenses (negative amounts) - categorize by type

        # Utilities
        if any(word in combined for word in ['strom', 'oekostrom', 'netz oberoesterreich', 'wasserkraft']):
            return 'Expenses:HK30T6:Strom'
        if 'gas' in combined:
            return 'Expenses:HK30T6:Gas'

        # Rent and housing costs
        if 'betriebskosten' in combined or 'weg am hochkogl' in combined:
            return 'Expenses:HK30T6:Betriebskosten'
        if 'miete' in combined or 'steller immobilien' in combined:
            return 'Expenses:Wohnung:Miete'

        # Insurance - check both payee and narration for insurance companies
        if 'allianz' in combined:
            # Allianz insurance - check address to determine apartment
            if 'satori' in combined or 'anton-von-satori' in combined:
                return 'Expenses:Satori:Versicherungen'
            elif 'hochkogl 37/1' in combined or 'hochkogl 37 1' in combined:
                return 'Expenses:HK30T1:Versicherungen'
            elif 'hochkogl 37/6' in combined or 'hochkogl 37 6' in combined:
                return 'Expenses:HK30T6:Versicherungen'
            return 'Expenses:Versicherungen'
        if 'vav versicherung' in combined:
            return 'Expenses:HK30T6:Versicherungen'
        if 'ooe versicherung' in combined or 'familienunfallversicherung' in combined:
            return 'Expenses:Versicherungen'
        if 'versicherung' in combined:
            return 'Expenses:Versicherungen'

        # Groceries and food
        if any(word in combined for word in ['hofer', 'spar', 'unimarkt', 'bio']):
            return 'Expenses:Lebensmittel'

        # Fitness and health
        if 'fitness' in combined or 'plasser' in combined:
            return 'Expenses:Fitness'
        if 'reformhaus' in combined:
            return 'Expenses:Gesundheit'

        # Transportation
        if 'stern&hafferl' in combined or 'parkplatz' in combined:
            return 'Expenses:Transport'

        # Shopping
        if any(word in combined for word in ['google store', 'paypal']):
            return 'Expenses:Shopping:Online'
        if any(word in combined for word in ['stoegmueller', 'schuhschuh']):
            return 'Expenses:Shopping:Kleidung'

        # Subscriptions
        if 'google one' in combined or 'google*google' in combined:
            return 'Expenses:Abonnements:Cloud'
        if 'a1 telekom' in combined or 'yesss' in combined:
            return 'Expenses:Telekom'

        # Restaurants and cafes
        if any(word in combined for word in ['restaurant', 'cafe', 'la sonett']):
            return 'Expenses:Restaurant'

        # Bank fees
        if 'depot' in combined or 'gebühr' in combined or 'gebühr' in combined:
            return 'Expenses:BankGebuehren'

        # Default category for unmatched expenses
        return 'Expenses:Sonstige'
