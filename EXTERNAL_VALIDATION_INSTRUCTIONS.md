# Required external research validations — precise scope

Two scientific tasks remain **unverified** until external dependencies and upstream reference results exist:

1. **Original CAFARA**: the public GitHub repository currently lists `build_lookup_ad_bbpssw.py`, but does not list its imported `ad_bbpssw_model.py` or the request-sweep default `AD_BBPSSW_lookup_F080_F100.csv`. These must be obtained from the authors, together with the exact figures' input settings and original seed/run configurations. Once available, execute the original unmodified `CAFARA_number_of_requests_sweep_with_contention.py`, save the original CSV results and compare numerical figure values. The supplied lookup gate tests only a narrower M>=1 Bell-diagonal identity — not whole-paper reproduction.
2. **Independent SeQUeNCe**: install its official `sequence` package on Python 3.12+, run `python src/sequence_event_crosscheck.py --out validation/sequence_event_crosscheck.json` to cross-validate the SeQUeNCe event kernel, then port the complete stochastic generation, finite memory occupancy, BBPSSW and swapping to SeQUeNCe protocols. A successful timeline check alone is NOT full independent quantum-network validation.

To set up in a network-enabled environment, run `bash scripts/install_external_dependencies.sh`. For a strict validation attempt run:

```bash
bash run_all.sh --require-external \
 --upstream external/CAFARA_FARA_FINAL_MAJOR-REVISION \
 --lookup /path/to/AUTHORS_ORIGINAL_AD_BBPSSW_lookup_F080_F100.csv
```

**The strict command deliberately fails until actual full original-paper reproduction AND full SeQUeNCe network/physical protocol parity have passed.** It never treats a successful local simulation rerun as an external validation.

Do not put reconstructions, synthetic tables or invented original figure values inside the original authors' source/data directories.

## Exact upstream execution helper

When the original authors' lookup and repository have been obtained, run:

```bash
python src/run_original_cafara.py --upstream external/CAFARA_FARA_FINAL_MAJOR-REVISION --lookup /path/to/authors_lookup.csv --out validation/original_cafara_smoke
python src/run_original_cafara.py --upstream external/CAFARA_FARA_FINAL_MAJOR-REVISION --lookup /path/to/authors_lookup.csv --out validation/original_cafara_full --full
```

The first command exercises **the authors' actual** `run_cafara_main` with 10 requests and two replicates. The second executes the original paper's default request sweep; both preserve provenance (original code/data SHA-256). Neither establishes figure-level paper replication without comparing the exported numeric results against the actual published figure values. The original lookup builder may also require the authors' currently unlisted `ad_bbpssw_model.py`, but the sweep requires the finished lookup, not that builder module.
