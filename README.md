# Localization Research Dataset Downloader

This repository downloads multilingual localization datasets from the **OPUS KDE4 corpus** using the Hugging Face `datasets` library.

The datasets are intended for localization research, translation evaluation, and LLM benchmarking.

---

## Supported Language Pairs

- en-de
- en-fr
- en-es
- en-it
- en-pt
- en-nl
- en-ru
- en-ja
- en-pl
- en-cs
- en-tr
- en-sv
- en-hi
- en-ta
- en-te
- en-kn
- en-ml
- en-bn
- en-ne
- en-si

---

## Installation

Clone the repository

```bash
git clone https://github.com/ayushkalra09/cloud-localization-research.git

cd localization-research
```

Create a virtual environment

Windows

```bash
python -m venv venv

venv\Scripts\activate
```

macOS/Linux

```bash
python3 -m venv venv

source venv/bin/activate
```

Install dependencies

```bash
pip install -r requirements.txt
```

---

## Download datasets

```bash
python scripts/download_kde4.py
```

The datasets will automatically be downloaded into

```

datasets/

    en-de/
        train.csv

    en-fr/
        train.csv

    ...

```

---

## Repository Structure

```

localization-research/

│

├── datasets/

├── outputs/

├── scripts/

│   ├── config.py

│   └── download_kde4.py

├── requirements.txt

└── README.md

```

---

## Future Work

This repository will later include

- BLEU evaluation

---

## Notes

The downloader retrieves language pairs from the official OPUS KDE4 corpus.

Some requested language pairs may not exist in the KDE4 corpus. If a pair is unavailable, the downloader reports a `404` and continues downloading the remaining pairs.

This behavior is expected and does not stop the download process.