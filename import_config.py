"""Import configuration for Beangulp with smart_importer ML predictions."""

import sys
from os import path

# Add the importers directory to the path
sys.path.insert(0, path.join(path.dirname(__file__)))

from importers.elba_csv_ml import ElbaImporterML
from importers.raiba_creditcard import RaibaCreditCardML
from smart_importer import PredictPostings, PredictPayees

# ML-based importer: Creates single-posting transactions
# smart_importer will predict and add the second posting using machine learning
CONFIG = [
    ElbaImporterML('Assets:RaiBa:IP:Giro'),
    RaibaCreditCardML('Liabilities:Raiba:P:CreditCard'),
]

# HOOKS apply smart_importer to all importers in CONFIG
HOOKS = [
    PredictPostings().hook,  # Predict expense/income accounts using ML
    # PredictPayees().hook,  # Optional: Also predict payee names
]
