# Validation gates and scientific scope

| Gate | Result | Evidence / what remains |
|---|---|---|
| Matched EGR objective | **Implemented and tested** | `Static-EGR` and `Memory-EGR` use the same first-feasible-M/maximum predicted EGR selection. |
| Matched goodput objective | **Implemented and tested** | `Static-goodput` and `Memory-goodput` use the same expected compliant-delivery/time score, changing only the waiting-age information. |
| Stochastic operation failures | **Implemented** | Independent geometric generation, recursive BBPSSW failure/regeneration, and probabilistic swapping. Not all hardware error mechanisms. |
| Cross-request resource contention | **Implemented, simplified** | One serialized edge-generation channel and bounded future job reservation per edge, no full quantum memory-slot occupancy. |
| Physics consistency | **PASS for tested algebra** | 80 random density-matrix phase-channel & corrected two-link swapping checks, errors below 2e−16. Independent algebra, not a network simulator. |
| No-decoherence control | **PASS** | For each matched pair, 800/800 request outcomes identical at T2 = infinity. |
| Accounting & inference | **PASS** | 16,000 raw records, 200 per-seed rows, 200 mean/CIs and 20 paired contrasts independently recomputed. |
| Exact authors' published CAFARA code/results | **BLOCKED** | Needs cloned upstream sources, original lookup and matching original random experiments. Nothing in this package claims figure-level reproduction of the article. |
| Full independent SeQUeNCe simulation | **NOT EXECUTED** | Package absent. Port the defined assumptions into SeQUeNCe to validate generation/waiting/swap chronologies, then compare outputs. |

## Original paper alignment

The original CAFARA paper uses one-sided amplitude damping, Werner twirling, BBPSSW purification, fidelity/REC joint feasibility, and minimum feasible M followed by entanglement generation rate path selection. The public GitHub repository contains an upstream `build_lookup_ad_bbpssw.py` script and `select_minimum_feasible_M_from_lookup.py` but its referenced `AD_BBPSSW_lookup_F080_F100.csv` data were not available locally here. See original linked repository; the downloaded authors' lookup can be tested with:

```bash
python src/upstream_cafara_gate.py --upstream /path/to/CAFARA_FARA_FINAL_MAJOR-REVISION --lookup /path/to/AD_BBPSSW_lookup_F080_F100.csv
```

The gate validates only M≥1 Werner-twirled lookup rows against an independently computed ideal Bell-diagonal swapping/REC formula; it is **not** a reproduction of the article's routing figures. For exact replication, first run the authors' published `CAFARA_number_of_requests_sweep_with_contention.py` under matched dependencies and obtain its underlying seed/configuration data, then check its figure values before making extensions.

## Deliberately excluded extra weaknesses

No reinforcement learning, no controller delay, no extra depolarizing noise, no quantum error correction, no distributed controller architecture. These would make attribution of waiting-memory effects ambiguous.

## Remaining engineering/scientific challenges

1. Replace all surrogate/link-generation physics with the authors' original zero-wait density-matrix lookup and verify match *including M=0 and actual metric definitions*. Do not force a Bell-diagonal approximation onto their non-Werner pre-purification states.
2. Introduce age-dependent physical density matrices directly in the original simulator. Validate state fidelity, REC, physical positivity and purification under async chronological events.
3. Model memory allocation/retention of qubits while link pairs wait and purification input pairs are constructed; current channel queues alone are an incomplete memory-congestion model.
4. Run an actual SeQUeNCe protocol at matched rate/units/topology, using the same random seed partition. Check event timestamps, memory survival and swapping/purification outcomes rather than just matching mean curves.
5. Expand topology families, calibrate network parameter values, and evaluate sensitivity to BBPSSW success, swap probability and memory resource capacity after preserving primary narrow hypothesis.
6. Claims of superiority require a predeclared primary metric, sufficient seed-based replication, correction for exploratory multiplicity and uncertainty on the end-to-end resource penalty.
