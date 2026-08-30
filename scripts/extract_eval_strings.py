import os
import random
from pathlib import Path

def extract_english_subset(
    base_dir: str = "../datasets",
    target_pair: str = "en-nl",
    source_filename: str = "clean.en",
    output_dir: str = "../localized_translations",
    output_filename: str = "evaluation_source_10k.en",
    num_strings: int = 10000,
    seed: int = 42
):
    """
    Extracts a randomized, deduplicated subset of English strings from a specified 
    OPUS language pair directory and saves it inside a structured folder layout 
    ready for multi-language translations.
    """
    file_path = os.path.join(base_dir, target_pair, source_filename)
    
    if not os.path.exists(file_path):
        alt_path = os.path.join(".", target_pair, source_filename)
        if os.path.exists(alt_path):
            file_path = alt_path
        else:
            raise FileNotFoundError(f"Could not locate {source_filename} for {target_pair} at {file_path} or {alt_path}.")

    print(f"Reading strings from: {file_path}")
    
    seen = set()
    unique_lines = []
    
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if stripped and len(stripped) < 300 and stripped not in seen:
                seen.add(stripped)
                unique_lines.append(stripped)

    print(f"Total unique clean English lines available: {len(unique_lines)}")

    if len(unique_lines) < num_strings:
        print(f"Warning: Requested {num_strings} strings, but only {len(unique_lines)} unique strings are available. Using all available.")
        selected_strings = unique_lines
    else:
        random.seed(seed)
        selected_strings = random.sample(unique_lines, num_strings)

    random.shuffle(selected_strings)

    # Set up the structured directory hierarchy (e.g., localized_translations/en/)
    base_path = Path(output_dir)
    source_lang_dir = base_path / "en"
    source_lang_dir.mkdir(parents=True, exist_ok=True)

    output_path = source_lang_dir / output_filename
    with open(output_path, "w", encoding="utf-8") as f:
        for s in selected_strings:
            f.write(s + "\n")

    print(f"Successfully exported {len(selected_strings)} master English strings to: {output_path}")

if __name__ == "__main__":
    extract_english_subset()