"""Dataset inspection utility for CompareBite."""

from __future__ import annotations

import json
import logging
from typing import Any

import pandas as pd
from huggingface_hub import HfApi

from src.data.load_dataset import DATASET_ID, load_zomato_dataset

logger = logging.getLogger(__name__)


def list_repository_files(dataset_id: str = DATASET_ID) -> list[str]:
    """List files available in the Hugging Face dataset repository."""
    api = HfApi()
    return api.list_repo_files(repo_id=dataset_id, repo_type="dataset")


def inspect_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    """Compute schema, missing values, duplicates, and sample records."""
    missing_counts = df.isna().sum().to_dict()
    dtypes = {col: str(dtype) for col, dtype in df.dtypes.items()}
    duplicate_rows = int(df.duplicated().sum())

    sample_cols = [
        c
        for c in ["name", "location", "rate", "votes", "cuisines", "rest_type", "approx_cost(for two people)"]
        if c in df.columns
    ]
    samples = df[sample_cols].head(3).to_dict(orient="records") if sample_cols else []

    return {
        "num_records": int(len(df)),
        "num_columns": int(len(df.columns)),
        "columns": list(df.columns),
        "dtypes": dtypes,
        "missing_values": {k: int(v) for k, v in missing_counts.items()},
        "duplicate_rows": duplicate_rows,
        "sample_records": samples,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    files = list_repository_files()
    print("Available files:", files)

    df = load_zomato_dataset()
    report = inspect_dataframe(df)
    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
