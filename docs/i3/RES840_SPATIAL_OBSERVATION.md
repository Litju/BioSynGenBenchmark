# Spatial hold observation profile

`BSMB-SPATIAL-HOLD-FORCE-LPT-1.0` is a development observation profile for
the MuJoCo Human V2 contact-supported overhead fixture. It has its own
manifest and version. The frozen planar generator is a separate profile.

The default world has a fixed horizontal floor at Z=0 and two finite
instrumented rectangles on it. The manifest declares their closed extents.
Loaded contacts on a boundary refuse. A solver contact's XY projection
selects the footprint only after the contact names the declared floor
geometry. The physical load on the plate is the equal-and-opposite contact
force. The CSV channels report the negative vertical component of that load.
The protected ledger distinguishes foot contacts, other contacts and
external contact force on the chosen system. Gravity and declared external
perturbations remain separate in the physical frames. Foot support outside the
rectangles remains uninstrumented.

Each resolved pre-step contact force represents a constant force over its
solver interval. The 10 kHz instrument calculation integrates this hold into
analog-bin averages. This conserves impulse before the filter. It adds no
sub-step dynamics. The 100 Hz causal, second-order Butterworth assumes
established initial loading and is sampled at the independently drifting
1 kHz FORCE clock. The model applies 0.15 N Gaussian noise, signed 16-bit
quantization and per-sample saturation tracking. Impulse at the observation
boundary concerns the prefilter interval ledger. The finite-window filtered
and saturated observations do not guarantee that same impulse.

LPT pays out along a fixed-anchor straight cable to a declared off-center
point on the bar. Each pose transforms the offset using the physics body
frame. Between physics instants LPT observes the chord between the two
attachment points. It uses its own native 1 kHz clock, retraction model,
encoder counts, and signed vertical projection based on the polar angle
to world +Z. The angle observation carries independent bounded noise and
quantization. Derived vertical uses the original acquired zero and a
conservative instrument interval relative to the chord representation.
It refuses when a recorded sample indicates slack. The vertical interval
does not quantify simulator model discrepancy or motion between solver steps.

Separate SOURCE and DIAGNOSTICS retain observed data and manufactured
four-edge capture respectively. The capture receipt binds the exact SOURCE
manifest. It estimates the affine map from endpoints, checks both held-out
edges, bounds drift and interval uncertainty, and keeps separate native
indices and gap counts. This profile's pilot uses zero sample jitter.
Protected TRUTH retains solver frames, time maps, receipt and disposition.
Consumer execution requires the same separate access authority as the planar
handoff.

```powershell
.venv/Scripts/python.exe -m scripts.export_spatial_hold_observations --out FRESH_RUN
.venv/Scripts/python.exe -m scripts.verify_spatial_hold_observations --root FRESH_RUN --out FRESH_REPORT.json
```

Run from a clean source checkpoint. The intended cases are a nominal short
hold, one bar perturbation, one pelvis perturbation, and an intentional
release. Pre-release qualification and post-release grasp refusal are
required for the release case. The independent observation verifier checks
source hashes, clock fits against protected sample times, ADC output against
an independently routed and filtered force reference, and impulse consistency.
It reconstructs rigid attachment positions, cable payout and retraction,
encoder counts, seeded inclination, slack, the acquired zero and the declared
vertical interval. It repeats the receiving checks from protected time-aligned
contacts and body states. The verifier rebuilds the fixed V2 world by its MJCF
hash, binds the protected static pose to the first dynamic frame, and checks
the stored force allocation for equilibrium, contact admissibility, support
and actuator bounds. It uses the existing generalized-equilibrium residual
envelope. The release requires this static prerequisite, a qualified initial
dynamic window and measured contact loss after the scheduled release.

Platform reports must carry the expected checkout commit and tree and all
four registered dispositions. Each report binds its exact replay inventory.
Cross-platform impulse differences remain
informational. The verifier tests each platform against the force replay and
instrument interval specified for that platform's protected trajectory.
Impact peak, RFD, physical transient bandwidth and completed Olympic movement
are outside this observation scope.

`NUMERICAL_VERIFICATION_ONLY` · `SIMULATED_MEASUREMENT_ONLY` ·
`BIOLOGICAL_VALIDATION=NOT_ESTABLISHED` ·
`REAL_PAIRED_FORCE_LPT_VALIDATION=NOT_ESTABLISHED`.
