"""
Regenera model.pkl com as MESMAS versoes de libs da Lambda (sklearn 1.4.2).
O pickle antigo foi gerado com sklearn 1.1.3 e quebra no carregamento em 1.4.2.

Uso (na pasta modelo):
  pip install -r requirements-train.txt
  python train_export.py
"""
from __future__ import annotations

import pickle
from pathlib import Path

import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

DATA_URL = "http://raw.githubusercontent.com/datasciencedojo/datasets/master/titanic.csv"
OUT_PATH = Path(__file__).resolve().parent / "model.pkl"


def main() -> None:
    df = pd.read_csv(DATA_URL)
    target = "Survived"
    ignore_cols = ["Name", "PassengerId", "Ticket", "Cabin"]
    numeric_preds = list(set(df._get_numeric_data().columns) - set([target] + ignore_cols))
    cat_preds = list(set(df.columns) - set([target] + ignore_cols + numeric_preds))

    df_prep = pd.concat(
        [df[numeric_preds], df[[target]], pd.get_dummies(df[cat_preds], drop_first=True)],
        axis=1,
    ).fillna(0)

    # Ordem fixa (evita set nao-deterministico do notebook) — o modelo guarda feature_names_in_.
    predictors = sorted(set(df_prep.columns) - {target})

    X = df_prep[predictors]
    y = df_prep[target]
    X_train, _, y_train, _ = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    rf = RandomForestClassifier(
        n_estimators=100, oob_score=True, max_depth=5, random_state=42
    )
    rf.fit(X_train, y_train)

    with open(OUT_PATH, "wb") as f:
        pickle.dump(rf, f)

    print(f"Modelo salvo em: {OUT_PATH}")
    print(f"scikit-learn (treino): {sklearn.__version__}")
    print(f"feature_names_in_: {list(rf.feature_names_in_)}")


if __name__ == "__main__":
    main()
