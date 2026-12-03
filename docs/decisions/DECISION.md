# Stage V-B scientific decision document (TimerBench 2.1, with the 2.2 preflight corrections)

> **Preflight (2.2) corrections are marked in the text.** The full list with classifications is in
> `PREFLIGHT_LEDGER.md`. In short:
> * Pair cancellation is exact only for fixed decoded outcomes; for stochastic target-independent policies
>   the score is zero in expectation.
> * T is a causal effect on *decoded* behaviour.
> * The old "strict adoption" was renamed, because it is not full fidelity.
> * The sign-flip test identifies the *sharp* no-response null only.
> * Addendum 3 is a narrower load-stability test, not a rerun of Addendum 2's gates.

All results cited here were executed in this stage unless marked *proposed*. File paths are relative
to `timerbench_v2/`.

## 1. Strongest surviving scientific question
**When a coding agent builds a stateful system, how much does information about environment-specific
behaviour, delivered in different forms, causally change what it implements?** The forms are: stated
in a specification (A), shown as recorded traces (R), or discoverable through an oracle (B).

The construct is **information responsiveness of implemented behaviour**. It is not "adoption of
unusual behaviour" and not "understanding". It is a precondition for every replication or emulation
task where the target deviates from what the model already knows (the GBA Eval motivation). Whether
strong priors suppress it is a moderator, tested later (§10, future extension F1).

## 2. Methodological principles applied (each tied to a decision)
| Source | Principle as applied | Decision it forced |
|---|---|---|
| Platt, *Strong Inference* | Every claim gets rival hypotheses and a crucial experiment; experiments branch on outcomes | §4 matrix; a two-phase feasibility study whose Phase 0 outcome selects the next experiment (§9) |
| Feynman, *Cargo Cult Science* | Report everything that could make the result wrong; the easiest person to fool is yourself | Failed gates kept (G5, G7); a provenance downgrade (§7); disclosure that the "independent" author is the same model family |
| Borsboom et al., *The Concept of Validity* | A test is valid if variation in the attribute causes variation in the outcome; agreement statistics are not validity | The v2.0 endpoint was invalid: its variation can be produced by defaults alone (§5). The new endpoint varies only through the target |
| Hernán & Robins, *Causal Inference: What If* | Define the causal estimand before the estimator; identify it by randomisation; intention to treat | Endpoint = average causal effect of the randomised target on the implemented setting (§5); failures count as no response, not exclusions |
| Nosek et al., *The Preregistration Revolution* | Separate confirmatory from exploratory; fix analysis plans before data | Hash-frozen protocols and addenda; Phase 0 declared exploratory; Phase 1 tests fixed in advance |
| Ribeiro et al., *CheckList* | Minimum-functionality, invariance and directional-expectation tests | Retention = MFT/INV tests; the tracking endpoint is a directional test aggregated over randomised directions |
| Anthropic, *Demystifying evals for AI agents* | Separate transcript from outcome; isolate trials; read transcripts | Trajectories and checkpoints are recorded; the decoder grades outcomes only; per-episode uid isolation |
| OpenAI, *A shared playbook for trustworthy third-party evaluations* | State the claim type; fix and disclose harness, tools and budget | The feasibility study is a *controlled comparison of information channels for one fixed system*, not a capability claim |
| METR long-horizon work; Epoch AI/METR MirrorCode | Long tasks need verifiable end states; behaviour-only (oracle) reimplementation is a real task form | Arm B mirrors oracle-only reimplementation; no time-horizon claim is made |
| Besiroglu, Erdil & Barnett (replication training) | The value of an environment lies in the quality of its verifiable signal | Effort went into decoder validity and leakage, not task count |

These works were applied as principles from prior knowledge. Only the Anthropic and OpenAI posts were
looked up in this stage, to confirm they exist and what they cover. No literature summary was written.

## 3. Bounded self-critique (answers, not a list of worries)
* **Is the question meaningful?** Yes, but only as *responsiveness*. v2.0 measured something
  narrower and broken: agreement with non-conventional settings.
* **Is it measurable?** Yes. Randomised targets plus a blind decoder identify the causal effect of
  the target on implemented behaviour (§5). It is measured on code, not on self-reports.
