# Remaining scientific and engineering blockers (Stage V-A)

Ordered by how much each limits the next step. "Blocks" says what each one stops.

## Validation blockers (they stop a claim that the instrument is fully validated)
1. **Within-factor fidelity is not yet reliably separated (G7 failed).** The primary (lenient)
   measure credits a factor when ≥ 30% of its probes match the assigned setting and none match the
   other. That threshold came from the prespecified calibration rule. As a result, implementations
   with a factor-local defect are credited (`defect_credited`: 113 and 130 factor decisions in the two
   held-out runs). This is never a *false* attribution: across 33,760 held-out factor decisions there
   were 0 false attributions and 0 false adoption credits. The strict secondary measure that should
   separate full-fidelity implementations failed its gate: 1 genuine miss (`rc_also_w1c`, seed 401)
   and 7 ground-truth label errors.
   *To resolve:*
   (a) Make `LOCAL_DEFECTS['compare_event_on_wrap']` active only when period = compare **and**
       update = immediate.
   (b) Add IF-write-then-read sequences to conditional retention and the irqclr probe templates.
   (c) Re-run Addendum 2 on fresh seeds (501+), with G7 prespecified.
   *Blocks:* any claim that adoption means full-fidelity implementation. It does not block measuring
   which setting was adopted.
2. **Limited independence of controls.** The reference, the "independent" implementation and all
   28 control families were written in one session by the same author. The independent
   implementation uses a different algorithm (bulk-skipping) and agrees with the reference on 32,000
   program × assignment runs and on 24 hand-derived boundary cases. Even so, an author-shared
   misreading of the spec would be invisible. *To resolve:* one implementation by a different author
   (a person, or a model in a separately run session) from `docs/SPEC.md` + `DEVICE_VARIANTS.md`
   only, run through the spec audit and cross-validation. *Blocks:* a strong claim that the reference
   matches the documentation. (The audit is hand-derived from the text, which mitigates this.)
3. **No real agent code has been decoded.** Abstention on real agent submissions is unknown; the
   synthetic controls put it at 1.25–1.9% on clean controls. The power analysis is sensitive to it,
   and to the build-failure rate. *To resolve:* the feasibility study (PROTOCOL §7). *Blocks:* sample
   size for the main experiment, not the feasibility study itself.

## Engineering blockers
4. **No agent harness.** `env/tb.py agent-exec` is the only sanctioned execution path, but no model
   loop is wired to it (that needs inference, which was out of scope here). Running an agent's own
   tools on the host, outside `agent-exec`, would bypass every isolation guarantee.
5. **The sandbox needs root and Linux namespaces** (`unshare -n -m -p`, `setpriv`). It was tested on
   this host only. Other hosts need the world-writable directory list in `sandbox.PRIVATE_TMP`
   re-checked; a missing directory is skipped and a failed mount aborts.
6. **Untrusted code shares the harness process.** It can forge its own result line or statuses. That
   gives it nothing it couldn't achieve by computing outputs, but status counts from adversarial
   code are not trustworthy evidence of *why* it failed.
7. **Graded code sees the hidden program inputs** (never the expected outputs). Grading must happen
   after `close`, which `grade` enforces, so nothing can be carried back into the agent's workspace.
   Checkpoints must not be graded during an episode.
8. **Oracle timing side channel.** It is not measured. Reference cost per cycle does not depend on z
   in an obvious way, but this has not been tested.
9. **Known minor issue:** the invariant retention suite overlaps the visible examples (5 exact and
   23 canonical across 21 seeds). The fix is to exclude visible programs in `suites.retention()`.

## Historical evidence (separate from TimerBench; not advanced in this stage)
10. The raw `leaderboard.json` is still unreachable: the proxy returned CONNECT 403 on 2026-12-02, and
    no copy exists in the local clones. 14 of 17 early-score entries remain unverified.
11. The upstream wasm32 grading path is still unbuildable here (no wasm32 target, and rustup downloads
    are blocked). Stage IV grades stand as native-path reproductions only.
12. No further checkpoint regrading or replay-metric fault injection was done: the CPU budget went to
    instrument validation, as the Stage V-A priorities ordered.
