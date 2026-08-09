import logging
from pathlib import Path
import re
import subprocess
import urllib.request
import csv

from indicnlp.normalize.indic_normalize import IndicNormalizerFactory
import yaml


# ============================================================================
# Logging
# ============================================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


# ============================================================================
# Supported Language Pairs
# ============================================================================

LANGUAGE_PAIRS = [
    # High-resource
    ("en", "de"),
    ("en", "fr"),
    ("en", "es"),
    ("en", "it"),
    ("en", "pt"),
    ("en", "nl"),
    ("en", "ru"),
    ("en", "ja"),

    # Medium-resource
    ("en", "pl"),
    ("en", "cs"),
    ("en", "tr"),
    ("en", "sv"),

    # Low-resource Indic / South Asian
    ("en", "hi"),
    ("en", "ta"),
    ("en", "te"),
    ("en", "kn"),
    ("en", "ml"),
    ("en", "bn"),
    ("en", "ne"),
    ("en", "si"),
]


# ============================================================================
# Unicode Script Registry
# ============================================================================

UNICODE_RANGES = {
    # Indic / South Asian
    "hi": r"[\u0900-\u097F]",
    "bn": r"[\u0980-\u09FF]",
    "ta": r"[\u0B80-\u0BFF]",
    "te": r"[\u0C00-\u0C7F]",
    "kn": r"[\u0C80-\u0CFF]",
    "ml": r"[\u0D00-\u0D7F]",
    "si": r"[\u0D80-\u0DFF]",
    "ne": r"[\u0900-\u097F]",

    # Japanese
    "ja": r"[\u3040-\u30FF\u3400-\u4DBF\u4E00-\u9FFF]",

    # Cyrillic
    "ru": r"[\u0400-\u04FF]",

    # Latin languages
    "de": r"[a-zA-Z\u00C0-\u024F]",
    "fr": r"[a-zA-Z\u00C0-\u024F]",
    "es": r"[a-zA-Z\u00C0-\u024F]",
    "it": r"[a-zA-Z\u00C0-\u024F]",
    "pt": r"[a-zA-Z\u00C0-\u024F]",
    "nl": r"[a-zA-Z\u00C0-\u024F]",
    "pl": r"[a-zA-Z\u00C0-\u024F]",
    "cs": r"[a-zA-Z\u00C0-\u024F]",
    "tr": r"[a-zA-Z\u00C0-\u024F]",
    "sv": r"[a-zA-Z\u00C0-\u024F]",
}


LATIN_TARGETS = {
    "de",
    "fr",
    "es",
    "it",
    "pt",
    "nl",
    "pl",
    "cs",
    "tr",
    "sv",
}


INDIC_LANGUAGES = {
    "hi",
    "ml",
    "ta",
    "te",
    "bn",
    "kn",
    "ne",
}


# ============================================================================
# General Regex Patterns
# ============================================================================

HEX_ESCAPE_PATTERN = re.compile(
    r"\\x[0-9a-fA-F]{2}"
)

# Examples:
# %1
# %2
# %d
# %s
# % 1
# % 2
FORMAT_SPECIFIER_PATTERN = re.compile(
    r"%\s*\d+\s*[a-zA-Z]?|%[a-zA-Z]"
)

DBUS_URL_PATTERN = re.compile(
    r"(https?://|ftp://|dbus:|@[\w.-]+)"
)


# ============================================================================
# KDE Metadata Patterns
# ============================================================================

# These are common metadata labels that have appeared attached to
# translations in KDE4 data.
KDE_METADATA_TERMS = {
    "name",
    "genericname",
    "generic name",
    "description",
    "comment",
    "keywords",
    "keyword",
    "validation status",
    "temperature in kelvin",
    "color model",
    "colour model",
    "style name",
    "star name",
    "palette name",
    "category",
    "title",
    "action",
    "job",
    "info",
    "tooltip",
    "whats this",
    "what's this",
    "shortcut",
    "status",
    "label",
}


# Strong KDE metadata patterns.
KDE_AT_METADATA_PATTERN = re.compile(
    r"@\s*(?:action|title|info|job|category|tooltip|status|label)\b",
    re.IGNORECASE
)


