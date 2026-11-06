#!/usr/bin/env bash
# Requires a network-connected user environment.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/external"
if ! test -d "$ROOT/external/CAFARA_FARA_FINAL_MAJOR-REVISION/.git"; then
    git clone https://github.com/hlltnc/CAFARA_FARA_FINAL_MAJOR-REVISION.git "$ROOT/external/CAFARA_FARA_FINAL_MAJOR-REVISION"
fi
"${PYTHON:-python}" -m pip install -r "$ROOT/requirements.txt"
"${PYTHON:-python}" -m pip install 'sequence'
printf '\nNOTE: Authors original lookup CSV and ad_bbpssw_model.py are NOT included in public repository listing. Do not fabricate these.\n'
