"""Importer for RaiBa Giro CSV files."""

from beancount.ingest import importer
from beancount.ingest.importers import csv
from beancount.core import amount
from beancount.core.number import D


class RaibaGiroImporter(csv.Importer):
    """Importer for RaiBa checking account CSV files."""

    def __init__(self, account):
        super().__init__(
            {
                # Adjust these column names to match your bank's CSV headers
                csv.Col.DATE: 'Buchungstag',           # Booking date
                csv.Col.NARRATION: 'Verwendungszweck',  # Description
                csv.Col.AMOUNT: 'Betrag',              # Amount
                csv.Col.PAYEE: 'Auftraggeber/Empfänger', # Payee
            },
            account,
            'EUR',
            [
                'Buchungstag',  # Used to identify the file
            ],
            # Adjust date format to match your CSV (e.g., '%d.%m.%Y' for German format)
            dateutil=None,
        )

    def file_account(self, file):
        return 'Assets:RaiBa:IP:Giro'