# Examples:
#
# HindiName
# हिंदीName
# తెలుగుGenericName
# 日本語Description
#
# We only use this when the ASCII suffix is a known metadata term.
ATTACHED_KDE_METADATA_PATTERN = re.compile(
    r"(?P<suffix>"
    r"Name|GenericName|Description|Comment|Keywords?|"
    r"Validation\s+status|Temperature\s+in\s+Kelvin|"
    r"Color\s+Model|Colour\s+Model|Style\s+Name|"
    r"Star\s+Name|Palette\s+Name|Category|Title|"
    r"Action|Job|Info|Tooltip|Status|Label"
    r")"
    r"\s*$",
    re.IGNORECASE
)


# Metadata phrases that often appear as leaked developer comments.
COMMENT_NOISE_PATTERNS = [
    re.compile(
        r"\bwhere\s+to\s+open\s+(?:a|the)?\s*(?:file|folder|directory)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bthis\s+is\s+a\s+path\s+name\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bthis\s+field\s+is\b.*\btranslation\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:you\s+)?should\s+include\s+the\s+(?:slash|path)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bfor\s+(?:more\s+)?information\b",
        re.IGNORECASE,
    ),
]


# ============================================================================
# Source-aware English / Latin Token Detection
# ============================================================================

# ASCII words.
LATIN_WORD_PATTERN = re.compile(
    r"[A-Za-z][A-Za-z0-9_+.#'-]*"
)


# We deliberately preserve common technical tokens.
#
# These are very common in software localization and should NOT be treated
# as noise merely because they occur in the target.
SAFE_TECHNICAL_TERMS = {
    "kde",
    "qt",
    "c",
    "c++",
    "c#",
    "java",
    "python",
    "javascript",
    "typescript",
    "html",
    "css",
    "xml",
    "json",
    "yaml",
    "sql",
    "api",
    "url",
    "uri",
    "http",
    "https",
    "ftp",
    "tcp",
    "udp",
    "ip",
    "ipv4",
    "ipv6",
    "ascii",
    "unicode",
    "utf8",
    "utf-8",
    "pdf",
    "png",
    "jpg",
    "jpeg",
    "gif",
    "svg",
    "bmp",
    "wav",
    "mp3",
    "mp4",
    "avi",
    "zip",
    "gzip",
    "tar",
    "rpm",
    "deb",
    "linux",
    "unix",
    "windows",
    "macos",
    "x11",
    "dbus",
    "opengl",
    "openssl",
    "gcc",
    "g++",
    "git",
    "svn",
    "ssh",
    "ssl",
    "tls",
}


# Common English function words are not useful evidence of metadata leakage.
ENGLISH_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "has",
    "have",
    "if",
    "in",
    "into",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "their",
    "this",
    "to",
    "was",
    "were",
    "with",
}


def extract_latin_tokens(text: str) -> set[str]:
    """
    Extract ASCII/Latin tokens and normalize them to lowercase.
    """
    return {
        token.lower()
        for token in LATIN_WORD_PATTERN.findall(text)
        if token.strip()
    }


def normalize_token(token: str) -> str:
    return token.lower().strip(".,;:!?()[]{}\"'`")


def meaningful_source_tokens(source: str) -> set[str]:
    """
    Extract source English tokens while ignoring common stopwords.
    """
    tokens = extract_latin_tokens(source)

    return {
        normalize_token(token)
        for token in tokens
        if normalize_token(token)
        and normalize_token(token) not in ENGLISH_STOPWORDS
    }


def meaningful_target_latin_tokens(target: str) -> set[str]:
    """
    Extract Latin/English tokens from target, ignoring common English
    stopwords and known harmless technical terms.
    """
    tokens = extract_latin_tokens(target)

    result = set()

    for token in tokens:
        token = normalize_token(token)

        if not token:
            continue

        if token in ENGLISH_STOPWORDS:
            continue

        if token in SAFE_TECHNICAL_TERMS:
            continue

        result.add(token)

    return result


# ============================================================================
# Basic Target Script Verification
# ============================================================================

def calculate_script_ratio(text: str, lang: str) -> float:
    if lang not in UNICODE_RANGES:
        return 1.0

    regex = re.compile(UNICODE_RANGES[lang])

    matched_chars = len(regex.findall(text))

    non_space_chars = len(
        text.replace(" ", "").replace("\t", "")
    )

    if non_space_chars == 0:
        return 0.0

    return matched_chars / non_space_chars