* **Is the measure defensibly related to the construct?** For the endpoint, yes by construction: it is
  zero for every target-independent policy. For the decoder, yes on synthetic and independently
  authored code. *Not yet shown on real agent code* (Phase 0 tests that).
* **Is it representative of engineering work?** Partly. It is a small, precise peripheral model, which
  is realistic as a component of emulator/SoC work but much smaller than GBA Eval. External validity
  is unestablished (limitation L3).
* **Does it add to existing research?** Narrowly (§8). Context–memory conflict in code is already
  established; the contribution is a design-neutral measurement protocol on implemented behaviour,
  plus a channel comparison including active discovery.
* **Could a simpler design answer it?** Yes, and it was adopted:
  * the target-independent null is now exactly 0 by design, so N0 shrinks to a leakage check;
  * the first experiment is arm A only (8 episodes) before R and B (§9).
* **Is the instrument too complex?** The decoder and suites are needed. The 28-family control library
  and multi-seed runs were needed once and are now frozen. Retention suites are secondary. Arms R and
  B wait until A works.
* **Are we attached to TimerBench?** The test: would we keep it if a cheaper route answered the
  question? A cheaper route is a single-shot knowledge-conflict probe, but it cannot measure
  *implemented behaviour* in long-horizon work or *active discovery*. So TimerBench survives on that
  ground, not because of sunk cost. If Phase 0 shows agents cannot complete it, or the decoder cannot
  read real code, we redesign (stopping rules, §9).

## 4. Competing hypotheses and decisive experiments
| Central claim | Supporting evidence | Contradicting evidence | Rival explanations | Smallest decisive experiment | Unsupported even if it succeeds |
|---|---|---|---|---|---|
| C1 The decoder reads the implemented setting | Correct factor outcome on correct implementations; abstention on inconsistent ones | Definite wrong outcomes on code with known truth | Probes react to incidental trace features; author-shared misreading of the spec | **Done:** 28 + 16 adversarial families, 0 false attributions in 33,760 held-out decisions; separately authored implementation, 0 mismatches in 23,872 runs | That it reads *real agent code* equally well (Phase 0 AC2) |
| C2 The endpoint T measures information responsiveness | T > 0 only when implementation depends on z | T ≠ 0 for a z-independent policy | Defaults/priors; z leaking through unintended channels; decoder abstention that depends on z | **Done:** all 16 constant implementations score exactly 0 (real decoder, per complementary pair). Leakage: byte-identity checks plus a new cross-episode attack test. Abstention can only shrink T toward 0, never create T > 0 from a z-independent policy (§5) | *Why* the agent responded (reading versus inference); fidelity beyond the setting |
| C3 Arm differences reflect information channel | T_A ≠ T_R ≠ T_B under the same agent/harness | Equal T across arms | R versus B differ in quantity, salience and acquisition cost, and TASK.md differs by arm | *Proposed:* R0 matched-volume control, plus checkpoint-branching (same transcript prefix, info swapped) | Any claim about latent "discovery ability" |
| C4 The results transfer to real engineering tasks | Same ordering of channels in a second environment | Different ordering | Peripheral too small or too regular; generic framing removes prior conflict | *Future:* F1 prior-framing factor; F2 second environment | Everything beyond this one task family |

## 5. Primary endpoint: selection and justification
**Defect being corrected.** The v2.0 primary was `Y = share of non-conventional target settings
decoded`. A constant implementation of all non-conventional settings scores **Y = 1.0 on every
eligible target**. That holds analytically and with the real decoder on fresh seeds 601–602
(`results/endpoint_constant_real_decoder.csv`). Across the 16 constant strategies Y ranges from 0 to
1, so Y measured the implementation's default, not responsiveness.

The v2.0 validation missed this because it checked decoder accuracy per factor (C1) and never the
endpoint's relation to the construct (C2): an instrument-validity check stood in for a construct-validity
check.

**Candidates compared** (exact expectations by enumeration, `results/endpoint_counterexamples.csv`):

