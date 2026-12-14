"""Обучение модели сервиса по выбранной в ML.ipynb конфигурации.

Из корня проекта установите зависимости из requirements.txt, положите исходный
LendingClub CSV в data/raw/accepted.csv и выполните notebooks/EDA.ipynb.
Затем запустите python train_model.py для записи service/model.cbm.
Для сравнения без замены модели используйте python train_model.py --output data/model.cbm.
"""

from argparse import ArgumentParser
from pathlib import Path

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier

from service.schemas import Loan

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "interim"
CATEGORIES = ["emp_length", "home_ownership", "purpose", "term", "application_type"]
NUMERIC = [
    name for name in Loan.model_fields
    if name not in CATEGORIES and name not in ("issue_d", "earliest_cr_line")
]


def features(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame[NUMERIC].astype(float)
    result["loan_to_income"] = result["loan_amnt"] / result["annual_inc"]
    limit = result["total_rev_hi_lim"]
    result["balance_to_limit"] = (result["revol_bal"] / limit.where(limit > 0)).fillna(0)
    result["credit_history_years"] = (frame["issue_d"] - frame["earliest_cr_line"]).dt.days / 365.25

    for name in ["loan_amnt", "annual_inc", "revol_bal", "total_rev_hi_lim"]:
        result[name] = np.log1p(result[name])
    for name in CATEGORIES:
        result[name] = frame[name].str.strip().str.lower().astype(object)
    return result


def train_model() -> CatBoostClassifier:
    columns = [*Loan.model_fields, "target"]
    train = pd.read_parquet(DATA / "train_clean.parquet", columns=columns)
    validation = pd.read_parquet(DATA / "val_clean.parquet", columns=columns)
    stop = validation.loc[validation["issue_d"] < "2014-07-01"]

    model = CatBoostClassifier(
        iterations=350,
        depth=4,
        learning_rate=0.08,
        loss_function="Logloss",
        eval_metric="AUC",
        random_seed=42,
        thread_count=4,
        allow_writing_files=False,
        verbose=False,
    )
    model.fit(
        features(train),
        train["target"].to_numpy(),
        cat_features=CATEGORIES,
        eval_set=(features(stop), stop["target"].to_numpy()),
        early_stopping_rounds=40,
    )
    return model


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "service" / "model.cbm")
    args = parser.parse_args()
    model = train_model()
    model.save_model(str(args.output))
    print(f"Модель сохранена в {args.output}. Деревьев: {model.tree_count_}")
