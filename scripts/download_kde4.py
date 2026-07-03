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


def download_pair(src: str, tgt: str):

    pair = f"{src}-{tgt}"

    pair_dir = DATASET_DIR / pair

    if pair_dir.exists() and any(pair_dir.iterdir()):
        print(f"Skipping {pair} (already downloaded)")
        return

    pair_dir.mkdir(exist_ok=True)

    zip_path = pair_dir / f"{pair}.zip"

    url = f"{BASE_URL}/{pair}.txt.zip"

    print(f"\nDownloading {pair}")
    print(url)

    download_file(url, zip_path)

    print("Extracting...")

    extract_zip(zip_path, pair_dir)

    zip_path.unlink()

    print(f"Finished {pair}")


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