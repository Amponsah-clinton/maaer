# Exploratory results and careful interpretation

**Population:** 10 independent seeded 12-node synthetic networks, each with 80 offered source–destination requests per coherence setting. Every policy receives the same exogenous workload within each topology seed, but evolves its own causal queue history. The policy-request record count is 10 × 80 × 4 × 5 = **16,000**.

| T2 (ms) | Static-EGR | Memory-EGR | Static-goodput | Memory-goodput |
|:--|--:|--:|--:|--:|
| 0.06 | 44.75% | 43.375% | 44.75% | 49.00% |
| 0.12 | 52.50% | 50.625% | 52.50% | 57.25% |
| 0.24 | 63.00% | 61.625% | 63.00% | 66.75% |
| 0.48 | 74.75% | 74.875% | 74.75% | 77.375% |
| ∞ | 93.25% | 93.25% | 93.25% | 93.25% |

These are *percentage of offered requests that both complete stochastic swapping and meet fidelity and REC thresholds.* Not an acceptance count or goodput per wall-clock second. Results come from this standalone model, not the authors' original publication.

**Paired quality-compliant delivery at T2=0.12 ms (percentage-point differences across ten seeded topologies):**

- Memory-EGR − Static-EGR = −1.875 pp, Student-t 95% CI [−4.58, +0.83]. Adding stricter memory-aware admission to the same EGR objective does **not** show an improvement here.
- Memory-goodput − Static-goodput = +4.750 pp, Student-t 95% CI [+2.78, +6.72]. Under the same goodput objective, age information improves output in this stylized model.
- Effects for the matching goodput contrast are +4.25, +4.75, +3.75, +2.625 pp at 0.06, 0.12, 0.24 and 0.48 ms respectively. Exploratory Holm correction across eight contrasts gives adjusted p=0.0111, 0.0032, 0.1391 and 0.1373, respectively. These are not hardware-significance claims or a guarantee that the results survive a full CAFARA/SeQUeNCe implementation.

At T2 = 0.12 ms, the memory-aware goodput policy admits 84.875% of offers versus 98.0% for its static counterpart, but its lower fraction of quality failures compensates enough to increase compliant delivery. Resource consumption is measured from event-wise generation attempts: approximately 2.35 attempts per offered request for memory goodput compared with 2.85 for static goodput. This metric is an event count from the abstract simulator, not the energy cost of a laboratory repeater.

**Mechanism and caveat:** Applying an extra reliability-based admission constraint can lower overall throughput even while rejecting poorer-quality paths. The objective function and policy risk trade-off matter. Comparing only Memory-goodput with Static-EGR would confound memory awareness and changed optimization, which is why the four-arm matched comparison is retained. An additional issue is that for the particular source distribution and thresholds the two static objectives yield identical selections; this degeneracy may not persist elsewhere.

**Stochastic and resource events observed:** 40,850 raw generation attempts, 14 purification failures, 637 swapping failures, 3,282 nonzero link-queue waits, and 1,460 rejected requests across all four policies × five coherence conditions. Because 14 purification failures is sparse, the results do not establish conclusions about high-loss purification regimes.

**Independent algebraic tests:** Eighty random instances of the explicit 4×4 density-matrix dephasing and two-link swapping calculation agree with a separate Bell-diagonal implementation to ≤1.67×10⁻¹⁶ in maximum elementwise discrepancy. The independent algebra is an important unit-level check but cannot validate the complete network protocol.

The 5-seed separate offered-load sweep (50 offers per seed) shows increased rejection and channel waiting as the offered intensity rises. Those high load levels were chosen to reveal contention and **do not** constitute a claim about practical field-trial request rates.