# ============================================================================
# KDE Metadata Cleaning
# ============================================================================

def remove_attached_kde_metadata(text: str) -> tuple[str, list[str]]:
    """
    Removes strong KDE metadata suffixes only when they appear at the end
    of the target sentence.

    Example:
        'डिज़ीकैम इमेज़ प्लगइनName'
            ->
        'डिज़ीकैम इमेज़ प्लगइन'
    """

    reasons = []

    original = text

    match = ATTACHED_KDE_METADATA_PATTERN.search(text)

    if match:
        suffix = match.group("suffix")

        # Only remove if the suffix is a known KDE metadata term.
        if suffix.lower() in KDE_METADATA_TERMS:
            text = text[:match.start()].rstrip()

            reasons.append(
                f"attached_kde_metadata:{suffix}"
            )

    if text != original:
        return text.strip(), reasons

    return text.strip(), reasons


def remove_kde_at_metadata(text: str) -> tuple[str, list[str]]:
    """
    Handles patterns such as:

        @ action
        @ title
        @ info
        @ job

    and removes the metadata portion.
    """

    match = KDE_AT_METADATA_PATTERN.search(text)

    if not match:
        return text.strip(), []

    cleaned = text[:match.start()].rstrip()

    return cleaned, [
        f"kde_at_metadata:{match.group(0).strip()}"
    ]


# ============================================================================
# Source-aware Noise Detection
# ============================================================================

def source_aware_noise_score(
    src: str,
    tgt: str,
) -> tuple[int, list[str]]:
    """
    Calculates a conservative noise score for Latin/English material
    occurring in a non-English target.

    This does NOT delete every English word.

    High confidence examples:
        Hindi + 'Name'
        Hindi + 'Temperature in Kelvin'
        Hindi + long English phrase absent from source

    Low confidence examples:
        Hindi + KDE
        Hindi + ASCII
        Hindi + PDF
        Hindi + a technical term occurring in source
    """

    score = 0
    reasons = []

    source_tokens = meaningful_source_tokens(src)
    target_tokens = meaningful_target_latin_tokens(tgt)

    if not target_tokens:
        return 0, []

    # ------------------------------------------------------------------
    # Rule 1: Known KDE metadata words in target
    # ------------------------------------------------------------------

    for token in target_tokens:

        if token in KDE_METADATA_TERMS:
            score += 3
            reasons.append(
                f"known_metadata:{token}"
            )

    # ------------------------------------------------------------------
    # Rule 2: Target Latin token is absent from source
    # ------------------------------------------------------------------

    unsupported_tokens = target_tokens - source_tokens

    # Long / unusual English words are stronger evidence.
    for token in unsupported_tokens:

        if token in SAFE_TECHNICAL_TERMS:
            continue

        if len(token) >= 8:
            score += 2
            reasons.append(
                f"unsupported_long_latin:{token}"
            )

        elif len(token) >= 5:
            score += 1
            reasons.append(
                f"unsupported_latin:{token}"
            )

    # ------------------------------------------------------------------
    # Rule 3: Multiple unsupported English tokens
    # ------------------------------------------------------------------

    if len(unsupported_tokens) >= 2:
        score += 2
        reasons.append(
            f"multiple_unsupported_latin_tokens:{len(unsupported_tokens)}"
        )

    # ------------------------------------------------------------------
    # Rule 4: Long contiguous ASCII phrase in target
    # ------------------------------------------------------------------

    ascii_phrases = re.findall(
        r"[A-Za-z]+(?:\s+[A-Za-z]+){2,}",
        tgt
    )

    for phrase in ascii_phrases:

        phrase_tokens = {
            normalize_token(x)
            for x in phrase.split()
            if normalize_token(x)
        }

        meaningful_phrase_tokens = {
            x
            for x in phrase_tokens
            if x not in ENGLISH_STOPWORDS
            and x not in SAFE_TECHNICAL_TERMS
        }

        if len(meaningful_phrase_tokens) < 2:
            continue

        unsupported_phrase_tokens = (
            meaningful_phrase_tokens - source_tokens
        )

        if len(unsupported_phrase_tokens) >= 2:
            score += 3
            reasons.append(
                f"unsupported_english_phrase:{phrase}"
            )

    # ------------------------------------------------------------------
    # Rule 5: Attached Latin material to non-Latin text
    # ------------------------------------------------------------------

    # Example:
    #   डिज़ीकैमName
    #   తెలుగుDescription
    #   日本語Name
    #
    # We only score this strongly if the attached word is NOT present
    # in the source.
    attached = re.search(
        r"[^\x00-\x7F]+([A-Za-z]{4,})\s*$",
        tgt
    )

    if attached:
        attached_word = attached.group(1).lower()

        if (
            attached_word not in source_tokens
            and attached_word not in SAFE_TECHNICAL_TERMS
        ):
            score += 3
            reasons.append(
                f"attached_unsupported_latin:{attached_word}"
            )

    return score, reasons


