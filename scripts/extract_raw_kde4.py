import json
from pathlib import Path

def extract_all_language_pairs(base_dir: str = "../datasets"):
    """
    Iterates through all language pair subdirectories in `datasets/`, 
    locates source/target KDE4 files, and generates a raw JSONL for each pair.
    """
    datasets_dir = Path(base_dir).resolve()

    if not datasets_dir.exists():
        print(f"[X] Datasets directory not found at: {datasets_dir}")
        return

    # Find all subdirectories in datasets/ (e.g., en-fr, en-it, etc.)
    pair_dirs = [d for d in datasets_dir.iterdir() if d.is_dir()]

    if not pair_dirs:
        print("[!] No subdirectories found inside 'datasets/'.")
        return

    print(f"Found {len(pair_dirs)} language pair folders in '{datasets_dir.name}'\n")

    for pair_dir in sorted(pair_dirs):
        folder_name = pair_dir.name  # e.g., 'en-fr'
        
        # Expect language pair format like "en-fr" or "en-it"
        if "-" not in folder_name:
            print(f"[-] Skipping '{folder_name}' (directory name must follow 'src-tgt' format)")
            continue

        src_lang, tgt_lang = folder_name.split("-", 1)

        # Look for standard OPUS naming: KDE4.en-fr.en and KDE4.en-fr.fr
        src_file = pair_dir / f"KDE4.{folder_name}.{src_lang}"
        tgt_file = pair_dir / f"KDE4.{folder_name}.{tgt_lang}"

        # 1. Check if files exist
        if not src_file.exists() or not tgt_file.exists():
            print(f"[!] Skipping empty or incomplete folder: '{folder_name}'")
            continue

        # 2. Output file path inside the pair folder: datasets/en-fr/kde4_raw_en-fr.jsonl
        output_jsonl_path = pair_dir / f"kde4_raw_{folder_name}.jsonl"

        print(f"--- Extracting [{folder_name}] ---")

        count = 0
        with open(src_file, 'r', encoding='utf-8') as f_src, \
             open(tgt_file, 'r', encoding='utf-8') as f_tgt, \
             open(output_jsonl_path, 'w', encoding='utf-8') as f_raw:

            for src_line, tgt_line in zip(f_src, f_tgt):
                count += 1
                entry = {
                    "id": f"{folder_name}-{count}",
                    "src_lang": src_lang,
                    "tgt_lang": tgt_lang,
                    "src": src_line.strip(),
                    "ref": tgt_line.strip()
                }
                f_raw.write(json.dumps(entry, ensure_ascii=False) + "\n")

        print(f"[✓] Extracted {count} pairs -> {output_jsonl_path.name}\n")


if __name__ == "__main__":
    # Execute from inside the scripts/ folder
    extract_all_language_pairs()