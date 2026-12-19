import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests
from tqdm import tqdm

from config import BASE_URL

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
XML_DIR = RAW_DIR / "xml"
XML_DIR.mkdir(parents=True, exist_ok=True)

WORKERS = 4


def download(setid):
    path = XML_DIR / f"{setid}.xml"
    if path.exists() and path.stat().st_size > 0:
        return setid, "skipped", None

    url = f"{BASE_URL}/spls/{setid}.xml"
    last_error = None
    for attempt in range(4):
        try:
            r = requests.get(url, timeout=60)
            if r.status_code == 200 and r.content.lstrip().startswith(b"<"):
                tmp = path.with_suffix(".tmp")
                tmp.write_bytes(r.content)
                tmp.replace(path)
                return setid, "ok", None
            last_error = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            last_error = str(e)
        time.sleep(2 ** attempt)
    return setid, "failed", last_error


def main():
    df = pd.read_csv(RAW_DIR / "setids.csv")
    setids = df["setid"].tolist()

    if len(sys.argv) > 1:
        setids = setids[: int(sys.argv[1])]

    print(f"Labels to process: {len(setids)}")
    counts = {"ok": 0, "skipped": 0, "failed": 0}
    failed = []

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = [pool.submit(download, s) for s in setids]
        for fut in tqdm(as_completed(futures), total=len(futures)):
            setid, status, error = fut.result()
            counts[status] += 1
            if status == "failed":
                failed.append({"setid": setid, "error": error})

    if failed:
        pd.DataFrame(failed).to_csv(RAW_DIR / "failed_downloads.csv", index=False)

    print("\n===== Summary =====")
    print(counts)
    print("Files in xml folder:", len(list(XML_DIR.glob("*.xml"))))


if __name__ == "__main__":
    main()