# ============================================================================
# Pair Cleaning
# ============================================================================

def is_valid_sentence_pair(
    src_text: str,
    tgt_text: str,
    tgt_lang: str,
) -> tuple[bool, str, str, list[str]]:

    src = src_text.strip()
    tgt = tgt_text.strip()

    reasons = []

    # ------------------------------------------------------------------
    # 1. Empty
    # ------------------------------------------------------------------

    if not src or not tgt:
        return False, "", "", ["empty"]


    # ------------------------------------------------------------------
    # 2. Strip KDE metadata
    # ------------------------------------------------------------------

    tgt, metadata_reasons = remove_attached_kde_metadata(tgt)
    reasons.extend(metadata_reasons)

    tgt, at_metadata_reasons = remove_kde_at_metadata(tgt)
    reasons.extend(at_metadata_reasons)

    if not tgt:
        return False, "", "", reasons + ["empty_after_metadata_cleaning"]


    # ------------------------------------------------------------------
    # 3. Developer comment noise
    # ------------------------------------------------------------------

    for pattern in COMMENT_NOISE_PATTERNS:

        if pattern.search(tgt):

            return (
                False,
                "",
                "",
                reasons + ["developer_comment_noise"]
            )


    # ------------------------------------------------------------------
    # 4. Empty after cleaning
    # ------------------------------------------------------------------

    if not src or not tgt:
        return False, "", "", reasons + ["empty_after_cleaning"]


    # ------------------------------------------------------------------
    # 5. Identical source-target
    # ------------------------------------------------------------------

    if src.lower() == tgt.lower():

        return (
            False,
            "",
            "",
            reasons + ["identical_source_target"]
        )


    # ------------------------------------------------------------------
    # 6. Target script density
    # ------------------------------------------------------------------

    if tgt_lang not in LATIN_TARGETS:

        script_ratio = calculate_script_ratio(
            tgt,
            tgt_lang
        )

        # Conservative threshold.
        #
        # We intentionally keep this at 50%, because legitimate software
        # translations can contain Latin technical terms.
        if script_ratio < 0.50:

            return (
                False,
                "",
                "",
                reasons + [
                    f"low_target_script_ratio:{script_ratio:.3f}"
                ]
            )


    # ------------------------------------------------------------------
    # 7. Hex escapes / malformed formatting / DBus URLs
    # ------------------------------------------------------------------

    combined = f"{src} {tgt}"

    if HEX_ESCAPE_PATTERN.search(combined):

        return (
            False,
            "",
            "",
            reasons + ["hex_escape"]
        )

    if FORMAT_SPECIFIER_PATTERN.search(combined):

        # IMPORTANT:
        #
        # Format specifiers can actually be legitimate in localization.
        # Therefore only reject malformed/obviously noisy patterns.
        #
        # We do not blindly reject every '%' placeholder.
        malformed = re.search(
            r"%\s+[a-zA-Z]+|%\s+\*[a-zA-Z]+",
            combined
        )

        if malformed:

            return (
                False,
                "",
                "",
                reasons + ["malformed_format_specifier"]
            )

    if DBUS_URL_PATTERN.search(combined):

        # URLs and DBus identifiers are sometimes legitimate in software
        # strings. We therefore don't reject every URL.
        #
        # Only reject obvious standalone metadata-like @ identifiers.
        if re.search(
            r"^\s*@[\w.-]+\s*$",
            tgt
        ):
            return (
                False,
                "",
                "",
                reasons + ["standalone_metadata_identifier"]
            )


    # ------------------------------------------------------------------
    # 8. Alphabetic density
    # ------------------------------------------------------------------

    src_alpha = (
        sum(c.isalpha() for c in src)
        / max(len(src), 1)
    )

    tgt_alpha = (
        sum(c.isalpha() for c in tgt)
        / max(len(tgt), 1)
    )

    if src_alpha < 0.40:

        return (
            False,
            "",
            "",
            reasons + ["low_source_alpha_density"]
        )

    if tgt_alpha < 0.40:

        return (
            False,
            "",
            "",
            reasons + ["low_target_alpha_density"]
        )


    # ------------------------------------------------------------------
    # 9. Source-aware Latin / English noise
    # ------------------------------------------------------------------

    noise_score, noise_reasons = source_aware_noise_score(
        src,
        tgt
    )

    reasons.extend(noise_reasons)

    # Conservative threshold.
    #
    # We intentionally require multiple signals before rejecting.
    #
    # This prevents legitimate:
    #   KDE
    #   PDF
    #   ASCII
    #   Qt
    #   C++
    #   technical terminology
    #
    # from being removed simply because it is Latin.
    if noise_score >= 4:

        return (
            False,
            "",
            "",
            reasons + [
                f"source_aware_noise_score:{noise_score}"
            ]
        )


    # ------------------------------------------------------------------
    # 10. Length ratio
    # ------------------------------------------------------------------

    if tgt_lang == "ja":

        src_len = len(src.split())
        tgt_len = len(tgt.replace(" ", ""))

        if src_len == 0 or tgt_len == 0:

            return (
                False,
                "",
                "",
                reasons + ["invalid_japanese_length"]
            )

        # Character-per-word ratio.
        ratio = tgt_len / src_len

        if ratio > 15.0 or ratio < 0.20:

            return (
                False,
                "",
                "",
                reasons + [
                    f"japanese_length_ratio:{ratio:.3f}"
                ]
            )

    else:

        src_words = len(src.split())
        tgt_words = len(tgt.split())

        if src_words == 0 or tgt_words == 0:

            return (
                False,
                "",
                "",
                reasons + ["invalid_word_length"]
            )

        ratio = src_words / tgt_words

        if ratio < 0.25 or ratio > 4.0:

            return (
                False,
                "",
                "",
                reasons + [
                    f"word_length_ratio:{ratio:.3f}"
                ]
            )


    return True, src, tgt, reasons


