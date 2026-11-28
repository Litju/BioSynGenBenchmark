# RES-524 frozen planar pilot

The BSMB-GENERATOR-1.1 pin is commit `9732c84e1737e5e52ec436799a31c439324770e0`
and tree `16f4b8b62ccbc8da63d0ef7dbfce88a81ea90662`. The sealing tool and
historical pilot guard are later producer tooling. The earlier development
receipt retains its original `f06d5c4f` pin.

Run the following in the canonical repository at the pinned generator revision,
with the exact LF-terminated configuration in `RES524_PILOT_CONFIG.json`.
Use a new run directory and enforce each command's exit code.

```powershell
python -m scripts.generate_paired_corpus --config RUN/pilot.json --protocol all --count 3 --seed 524 --out RUN/replica-a
python -m scripts.verify_paired_corpus --root RUN/replica-a --out RUN/verification-a.json
python -m scripts.generate_paired_corpus --config RUN/pilot.json --protocol all --count 3 --seed 524 --out RUN/replica-b
python -m scripts.verify_paired_corpus --root RUN/replica-b --out RUN/verification-b.json
```

Run `python -m scripts.seal_res524_pilot --root RUN --consumer-out RUN/consumer`
from the handoff tooling revision. It requires identical generated inventories
and independent qualification reports, and reruns the existing SOURCE-only
verifier on the distributed copy. Runtime and memory are recorded separately
from replay equality. The two guided cases carry a geometry witness bound to
the exact SOURCE manifest. Reference outcomes and protected file hashes are
in the evaluator receipt.

| Case | FORCE samples | LPT samples | Independent model reference | Synchronization |
| --- | ---: | ---: | --- | --- |
| Guided vertical | 4401 | 4400 | Qualified | Bounded manufactured mapping |
| Bar-collar deadlift | 6001 | 6000 | Qualified | Bounded manufactured mapping |
| Guided vertical with Gaussian jitter | 4401 | 4400 | Qualified | `REFUSED_UNBOUNDED_SAMPLE_JITTER` |

Both streams are nominally 1000 Hz with independent clocks. Full-case
qualification is 2/3.

## Guided geometry

`BSMB-GUIDED-VERTICAL-GEOMETRY-1.0` applies to the ideal two-mass guide.
The anchor is the lab origin and the bar-collar attachment stays on the
strictly positive vertical ray. With the straight cable taut, its length
equals the attachment's height above the anchor. The relative encoder output
therefore observes positive-up, zero-relative bar-collar height within the
encoder quantization interval. The witness compares every acquired sample
with the independently computed distance at its protected sample time.
It checks positivity, the retraction precondition and the one-sided
floor-encoder count bound at the acquired reference and subsequent samples.
The published witness contains only its disposition, coordinate and source
binding. Modeled reference trajectories stay with the evaluator.

The SOURCE label remains `CONSTRAINED_VERTICAL_GUIDE`. For these exact
guide SOURCE manifests, Plate2Bar can review mapping the coordinate to its
`VERTICAL_UPWARD_DECLARED` coordinate semantics under this witness. The
apparatus has declared bilateral symmetry and no guide vertical reaction.
This control represents an analytical apparatus under a constrained trajectory.

## Cable-angle geometry and timing

`BSMB-PAIRED-CABLE-ANGLE-1.1` retains encoder displacement, absolute
encoder length, observed inclination, slack, original zero and native
timestamps. The derived difference is the observed length times the cosine of
observed inclination, less that same product at the acquired zero. The
manifest identifies the fixed-anchor planar domain, bounded interval,
declared attachment, derivation profile and checked source file hashes.
The derived CSV carries its own processing state. Slack refuses vertical
reconstruction. The cable profile needs a versioned Plate2Bar adapter.

`BSMB-FOUR-EDGE-CAPTURE-1.0` fits the first and last observed edges and
checks both interior edges independently. The source verifier checks ordered
finite observations, clock IDs, stream hashes, capture-to-manifest identity,
coverage and the assumed 2 microsecond manufactured edge-error bound.
Gaussian sample jitter without a finite bound refuses synchronization.
Plate2Bar must obtain the capture receipts independently of the SOURCE
admission, even though SOURCE carries its copy. SHA-256 seals identify bytes
and detect substitution against the trusted receipt. The timing evidence
applies only to the simulated acquisition model.

`scripts.qualify_paired_source.py` belongs to the original two-edge pilot.
The current four-edge profile is refused before product imports or state
creation. The pinned old product revision and procedure remain in
`RES524_GEOMETRY_AND_SOURCE_PILOT.md`. Use the current source and independent
reference verifier for producer evidence. Actual product execution belongs
to Plate2Bar.

## Access and acceptance

Give the product runtime only the consumer package's SOURCE, DIAGNOSTICS and
handoff manifest. The documented reproduction seed is public development
evidence. The evaluator keeps the original sealed replica and its report and
opens protected TRUTH for comparison after candidate outputs are sealed.
Separate directories and hashes verify the transfer inventory. A process
running under the same Windows account can still read the evaluator path.
This workspace provides no isolated consumer principal, so production truth
access counts remain evidence pending. A governed consumer execution needs an
auditable mount or separate identity plus recorded access receipts.

Joint acceptance still needs actual importer, native computation,
synchronization/refusal, persistence/reopen and result-seal receipts with
post-seal event, phase and support-transition comparison. This development
batch covers the guide and deadlift adapter pilot.

`NUMERICAL_VERIFICATION_ONLY` · `SIMULATED_MEASUREMENT_ONLY` ·
`BIOLOGICAL_VALIDATION=NOT_ESTABLISHED` ·
`REAL_PAIRED_FORCE_LPT_VALIDATION=NOT_ESTABLISHED`.
