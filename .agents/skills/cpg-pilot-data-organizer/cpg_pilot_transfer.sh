#!/bin/bash
# Build the full cpg0041-pccma deposit (images, illum, profiles, metadata, load_data CSVs)
# in the local mirror, then validate it. Every step is rerun-safe.
#
#   ./cpg_pilot_transfer.sh             # dry run: print the plan, change nothing
#   ./cpg_pilot_transfer.sh --execute   # build (hardlinks, so no extra disk use)
#
# Override with env vars: TARGET (mirror root), ROUNDS (e.g. ROUNDS="3 4").
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(git -C "$SKILL_DIR" rev-parse --show-toplevel)"
SCRIPTS="$SKILL_DIR/scripts"
TARGET="${TARGET:-/media/18tbdrive/cpg_pilot_transfer}"
ROUNDS="${ROUNDS:-1 2 3 4}"
PROFILES="$REPO/3.preprocessing_features/data"

EXECUTE=()
[[ "${1:-}" == "--execute" ]] && EXECUTE=(--execute)
LINK=("${EXECUTE[@]}")
[[ ${#EXECUTE[@]} -gt 0 ]] && LINK+=(--hardlink)

for r in $ROUNDS; do
    MANIFEST="$SKILL_DIR/assets/manifest_round${r}.yaml"
    DATA="Round_${r}_data"
    echo "=== Round $r ==="

    python3 "$SCRIPTS/reorganize.py" "$MANIFEST" --target "$TARGET" "${LINK[@]}"

    python3 "$SCRIPTS/relocate_illum_and_profiles.py" "$MANIFEST" --target "$TARGET" \
        --illum-dir "$REPO/1.illumination_correction/illum_directory/$DATA" \
        --profile-dir "$PROFILES/bulk_profiles/$DATA" \
        --profile-dir "$PROFILES/converted_profiles/$DATA" \
        --profile-dir "$PROFILES/cleaned_profiles/$DATA" \
        --profile-dir "$PROFILES/single_cell_profiles/$DATA" \
        "${LINK[@]}"

    python3 "$SCRIPTS/relocate_metadata.py" "$MANIFEST" --target "$TARGET" \
        --platemap-dir "$REPO/0.download_data/metadata/platemaps" "${EXECUTE[@]}"

    if [[ ${#EXECUTE[@]} -gt 0 ]]; then
        python3 "$SCRIPTS/build_load_data_csvs.py" "$MANIFEST" --target "$TARGET" \
            --loaddata-dir "$REPO/1.illumination_correction/loaddata_csvs/$DATA"

        MAP_FLAGS=(--mapping-out "$SKILL_DIR/scratch/measurement_cell_line_map.csv")
        [[ "$r" != "${ROUNDS%% *}" ]] && MAP_FLAGS+=(--mapping-append)
        python3 "$SCRIPTS/generate_full_load_data_csv.py" "$MANIFEST" --target "$TARGET" \
            --channel-config "$REPO/1.illumination_correction/config_files/config.yml" "${MAP_FLAGS[@]}"
    fi
done

if [[ ${#EXECUTE[@]} -gt 0 ]]; then
    python3 "$SCRIPTS/validate_structure.py" "$TARGET/cpg0041-pccma"
else
    echo "Dry run complete. load_data CSVs are only written with --execute."
fi