# ============================================================================
# Indic Normalization
# ============================================================================

def normalize_indic_text(
    text: str,
    lang_code: str,
    normalizer
) -> str:

    if not text.strip():
        return ""

    if normalizer:
        text = normalizer.normalize(text)

    return text.strip()


# ============================================================================
# FastText Model
# ============================================================================

def ensure_fasttext_model(model_path: Path):

    if not model_path.exists():

        logging.info(
            f"Downloading FastText LID model to {model_path}..."
        )

        url = (
            "https://dl.fbaipublicfiles.com/"
            "fasttext/supervised-models/lid.176.bin"
        )

        urllib.request.urlretrieve(
            url,
            model_path
        )

        logging.info("FastText download complete.")


# ============================================================================
# Preprocessing
# ============================================================================

def preprocess_corpus(
    src_file: Path,
    tgt_file: Path,
    prep_src_out: Path,
    prep_tgt_out: Path,
    reject_file: Path,
    src_lang: str,
    tgt_lang: str,
) -> tuple[int, int]:

    indic_normalizer = None

    if tgt_lang in INDIC_LANGUAGES:

        factory = IndicNormalizerFactory()

        indic_normalizer = factory.get_normalizer(
            tgt_lang
        )


    initial_count = 0
    retained_count = 0
    rejected_count = 0


    with (
        open(src_file, "r", encoding="utf-8") as f_src,
        open(tgt_file, "r", encoding="utf-8") as f_tgt,
        open(prep_src_out, "w", encoding="utf-8") as f_src_out,
        open(prep_tgt_out, "w", encoding="utf-8") as f_tgt_out,
        open(
            reject_file,
            "w",
            encoding="utf-8",
            newline=""
        ) as f_reject,
    ):

        reject_writer = csv.writer(
            f_reject,
            delimiter="\t"
        )

        reject_writer.writerow([
            "line_number",
            "source",
            "target",
            "reasons",
        ])


        for line_number, (src_line, tgt_line) in enumerate(
            zip(f_src, f_tgt),
            start=1
        ):

            initial_count += 1

            (
                is_valid,
                src_str,
                tgt_str,
                reasons,
            ) = is_valid_sentence_pair(
                src_line,
                tgt_line,
                tgt_lang
            )


            if not is_valid:

                rejected_count += 1

                reject_writer.writerow([
                    line_number,
                    src_line.strip(),
                    tgt_line.strip(),
                    "|".join(reasons),
                ])

                continue


            # Indic normalization
            tgt_str = normalize_indic_text(
                tgt_str,
                tgt_lang,
                indic_normalizer
            )


            if not src_str or not tgt_str:

                rejected_count += 1

                reject_writer.writerow([
                    line_number,
                    src_line.strip(),
                    tgt_line.strip(),
                    "empty_after_normalization",
                ])

                continue


            f_src_out.write(
                src_str + "\n"
            )

            f_tgt_out.write(
                tgt_str + "\n"
            )

            retained_count += 1


    logging.info(
        f"Preprocessing: "
        f"raw={initial_count}, "
        f"retained={retained_count}, "
        f"rejected={rejected_count}"
    )

    logging.info(
        f"Rejected pairs saved to: {reject_file}"
    )

    return initial_count, retained_count


