"""Programmatic dataset loader for CompareBite."""

from __future__ import annotations

import logging
from typing import Optional

import pandas as pd
from datasets import load_dataset as hf_load_dataset

DATASET_ID = "ManikaSaini/zomato-restaurant-recommendation"

logger = logging.getLogger(__name__)


def load_zomato_dataset(
    dataset_id: str = DATASET_ID,
    split: str = "train",
    cache_dir: Optional[str] = None,
) -> pd.DataFrame:
    """Load the Zomato dataset from Hugging Face and return it as a Pandas DataFrame.

    Args:
        dataset_id: Hugging Face dataset repository ID.
        split: Dataset split to load (default: 'train').
        cache_dir: Optional local cache directory for Hugging Face datasets.

    Returns:
        pd.DataFrame containing the raw dataset records.

    Raises:
        RuntimeError: If the dataset cannot be fetched or loaded.
    """
    try:
        logger.info("Loading dataset '%s' (split='%s')...", dataset_id, split)
        ds = hf_load_dataset(dataset_id, split=split, cache_dir=cache_dir)
        df = ds.to_pandas()
        logger.info("Loaded %d rows and %d columns.", len(df), len(df.columns))
        return df
    except Exception as exc:
        raise RuntimeError(
            f"Failed to load dataset '{dataset_id}' (split='{split}'): {exc}"
        ) from exc


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    dataframe = load_zomato_dataset()
    print(f"Loaded shape: {dataframe.shape}")
    print(f"Columns: {list(dataframe.columns)}")
