import os
from pathlib import Path
from tqdm import tqdm
from transformers import pipeline

# Map your 12 target languages to NLLB-200 FLORES codes
LANGUAGE_CODES = {
    # Indian Languages (6)
    "hi": "hin_Deva",
    "bn": "ben_Beng",
    "ta": "tam_Taml",
    "te": "tel_Telu",
    "mr": "mar_Deva",
    "pa": "pan_Guru",
    
    # Foreign Languages (6)
    "es": "spa_Latn",
    "fr": "fra_Latn",
    "de": "deu_Latn",
    "ja": "jpn_Jpan",
    "zh-CN": "zho_Hans",
    "ar": "arb_Arab"
}

def translate_corpus_nllb(
    input_file: str = "../localized_translations/en/evaluation_source_10k.en",
    output_dir: str = "../localized_translations",
    batch_size: int = 32
):
    input_path = Path(input_file)
    if not input_path.exists():
        raise FileNotFoundError(f"Source file not found at {input_path}.")

    with open(input_path, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    print(f"Loaded {len(lines)} strings. Loading NLLB-200 model...")

    # Load NLLB-200 distilled model once for all languages
    translator = pipeline(
        "translation",
        model="facebook/nllb-200-distilled-600M",
        src_lang="eng_Latn",
        device=-1  # Use device=0 if you have Apple Silicon MPS or GPU
    )

    for lang, tgt_code in LANGUAGE_CODES.items():
        lang_dir = Path(output_dir) / lang
        lang_dir.mkdir(parents=True, exist_ok=True)
        output_file = lang_dir / f"evaluation_source_10k.{lang}"

        # Safe Checkpointing
        translated_lines = []
        if output_file.exists():
            with open(output_file, "r", encoding="utf-8") as f:
                translated_lines = [line.strip() for line in f]
            if len(translated_lines) == len(lines):
                print(f"[{lang}] Already fully translated. Skipping.")
                continue

        print(f"\nTranslating corpus to [{lang}] using code: {tgt_code}")
        start_idx = len(translated_lines)
        
        with open(output_file, "a", encoding="utf-8") as out_f:
            for i in tqdm(range(start_idx, len(lines), batch_size), desc=f"Translating ({lang})"):
                batch = lines[i:i + batch_size]
                try:
                    results = translator(
                        batch, 
                        tgt_lang=tgt_code, 
                        max_length=512,
                        batch_size=len(batch)
                    )
                    for res in results:
                        text = res["translation_text"].replace("\n", " ")
                        out_f.write(text + "\n")
                    out_f.flush()
                except Exception as e:
                    print(f"\nError at index {i} for {lang}: {e}. Writing fallbacks...")
                    for text in batch:
                        out_f.write(text + "\n")
                    out_f.flush()

        print(f"Completed {lang} -> Saved to {output_file}")

if __name__ == "__main__":
    translate_corpus_nllb()