#!/usr/bin/env python
"""Faut-il réentraîner le RF nébulosité ? Validation temporelle honnête.

Compare, sur les tranches **postérieures** à l'entraînement du modèle en
production (donc hors échantillon pour lui) :

- le seuillage actuel (``optimize._predict_tranche``, seuils de prod) ;
- le RF en production (``nebulosite_rf.joblib``) ;
- un RF candidat réentraîné en **fenêtre croissante** : pour chaque mois M
  après la coupure, entraîné sur tout ce qui précède M, testé sur M (mêmes
  hyperparamètres que ``train_nebulosite_rf.entrainer``).

Le candidat n'est à adopter (``python calibration/train_nebulosite_rf.py``)
que si sa MAE cumulée est nettement meilleure que celle du RF prod — l'IC95
bootstrap apparié de Δ MAE (candidat − prod) doit exclure 0. Ce script
n'écrit rien : il ne fait que mesurer.

Usage
-----
    python calibration/valider_rf_nebulosite.py
    python calibration/valider_rf_nebulosite.py --coupure-prod 2026-09-30

``--coupure-prod`` = dernier jour inclus dans l'entraînement du modèle en
production (cf. ``docs/calibration_pictos.md``, entrée de son adoption).
"""

from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "calibration"))

from optimize import _S1_CUR, _S2_CUR, _S3_CUR, _S_CIRC_CUR, _predict_tranche  # noqa: E402
from train_nebulosite_rf import (  # noqa: E402
    _DATASET,
    _MODELE_SORTIE,
    FEATURES,
    charger_donnees_completes,
    entrainer,
)

#: Coupure du modèle actuellement en production (entraîné le 2026-09-30).
_COUPURE_PROD_DEFAUT = "2026-09-30"


def _stats(d: pd.DataFrame, col: str) -> str:
    e = d[col].astype(int) - d["mf_wmo"]
    return f"MAE {e.abs().mean():.3f}  biais {e.mean():+.3f}  (n={len(d)})"


def main(coupure_prod: str) -> None:
    # Le modèle prod doit se charger sans incohérence de version (issue #64).
    warnings.simplefilter("error")

    df = charger_donnees_completes(_DATASET)
    df["mois"] = pd.to_datetime(df["jour_local"]).dt.to_period("M")
    df["seuil"] = [
        _predict_tranche(r, _S1_CUR, _S2_CUR, _S3_CUR, _S_CIRC_CUR) for _, r in df.iterrows()
    ]
    df = df.dropna(subset=["seuil"])
    df["rf_prod"] = joblib.load(_MODELE_SORTIE).predict(df[FEATURES].to_numpy())

    coupure = pd.Timestamp(coupure_prod)
    hors = df[pd.to_datetime(df["jour_local"]) > coupure].copy()
    print(f"Dataset : {len(df)} tranches ciel complètes, jusqu'au {df['jour_local'].max()}")
    print(f"Hors échantillon du RF prod (> {coupure_prod}) : {len(hors)} tranches")
    if hors.empty:
        print("Aucune tranche nouvelle — rien à valider.")
        return

    print("\nFenêtre croissante (train < mois M, test = M) :")
    blocs = []
    for mois in sorted(hors["mois"].unique()):
        train = df[df["mois"] < mois]
        test = hors[hors["mois"] == mois].copy()
        test["rf_cand"] = entrainer(train).predict(test[FEATURES].to_numpy())
        blocs.append(test)
        print(
            f"  {mois}  train n={len(train):4d} | seuil {_stats(test, 'seuil')}"
            f" | prod {_stats(test, 'rf_prod')} | cand {_stats(test, 'rf_cand')}"
        )
    tout = pd.concat(blocs)

    print("\nCumul hors échantillon :")
    for col, nom in (("seuil", "Seuillage"), ("rf_prod", "RF prod"), ("rf_cand", "Candidat")):
        print(f"  {nom:10s} {_stats(tout, col)}")

    delta = (tout["rf_cand"] - tout["mf_wmo"]).abs() - (tout["rf_prod"] - tout["mf_wmo"]).abs()
    rng = np.random.default_rng(0)
    boots = [rng.choice(delta.to_numpy(), len(delta)).mean() for _ in range(5000)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    print(f"\nΔ MAE (candidat − prod) = {delta.mean():+.3f}  IC95 [{lo:+.3f}, {hi:+.3f}]")
    print(f"Tranches où candidat et prod diffèrent : {(tout['rf_cand'] != tout['rf_prod']).sum()}")
    if hi < 0:
        print("→ Candidat nettement meilleur : réentraînement à proposer.")
    else:
        print("→ Pas de gain démontré : garder le modèle en production.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--coupure-prod", default=_COUPURE_PROD_DEFAUT)
    main(parser.parse_args().coupure_prod)
