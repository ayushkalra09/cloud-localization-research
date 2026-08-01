from pathlib import Path
import subprocess
import yaml

def generate_and_run_opusfilter(base_dir: str = "./datasets"):
    # Resolve absolute path to datasets directory
    datasets_dir = Path(base_dir).resolve()

    # Find all subdirectories with language pair syntax (e.g., 'en-es', 'en-hi')
    pair_dirs = [d for d in datasets_dir.iterdir() if d.is_dir() and "-" in d.name]

    if not pair_dirs:
        print(f"[!] No language pair subdirectories found in {datasets_dir}")
        return

    print(f"Found {len(pair_dirs)} language pair folders: {[d.name for d in pair_dirs]}\n")

    for pair_dir in sorted(pair_dirs):
        folder_name = pair_dir.name  # e.g., 'en-es'
        src_lang, tgt_lang = folder_name.split("-", 1)

        # File names inside datasets/en-es/
        src_file = pair_dir / f"KDE4.{folder_name}.{src_lang}"
        tgt_file = pair_dir / f"KDE4.{folder_name}.{tgt_lang}"

        if not src_file.exists() or not tgt_file.exists():
            print(f"[!] Skipping '{folder_name}' - Missing source or target files.")
            continue

        dedup_src = pair_dir / f"dedup.{src_lang}"
        dedup_tgt = pair_dir / f"dedup.{tgt_lang}"

        clean_src = pair_dir / f"clean.{src_lang}"
        clean_tgt = pair_dir / f"clean.{tgt_lang}"

        # OpusFilter configuration
        config = {
            "common_dir": str(pair_dir),
            "steps": [
                # Step 1: Remove exact duplicate sentence pairs
                {
                    "type": "remove_duplicates",
                    "parameters": {
                        "inputs": [str(src_file), str(tgt_file)],
                        "outputs": [str(dedup_src), str(dedup_tgt)]
                    }
                },
                # Step 2: Quality & Language Filtering
                {
                    "type": "filter",
                    "parameters": {
                        "inputs": [str(dedup_src), str(dedup_tgt)],
                        "outputs": [str(clean_src), str(clean_tgt)],
                        "filters": [
                            # Drop extreme length sentences
                            {"LengthFilter": {"unit": "word", "min_length": 1, "max_length": 100}},
                            # Drop pairs where one side is >3.5x longer than the other
                            {"LengthRatioFilter": {"unit": "character", "threshold": 3.5}},
                            # Remove near-identical / untranslated source-target pairs
                            {"LongestCommonSubstringFilter": {"threshold": 0.9}},
                            # Language Identification Check (pycld2 under the hood; this
                            # opusfilter version calls the method key 'cld2', not 'pycld2')
                            {
                                "LanguageIDFilter": {
                                    "languages": [src_lang, tgt_lang],
                                    "id_method": "cld2",
                                    "thresholds": [0.7, 0.7]
                                }
                            }
                        ]
                    }
                }
            ]
        }

        # Write dynamic temporary YAML configuration
        temp_yaml = pair_dir / "temp_filter.yaml"
        with open(temp_yaml, "w", encoding="utf-8") as f:
            yaml.dump(config, f)

        print(f"=== Processing [{folder_name}] with OpusFilter ===")

        try:
            subprocess.run(["opusfilter", str(temp_yaml)], check=True)
            print(f"[✓] Completed {folder_name} -> Saved clean files\n")
        except subprocess.CalledProcessError as e:
            print(f"[X] Failed to process {folder_name}: {e}\n")
        finally:
            # Clean up temporary intermediary files
            if temp_yaml.exists():
                temp_yaml.unlink()
            if dedup_src.exists():
                dedup_src.unlink()
            if dedup_tgt.exists():
                dedup_tgt.unlink()


if __name__ == "__main__":
    generate_and_run_opusfilter()