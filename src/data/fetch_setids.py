import time
from pathlib import Path

import pandas as pd
import requests
from tqdm import tqdm

from config import BASE_URL, OTC_DOCTYPE, CATEGORIES

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)


def get_json(session, params, retries=4):
    for attempt in range(retries):
        try:
            r = session.get(f"{BASE_URL}/spls.json", params=params, timeout=60)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            print(f"  retry {attempt + 1} after error: {e}")
            time.sleep(2 ** attempt)
    raise RuntimeError(f"Failed after retries: {params}")


def fetch_ingredient(session, name):
    rows, page = [], 1
    while True:
        data = get_json(session, {
            "drug_name": name,
            "doctype": OTC_DOCTYPE,
            "pagesize": 100,
            "page": page,
        })
        rows.extend(data["data"])
        if page >= data["metadata"]["total_pages"]:
            break
        page += 1
        time.sleep(0.2)
    return rows


def main():
    session = requests.Session()
    all_rows = []

    for category, ingredients in CATEGORIES.items():
        for name in tqdm(ingredients, desc=category):
            rows = fetch_ingredient(session, name)
            for row in rows:
                row["category"] = category
                row["query"] = name
            all_rows.extend(rows)
            print(f"  {name}: {len(rows)} labels")

    long_df = pd.DataFrame(all_rows)
    long_df.to_csv(RAW_DIR / "setids_long.csv", index=False, encoding="utf-8")

    unique_df = (
        long_df.groupby("setid")
        .agg(
            title=("title", "first"),
            published_date=("published_date", "first"),
            spl_version=("spl_version", "first"),
            categories=("category", lambda s: ";".join(sorted(set(s)))),
            queries=("query", lambda s: ";".join(sorted(set(s)))),
        )
        .reset_index()
    )
    unique_df.to_csv(RAW_DIR / "setids.csv", index=False, encoding="utf-8")

    print("\n===== Summary =====")
    print("Total rows (with overlaps):", len(long_df))
    print("Unique setids:", len(unique_df))
    print("\nLabels per category:")
    print(long_df.drop_duplicates(["setid", "category"])["category"].value_counts())


if __name__ == "__main__":
    main()