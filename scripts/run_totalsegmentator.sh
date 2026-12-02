#!/usr/bin/env bash
# TotalSegmentator on one CT, exactly as run for the study:
#   task `total` (default), multilabel output (--ml), no fine-tuning, no post-processing.
#
# Usage:  bash scripts/run_totalsegmentator.sh <ct.nii.gz> <out_seg.nii.gz> [device]
#   device  gpu:0 (default) | gpu:N | cpu
#   TS_BIN  path to the TotalSegmentator executable (default: TotalSegmentator on PATH)
#
# Labels consumed downstream: 52 aorta, 54 brachiocephalic trunk, 56 left subclavian artery,
# 58 left common carotid artery.
set -euo pipefail

CT=${1:?"usage: $0 <ct.nii.gz> <out_seg.nii.gz> [device]"}
OUT=${2:?"usage: $0 <ct.nii.gz> <out_seg.nii.gz> [device]"}
DEVICE=${3:-gpu:0}
TS_BIN=${TS_BIN:-TotalSegmentator}

mkdir -p "$(dirname "$OUT")"
"$TS_BIN" -i "$CT" -o "$OUT" --ml --device "$DEVICE"