| Endpoint | Identifies | Cannot identify / failure | Constant strategies (D16) |
|---|---|---|---|
| Y non-conventional adoption (old) | nothing causal | rewards contrarian defaults | 0 … 1 |
| Accuracy vs target, ACC | responsiveness + failure, mixed | crash = 0 < constant = 0.5: failure conflated with non-response | exactly 0.5 |
| Exact full assignment | joint tracking | very coarse; chance 1/16 | exactly 0.0625 |
| **Tracking T** (+1 correct / −1 wrong / 0 abstain) | **average causal effect of the target** | not fidelity, not reasons | **exactly 0** |
| T with v2.0 15-assignment design | as T, but biased | ±0.067 for constants | −0.067 … +0.067 |

**Derivation.** Randomise z_k ∈ {a, b} with probability ½ each, independently of the agent. Then

E[t_k] = ½[P(d=a | z=a) − P(d=a | z=b)] + ½[P(d=b | z=b) − P(d=b | z=a)],

the mean of two risk differences, which is the average causal effect of the target on the *decoded*
setting. If the *decoded-outcome distribution* does not depend on z (preflight wording), then P(d=v | z=a) = P(d=v | z=b) for every v, and
E[t_k] = 0 **in expectation**, whatever the policy implements, defaults included.

*Preflight correction:* under complementary pairs (z, z̄), cancellation is exact within a pair **only
when both members have the same decoded outcomes**, as for a deterministic implementation. Two
independent episodes of a stochastic target-independent policy can give a non-zero pair score by
chance. Their expectation is 0, and with randomised orientation the pair score is symmetric about 0
(`endpoint.py` (1)–(4); `tests/test_endpoint.py`). T is a causal effect on the *decoded* setting;
reading it as an effect on implemented behaviour needs the decoder to be accurate on the artifacts. Decoder errors and
abstentions cannot create *expected* tracking for a target-independent policy, because the decoder is a
function of code and of z-independent suites. For a target-*dependent* policy they can attenuate T
(abstention) or inflate it (a botched third behaviour read as the target setting). Phase 0's blind
assessment checks this on real artifacts.

Secondary decomposition, reported always: per-factor and per-setting P(correct), P(wrong) and
P(abstain); diagnostic consistency; compositional (ordinary) correctness; retention, both static and
longitudinal. There is no full-fidelity composite (preflight item 2).

**Matched-checkpoint / paired-target.**
* *Paired targets:* complementary pairs are adopted. They give exact balance, remove default-driven
  variance, and cut the SD of the estimate by about a third (`results/power/tracking_power.csv`).
* *Matched checkpoint:* branch one transcript at a checkpoint and swap the information. This gives the
  cleanest within-state causal contrast and measures *updating* an existing implementation, but it
  needs harness branching support. It is proposed as F3, not used in the first study.

## 6. Most informative counterexamples (all executable, in `tests/`)
1. A constant all-non-conventional implementation gets v2.0 Y = 1.0 and T = 0
   (`test_endpoint.py::test_COUNTEREXAMPLE_...`).
2. Under the 15-assignment design, constant strategies get T = ±0.067, so the all-conventional
   assignment must be randomised.
3. Crashing code: ACC = 0 is below every constant strategy (0.5), so ACC conflates failure with
   non-response. T = 0.
4. A shared uid lets an N0 agent read a concurrent arm-A agent's DEVICE.md, which reveals z under
   blocked designs. Demonstrated, then blocked by per-episode uids (`test_cross_episode_isolation`).
5. `rc_also_w1c` was strictly credited on seed 401 because no retention program had IF bits pending
   in compare mode. The first fix was itself wrong: it used RELOAD 0xFFFF for both timers, so in
   compare mode no bit was pending and the defect still got credit in 4/24 cases. The corrected
   template gives 0/24.

## 7. Executed validation in this stage
* **Endpoint:** 16 constant implementations × 2 fresh seeds, decoded exactly; T = 0 in every pair. Old
  Y reaches 1.0.
* **Independent authorship:** a subagent wrote an implementation from SPEC.md and DEVICE_VARIANTS.md
  only, told not to read the package. It is the *same model family in a separate context*, so this
  is not human or blind independence. Results: 0 mismatches in 23,872 program × assignment runs;
  0/24 audit failures. It found 13 behavioural ambiguities, all resolved in the same direction as the reference. Twelve
  were written into the agent-visible text (spec 2.1.0, behaviour unchanged). A12 is a redundant
  sentence, and A14 concerns files that were withheld from the author by design.
