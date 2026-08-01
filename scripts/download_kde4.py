from pathlib import Path
import zipfile
import requests
from tqdm import tqdm

from config import LANGUAGE_PAIRS


ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = ROOT / "datasets"

DATASET_DIR.mkdir(exist_ok=True)

BASE_URL = "https://object.pouta.csc.fi/OPUS-KDE4/v2/moses"


def download_file(url: str, output_path: Path):

    response = requests.get(url, stream=True)

    if response.status_code != 200:
        raise Exception(f"Download failed ({response.status_code})")

    total_size = int(response.headers.get("content-length", 0))

    with open(output_path, "wb") as file, tqdm(
        desc=output_path.name,
        total=total_size,
        unit="B",
        unit_scale=True,
        unit_divisor=1024,
    ) as progress:

        for chunk in response.iter_content(chunk_size=8192):
            if chunk:
                file.write(chunk)
                progress.update(len(chunk))


def extract_zip(zip_path: Path, extract_dir: Path):

    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        zip_ref.extractall(extract_dir)


def rename_extracted_files(pair_dir: Path, opus_pair: str, local_pair: str, l1: str, l2: str):
    """
    OPUS extracts files named after the alphabetically-sorted pair
    (e.g. KDE4.de-en.de), but our folder/convention uses src-tgt order
    (e.g. datasets/en-de/KDE4.en-de.de). Rename to match.
    """
    for lang in (l1, l2):
        old_name = pair_dir / f"KDE4.{opus_pair}.{lang}"
        new_name = pair_dir / f"KDE4.{local_pair}.{lang}"
        if old_name.exists() and old_name != new_name:
            old_name.rename(new_name)
        elif not old_name.exists():
            print(f"  [!] Expected extracted file not found: {old_name.name}")


def download_pair(src: str, tgt: str):
    # Sort language codes alphabetically to match OPUS naming convention
    l1, l2 = sorted([src, tgt])

    # OPUS filename on server
    opus_pair = f"{l1}-{l2}"

    # Your target directory name (e.g., datasets/en-bn)
    local_pair = f"{src}-{tgt}"
    pair_dir = DATASET_DIR / local_pair

    if pair_dir.exists() and any(pair_dir.iterdir()):
        print(f"Skipping {local_pair} (already downloaded)")
        return

    pair_dir.mkdir(exist_ok=True)
    zip_path = pair_dir / f"{opus_pair}.zip"
    url = f"{BASE_URL}/{opus_pair}.txt.zip"

    print(f"\nDownloading {local_pair} from {url}")

    download_file(url, zip_path)

    print("Extracting...")
    extract_zip(zip_path, pair_dir)
    zip_path.unlink()

    # Fix naming mismatch when opus_pair order != local_pair order
    if opus_pair != local_pair:
        rename_extracted_files(pair_dir, opus_pair, local_pair, l1, l2)

    print(f"Finished {local_pair}")


def main():

    print("=" * 60)
    print("Downloading OPUS KDE4")
    print("=" * 60)

    for src, tgt in LANGUAGE_PAIRS:

        try:
            download_pair(src, tgt)

        except Exception as e:
            print(f"Failed: {src}-{tgt}")
            print(e)

    print("\nDone!")


if __name__ == "__main__":
    main()