# ============================================================================
# OpusFilter
# ============================================================================

def generate_and_run_opusfilter(
    base_dir: str = "./datasets",
    fasttext_model_path: str = "./lid.176.bin"
):

    datasets_dir = Path(
        base_dir
    ).resolve()

    ft_path = Path(
        fasttext_model_path
    ).resolve()


    ensure_fasttext_model(
        ft_path
    )


    if not datasets_dir.exists():

        logging.error(
            f"Dataset directory does not exist: "
            f"{datasets_dir}"
        )

        return


    pair_dirs = [
        d
        for d in datasets_dir.iterdir()
        if d.is_dir() and "-" in d.name
    ]


    if not pair_dirs:

        logging.warning(
            f"No language pair directories found in "
            f"{datasets_dir}"
        )

        return


    logging.info(
        f"Found {len(pair_dirs)} language pair directories."
    )


    for pair_dir in sorted(pair_dirs):

        folder_name = pair_dir.name

        try:
            src_lang, tgt_lang = folder_name.split(
                "-",
                1
            )
        except ValueError:

            logging.warning(
                f"Skipping invalid directory: "
                f"{folder_name}"
            )

            continue


        src_file = (
            pair_dir
            / f"KDE4.{folder_name}.{src_lang}"
        )

        tgt_file = (
            pair_dir
            / f"KDE4.{folder_name}.{tgt_lang}"
        )


        if not src_file.exists() or not tgt_file.exists():

            logging.warning(
                f"Skipping {folder_name}: "
                f"missing source or target file."
            )

            continue


        logging.info(
            f"=================================================="
        )

        logging.info(
            f"Processing Pair: {folder_name}"
        )

        logging.info(
            f"=================================================="
        )


        # --------------------------------------------------------------
        # Intermediate files
        # --------------------------------------------------------------

        prep_src = (
            pair_dir
            / f"prep.{src_lang}"
        )

        prep_tgt = (
            pair_dir
            / f"prep.{tgt_lang}"
        )

        reject_file = (
            pair_dir
            / f"rejected.{tgt_lang}.tsv"
        )

        dedup_src = (
            pair_dir
            / f"dedup.{src_lang}"
        )

        dedup_tgt = (
            pair_dir
            / f"dedup.{tgt_lang}"
        )

        clean_src = (
            pair_dir
            / f"clean.{src_lang}"
        )

        clean_tgt = (
            pair_dir
            / f"clean.{tgt_lang}"
        )


        # --------------------------------------------------------------
        # Stage 1: Source-aware preprocessing
        # --------------------------------------------------------------

        raw_count, prep_count = preprocess_corpus(
            src_file,
            tgt_file,
            prep_src,
            prep_tgt,
            reject_file,
            src_lang,
            tgt_lang,
        )


        logging.info(
            f"[{folder_name}] "
            f"Raw Lines: {raw_count} | "
            f"Post Source-Aware Cleaning: {prep_count}"
        )


        # --------------------------------------------------------------
        # Stage 2: OpusFilter configuration
        # --------------------------------------------------------------

        config = {

            "common_dir": str(
                pair_dir
            ),

            "steps": [

                # ------------------------------------------------------
                # Remove exact duplicate pairs
                # ------------------------------------------------------

                {
                    "type": "remove_duplicates",

                    "parameters": {

                        "inputs": [
                            str(prep_src),
                            str(prep_tgt),
                        ],

                        "outputs": [
                            str(dedup_src),
                            str(dedup_tgt),
                        ],
                    },
                },


                # ------------------------------------------------------
                # Quality filtering
                # ------------------------------------------------------

                {
                    "type": "filter",

                    "parameters": {

                        "inputs": [
                            str(dedup_src),
                            str(dedup_tgt),
                        ],

                        "outputs": [
                            str(clean_src),
                            str(clean_tgt),
                        ],

                        "filters": [

                            # Word length
                            {
                                "LengthFilter": {
                                    "unit": "word",
                                    "min_length": 1,
                                    "max_length": 100,
                                }
                            },


                            # Character length
                            {
                                "LengthFilter": {
                                    "unit": "character",
                                    "min_length": 3,
                                    "max_length": 500,
                                }
                            },


                            # Character length ratio
                            {
                                "LengthRatioFilter": {
                                    "unit": "character",
                                    "threshold": 3.0,
                                }
                            },


                            # Near-identical source-target strings
                            {
                                "LongestCommonSubstringFilter": {
                                    "threshold": 0.85
                                }
                            },


                            # FastText language identification
                            {
                                "FastTextFilter": {

                                    "languages": [
                                        src_lang,
                                        tgt_lang,
                                    ],

                                    "model_path": str(
                                        ft_path
                                    ),

                                    "thresholds": [
                                        0.25,
                                        0.25,
                                    ],
                                }
                            },
                        ],
                    },
                },
            ],
        }


        # --------------------------------------------------------------
        # Write temporary YAML
        # --------------------------------------------------------------

        temp_yaml = (
            pair_dir
            / "pipeline_config.yaml"
        )


        with open(
            temp_yaml,
            "w",
            encoding="utf-8"
        ) as f:

            yaml.safe_dump(
                config,
                f,
                sort_keys=False
            )


        # --------------------------------------------------------------
        # Run OpusFilter
        # --------------------------------------------------------------

        try:

            subprocess.run(
                [
                    "opusfilter",
                    str(temp_yaml)
                ],
                check=True
            )


            if clean_src.exists():

                with open(
                    clean_src,
                    "r",
                    encoding="utf-8"
                ) as f_final:

                    final_count = sum(
                        1 for _ in f_final
                    )

            else:

                final_count = 0


            logging.info(
                f"[{folder_name}] "
                f"Final Clean Corpus: "
                f"{final_count} lines"
            )

            logging.info(
                f"Saved:"
            )

            logging.info(
                f"  {clean_src}"
            )

            logging.info(
                f"  {clean_tgt}"
            )

            logging.info(
                f"  Rejections:"
            )

            logging.info(
                f"  {reject_file}"
            )


        except subprocess.CalledProcessError as e:

            logging.error(
                f"OpusFilter failed for "
                f"{folder_name}: {e}"
            )


        finally:

            # Remove temporary/intermediate files.
            #
            # IMPORTANT:
            # rejected.<lang>.tsv is intentionally NOT deleted.
            # It is useful for inspecting what the custom cleaner removed.

            temporary_files = [
                temp_yaml,
                prep_src,
                prep_tgt,
                dedup_src,
                dedup_tgt,
            ]

            for temp_file in temporary_files:

                if temp_file.exists():

                    try:
                        temp_file.unlink()
                    except OSError as e:

                        logging.warning(
                            f"Could not remove "
                            f"{temp_file}: {e}"
                        )


# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":

    generate_and_run_opusfilter()