* **Isolation:**
  * per-episode uid, 0700 workspaces, base directory unlistable;
  * oracle socket owned by the episode uid with mode 0600;
  * graded code runs as a separate uid.
  * The cross-episode attack test passes, and the shared-uid negative control shows the leak it closes.
* **Seed leakage:** hidden suites now come from a per-episode 256-bit secret (HMAC), recorded in
  grader-only files for exact re-grading. With public code, suites and assignments are no longer
  predictable from the seed.
* **Provenance corrected:**
  * Settings are now tiered vendor / community / inspired / synthetic.
  * `start` (both settings) and `rc` were downgraded to *inspired*.
  * Result: no assignment is fully hardware-documented. There are 12 *inspired* and 4 *synthetic*
    assignments, and analyses split by these tiers.
  * Two vendor citations (ARM SysTick, ATmega328P CTC) could not be re-fetched here and are marked
    unverified.
* **Failed gates:**
  * G7 label error fixed (activity predicate), and the retention template fixed. The first template
    fix was itself wrong and was caught on the exact failing case before scaling.
  * **Addendum 2** (seeds 501–505, 560 instances): 0 strict false credits; regression detection
    100%. It **failed** both gates through 3 false regression flags on a correct implementation
    (seed 503). They did not reproduce, and per-instance statuses had not been logged. The
    wall-clock per-program timeout was the only nondeterministic element.
  * Versioned fix: the harness limits CPU time (tb-exec-2.1.0).
  * **Addendum 3** (prespecified; fresh seeds 511–515; 160 clean instances under 3 induced busy
    processes): 0 non-ok statuses, 0 flags, strict = 1 and T = 1 everywhere. **Pass.** This
    supports, but does not prove, the load explanation. *Preflight clarification:* Addendum 3 was a
    narrower load-stability test of clean controls only. It is **not** a rerun of Addendum 2's gates,
    which remain formally failed; a full rerun under the 2.1 harness is required before Phase 1.
* **Power, computed for the test actually prespecified** (exact sign-flip on complementary-pair
  means; `results/power/signflip_power*.csv`):
  * 4 pairs can never reach p < 0.05, so Phase 0 is non-inferential by construction.
  * 8 pairs (16 episodes) per arm, at the Holm step-1 level 0.025: power 0.85 at latent
    responsiveness m = 0.5, 1.00 at m = 0.8, and 0.29 at m = 0.25.
  * Type-I error at m = 0 is 0.013.
  * An earlier t-test calculation (`tracking_power*.csv`) is kept, but was not used for the
    decision rule: the Stage II lesson that the rule and its power analysis must match.
  * Two-arm differences of 0.3 need about 48 episodes per arm.
* **Tests:** 79 passed, 5 strict xfails (the v1 defects).

## 8. Narrow novelty claim
**Established elsewhere (we claim none of it):**
* Context–memory conflict in code generation: API-evolution studies; "That's Deprecated!"
  (arXiv 2510.19116).
* Counterfactual task variants.
* Evolving-requirement benchmarks (EvoCode-Bench, SlopCodeBench, SWE-EVO).
* Counterfactual trace prediction for stateful services (CTE-Bench, arXiv 2609.36647).
* Randomisation as identification, which is textbook.

**Claim:** a measurement protocol for long-horizon *implementation* tasks with three parts:
1. a **target-tracking endpoint whose expectation is zero for every target-independent policy** (exactly zero per pair for deterministic ones), achieved by
   randomising behavioural targets across conventional and non-conventional settings in
   complementary pairs;
2. **blind decoding of the implemented setting from code behaviour**, validated against 28 + 16
   adversarial control families and a separately authored implementation;
3. a **controlled comparison of information channels**, including active oracle discovery, under
   isolation.

**What our targeted search did not find:**
* CTE-Bench scores *predictions* rather than implementations, and does not randomise targets or vary
  information channels.
