from hashlib import sha256
from math import log1p
from pathlib import Path

from catboost import CatBoostClassifier

from service.schemas import Loan

model_path = Path(__file__).with_name("model.cbm")
model_id = "CatBoost:" + sha256(model_path.read_bytes()).hexdigest()[:12]
model = CatBoostClassifier()
model.load_model(str(model_path))


def predict(loan: Loan) -> float:
    features = loan.model_dump(exclude={"issue_d", "earliest_cr_line"})
    features["loan_to_income"] = loan.loan_amnt / loan.annual_inc
    limit = loan.total_rev_hi_lim
    features["balance_to_limit"] = loan.revol_bal / limit if limit > 0 else 0
    features["credit_history_years"] = (loan.issue_d - loan.earliest_cr_line).days / 365.25

    for name in ["loan_amnt", "annual_inc", "revol_bal", "total_rev_hi_lim"]:
        features[name] = log1p(features[name])
    for name in ["emp_length", "home_ownership", "purpose", "term", "application_type"]:
        features[name] = features[name].lower()

    row = [features[name] for name in model.feature_names_]
    return float(model.predict_proba(row, thread_count=1)[1])
