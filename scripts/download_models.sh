#!/usr/bin/env bash
# Fetch the model files into ./models and check every sha256.
#   bash scripts/download_models.sh                 # merged v5 Q4_K_M + mmproj + diff LoRA + SAM 2.1 tiny (~6.2 GB)
#   bash scripts/download_models.sh --from-dir DIR  # copy from a local folder instead of downloading
# Our files come from the private Hugging Face repo below (needs membership of the Sgp26-winners organisation): log in
# first with `hf auth login` (or export HF_TOKEN). The SAM checkpoint comes from Meta's official URL.
set -euo pipefail
cd "$(dirname "$0")/.."
REPO=${HF_REPO:-Sgp26-winners/weed-vlm-qwen3vl4b}   # private model repo; v2 files sit next to v1's
SAM_URL=https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_tiny.pt
FILES=(weed_vlm_v2-Q4_K_M.gguf weed_vlm_v2-mmproj-F16.gguf weed_vlm_v5_to_pilot_diff-lora.gguf
       sam2.1_hiera_tiny.pt)   # 2.1.0/2.2.0 used qwen3vl8b-nf4base-Q4_K_M.gguf + 2 LoRAs instead (CropAndWeed regression)
FROM=""
while [[ $# -gt 0 ]]; do
  case $1 in
    --from-dir) FROM=$2; shift 2 ;;
    *) echo "unknown option $1"; exit 2 ;;
  esac
done
mkdir -p models

check(){ local f=$1 want; want=$(grep "  $f\$" scripts/models.sha256 | cut -d' ' -f1)
  [[ -f "models/$f" ]] && [[ "$(sha256sum "models/$f" | cut -d' ' -f1)" == "$want" ]]; }

for f in "${FILES[@]}"; do
  if check "$f"; then echo "ok    $f (already present)"; continue; fi
  if [[ -n "$FROM" ]]; then cp "$FROM/$f" "models/$f.part"
  elif [[ "$f" == sam2.1_hiera_tiny.pt ]]; then curl -fL --retry 3 -o "models/$f.part" "$SAM_URL"
  elif command -v hf >/dev/null; then hf download "$REPO" "$f" --local-dir models/.hf >/dev/null && mv "models/.hf/$f" "models/$f.part"
  else curl -fL --retry 3 -H "Authorization: Bearer ${HF_TOKEN:?install hf CLI or export HF_TOKEN}" \
         -o "models/$f.part" "https://huggingface.co/$REPO/resolve/main/$f"
  fi
  mv "models/$f.part" "models/$f"
  if check "$f"; then echo "ok    $f"; else echo "BAD   $f: sha256 differs, deleted"; rm -f "models/$f"; exit 1; fi
done
rm -rf models/.hf
echo "All model files present and verified in ./models"