* The API-evolution study is single-shot, judged by an LLM, has no randomised target, and has no
  no-context baseline.

**Transferable methodological point:** metrics of the form "follows the counterfactual context"
reward contrarian defaults unless the target is randomised across both directions and balanced. This
applies to knowledge-conflict evaluations generally.

## 9. Frozen feasibility protocol
See `FEASIBILITY_PROTOCOL.md` (hash recorded in `results/feasibility_protocol.sha256`). It holds the
question, phases, acceptance criteria and stopping rules.

## 10. Issue classification and stopping rule for instrument development
**Fatal scientific blockers.**
* F-1: endpoint defect. **Resolved** (§5–6).

**Experimental-integrity blockers.**
* I-1: cross-episode isolation. **Resolved.**
* I-2: seed predictability. **Resolved.**
* I-3: biased randomisation (15 assignments). **Resolved:** 16 assignments, complementary pairs.
* I-4: agent-visible ambiguities. **Resolved** (spec 2.1.0).
* I-5: load-dependent grading (Addendum 2 failure). The cause was mitigated (CPU-time limits), and
  clean-control stability was shown under load (Addendum 3). Addendum 2's gates remain formally failed
  until a full rerun, which is required before Phase 1. The measure formerly called "strict adoption"
  is renamed `nc_diag_unanimous_and_cond_retained`: it is *not* full fidelity (preflight counterexample).
* I-6: no model loop exists. It must be written against `agent-exec` *before* Phase 0 and frozen. Its
  correctness is checked by Phase 0 AC3/AC5. This is an integration task, not instrument development.

**Important but non-blocking.**
* L1: the decoder is unvalidated on real agent code (Phase 0 measures this).
* L2: the independent author is the same model family.
* L3: external validity to large systems.
* L4: lenient factor credit for factor-local defects. Phase 0 reports tracking, diagnostic
  consistency, compositional correctness and retention separately, with no full-fidelity composite.
* L5: invariant retention overlaps the visible examples (5 exact / 23 canonical across 21 seeds).
* L6: oracle timing side channel untested.
* L7: two vendor citations unverified.
* L8: historical evidence (leaderboard JSON, wasm path) still blocked.

**Future extensions.**
* F1: prior-framing factor ("GBA-derived" versus generic) to test prior suppression.
* F2: a second environment.
* F3: checkpoint-branching information swaps (updating).
* F4: R0 matched-volume control.
* F5: human-authored independent implementation.

**Stopping rule.** With F-1 and I-1 to I-4 resolved, the instrument is **frozen as TimerBench 2.1**:
`results/MANIFEST_sha256.txt` records the code and `validation/decoder_config.json` the thresholds.
After that, any change gets a version bump, a re-run of every validation it touches, and a CHANGELOG
entry stating its effect on earlier findings. Further refinements to L1–L8 wait for Phase 0 data
unless Phase 0 shows they matter.

## 11. Verdict: **READY FOR A SMALL AGENT FEASIBILITY STUDY.**
* **Evidence:** the fatal endpoint defect is fixed mathematically and executably, and integrity
  blockers I-1 to I-5 are resolved and tested.
* **Scope:** this authorises **Phase 0 only**: 12 episodes, exploratory, with stopping rules S1–S4
  that can still end in REDESIGN.
* **Precondition:** the agent harness (I-6) must be written against `agent-exec` and hashed before
  Phase 0.
* **Not yet supported:** that the decoder reads real agent code (Phase 0 AC2); any channel
  comparison; any external validity.

## 12. Why it matters beyond this application
* **Designing more informative evaluations:** endpoints that are null-by-design remove the most common
  confound in "does the model use the context?" evaluations, which is its default behaviour.
* **Building better environments:** randomised behavioural targets with a blind decoder make a
  replication environment resistant to memorisation and lookup. Lookup-table controls got 0 credit.
* **Finding agent weaknesses and separating failure sources:** a responsive agent that is broken
  (abstention), an unresponsive agent (T ≈ 0 with definite outcomes), wrong inference (T < 0 on a
  factor), and regression (retention) are reported separately.
* **Training signals:** *no claim.* There is no controlled evidence that using T as a signal improves
  training, Gemini or any model.
