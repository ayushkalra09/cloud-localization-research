# Localization Research Dataset Downloader & Cleaner

This repository provides scripts to download and clean multilingual localization datasets from the **OPUS KDE4 corpus**.

The datasets are intended for **localization research, machine translation evaluation, multilingual NLP experiments, and LLM benchmarking**.

The pipeline consists of two main stages:

1. **Download** the required KDE4 language pairs.
2. **Clean** the downloaded parallel corpora using rule-based preprocessing and OpusFilter.

---

## Supported Language Pairs

The repository currently supports the following 20 English-to-target language pairs:

### High-resource

- en-de
- en-fr
- en-es
- en-it
- en-pt
- en-nl
- en-ru
- en-ja

### Medium-resource

- en-pl
- en-cs
- en-tr
- en-sv

### Low-resource / South Asian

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

Clone the repository:

```bash
git clone https://github.com/ayushkalra09/cloud-localization-research.git
cd cloud-localization-research
```

Create a virtual environment.

### Windows

```bash
python -m venv venv
venv\Scripts\activate
```

### macOS/Linux

```bash
python3 -m venv venv
source venv/bin/activate
```

Install the required dependencies:

```bash
pip install -r requirements.txt
```

---

# Dataset Pipeline

The complete pipeline consists of two scripts.

**Both scripts must be run from the repository root directory.**

```text
Repository Root
      │
      ▼
Install dependencies
      │
      ▼
download_kde4.py
      │
      ▼
Raw OPUS KDE4 datasets
      │
      ▼
clean_corpus.py
      │
      ▼
Clean parallel corpora
```

---

## Step 1: Download the KDE4 datasets

From the repository root, run:

```bash
python scripts/download_kde4.py
```

The downloader retrieves the requested language pairs from the **OPUS KDE4 corpus**.

The downloaded datasets are stored under:

```text
datasets/
```

The directory structure will look similar to:

```text
datasets/
├── en-de/
├── en-fr/
├── en-es/
├── en-it/
├── en-pt/
├── en-nl/
├── en-ru/
├── en-ja/
├── en-pl/
├── en-cs/
├── en-tr/
├── en-sv/
├── en-hi/
├── en-ta/
├── en-te/
├── en-kn/
├── en-ml/
├── en-bn/
├── en-ne/
└── en-si/
```

The exact directories depend on which language pairs are available in the OPUS KDE4 corpus.

### Missing Language Pairs

Some requested language pairs may not be available in KDE4.

If a language pair is unavailable, the downloader reports the failure, such as a `404`, and continues downloading the remaining pairs.

This behavior is expected and does not stop the entire download process.

---

# Step 2: Clean the datasets

After downloading the datasets, run the cleaning pipeline from the **repository root**:

```bash
python scripts/clean_corpus.py
```

The cleaning script processes the available language-pair directories under:

```text
datasets/
```

and produces cleaned parallel corpora.

---

# Cleaning Methodology

The cleaning pipeline combines **rule-based preprocessing** with **OpusFilter-based filtering**.

The goal is to remove common noise and alignment problems found in software localization corpora while preserving legitimate technical terminology and software-specific content.

The cleaning process is intentionally conservative. It prioritizes **precision and reproducibility** over aggressively removing every potentially noisy sentence.

---

## 1. Empty Sentence Removal

Sentence pairs are discarded if either the source or target sentence is empty.

For example:

```text
Source: ""
Target: कुछ पाठ
```

is removed.

---

## 2. Duplicate Removal

Exact duplicate source-target sentence pairs are removed using OpusFilter.

This prevents repeated sentence pairs from unnecessarily influencing downstream experiments.

---

## 3. KDE Metadata and Artifact Cleaning

KDE4 is a software localization corpus and may contain metadata or development artifacts that are not intended to be part of the translated sentence.

The preprocessing stage detects high-confidence artifacts such as:

- attached metadata fields
- `Name`
- `GenericName`
- `Description`
- `Comment`
- `Keywords`
- `Title`
- `Action`
- `Tooltip`
- `Status`
- `Label`
- KDE-style `@action`
- KDE-style `@title`
- KDE-style `@info`
- certain developer-comment artifacts
- malformed escape sequences
- obvious metadata identifiers

For example:

```text
हिन्दी अनुवादName
```

may be cleaned to:

```text
हिन्दी अनुवाद
```

The cleaner uses conservative rules so that legitimate software terminology is not unnecessarily removed.

---

## 4. Unicode and Script Validation

The target sentence is checked against the expected writing system of the target language.

Examples include:

- Hindi / Nepali → Devanagari
- Bengali → Bengali
- Tamil → Tamil
- Telugu → Telugu
- Kannada → Kannada
- Malayalam → Malayalam
- Sinhala → Sinhala
- Japanese → Japanese scripts
- Russian → Cyrillic

A minimum script-density requirement is applied to non-Latin target languages.

This helps identify sentences containing an excessive amount of unrelated or corrupted text.

---

## 5. Indic Text Normalization

For supported Indic languages, the pipeline applies normalization using the **Indic NLP Library**.

This helps normalize Unicode representations and improve consistency across the corpus.

Supported Indic languages include:

- Hindi
- Bengali
- Tamil
- Telugu
- Kannada
- Malayalam
- Nepali

---

## 6. Source-Aware Latin / English Noise Detection

A key challenge in software localization corpora is that target-language sentences can contain unexpected English or Latin text.

However, simply removing all Latin text would be incorrect.

Software localization legitimately contains terms such as:

```text
KDE
Qt
ASCII
PDF
XML
URL
API
C++
Java
Python
```

Therefore, the cleaning pipeline uses a **source-aware approach**.

The English source sentence and target sentence are compared at the token level.

For example:

```text
Source:
Save the file as PDF

Target:
PDF के रूप में फ़ाइल सहेजें
```

`PDF` is a legitimate technical term and is preserved.

On the other hand:

```text
Source:
Save the file

Target:
फ़ाइल सहेजें Load a word list from a file
```

contains a substantial English phrase that is not supported by the corresponding source sentence. This is treated as a strong noise signal.

The cleaner therefore considers multiple signals, including:

- whether a Latin token occurs in the source
- whether the token is a known technical term
- whether multiple unsupported English tokens occur together
- whether an English phrase is attached to an otherwise non-English sentence
- whether the text resembles known KDE metadata

The filter does **not** assume that every English word appearing in a non-English target is noise.

---

## 7. Alphabetic and Character Density Filtering

Sentences with an unusually low proportion of alphabetic characters are removed.

This helps identify:

- corrupted lines
- formatting artifacts
- non-sentence content
- malformed data

---

## 8. Length Filtering

OpusFilter is used to remove extreme sentence lengths.

The pipeline applies:

- minimum and maximum word-length constraints
- minimum and maximum character-length constraints

This removes unusually short or excessively long segments that are more likely to be metadata, corrupted content, or poor alignments.

---

## 9. Length-Ratio Filtering

Source and target sentences are compared using character and word-length ratios.

Extremely disproportionate sentence pairs are removed.

This helps identify potential alignment errors and unrelated sentence pairs.

The thresholds are intentionally conservative to account for natural differences in sentence length between languages.

---

## 10. Near-Duplicate / Untranslated Pair Filtering

OpusFilter's `LongestCommonSubstringFilter` is used to identify source-target pairs with excessive textual overlap.

This helps remove cases where the source sentence was copied into the target instead of being properly translated.

---

## 11. Language Identification

The final filtering stage uses **FastText language identification**.

The source and target sentences are checked against their expected languages.

This helps remove:

- incorrectly aligned sentences
- sentences written predominantly in another language
- corrupted language segments

The FastText language identification model is automatically downloaded if it is not already available locally.

---

# Output

After cleaning, each language-pair directory contains the cleaned parallel corpus.

For example:

```text
datasets/
└── en-hi/
    ├── clean.en
    └── clean.hi
```

The source and target files remain line-aligned.

For example:

```text
clean.en:
Save the file as PDF
Open the configuration window
Change the display settings
```

```text
clean.hi:
फ़ाइल को PDF के रूप में सहेजें
विन्यास विंडो खोलें
प्रदर्शन सेटिंग बदलें
```

Line `n` in the source file corresponds to line `n` in the target file.

---

# Reproducibility

The cleaning process is fully automated rather than relying on manual removal of individual sentences.

This allows the same preprocessing methodology to be applied consistently across all supported language pairs.

The pipeline prioritizes **precision and reproducibility** over attempting to remove every possible noisy sentence.

Some residual noise may remain in the final corpus, particularly in software-specific terminology and metadata-heavy segments. This is an intentional trade-off to avoid over-filtering valid translations.

---

# Repository Structure

```text
cloud-localization-research/
│
├── datasets/
│   ├── en-de/
│   ├── en-fr/
│   ├── ...
│   └── en-si/
│
├── outputs/
│
├── scripts/
│   ├── config.py
│   ├── download_kde4.py
│   └── clean_corpus.py
│
├── requirements.txt
│
└── README.md
```

---

# Running the Complete Pipeline

From the **repository root**, run the following commands in order.

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Download datasets

```bash
python scripts/download_kde4.py
```

### 3. Clean datasets

```bash
python scripts/clean_corpus.py
```

The resulting cleaned parallel corpora will be stored inside the corresponding language-pair directories under:

```text
datasets/
```

---

# Future Work

Potential future additions include:

- BLEU evaluation
- chrF evaluation
- COMET evaluation
- multilingual translation quality evaluation
- dataset statistics and visualization
- language-pair quality comparison
- additional OPUS localization corpora
- automated corpus quality reports
- downstream LLM benchmarking

---

# Notes

- The downloader retrieves data from the OPUS KDE4 corpus.
- Not all requested language pairs may be available in KDE4.
- Missing pairs are skipped without terminating the entire download process.
- Both `download_kde4.py` and `clean_corpus.py` must be executed from the **repository root**.
- The cleaning pipeline is designed to be language-independent wherever possible.
- Technical terms and software-specific identifiers are intentionally preserved.
- The final corpus may contain a small amount of residual noise.
- The cleaning strategy prioritizes reproducibility and precision over aggressive filtering.
- Intermediate preprocessing files are removed after processing.
- Rejection logs generated by the cleaning stage can be retained for inspection.