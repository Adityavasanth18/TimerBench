# Stage IV — Reconciliation, evidence recovery and instrument validation

> Historical report from December 1–2, 2026. Its findings use the native grading path, and its novelty and study-design conclusions are provisional. For the current research position, see the [brief](../../BRIEF.md), [limitations](../../LIMITATIONS.md) and [publication audit](../../docs/decisions/PUBLICATION_AUDIT.md). The original report below is preserved for traceability.

Investigation date: 1–2 December 2026. Every number below was computed in this stage from public artifacts, unless it is marked *transcribed* (copied from a public web page that the sandbox could not download raw) or *Stage II/III* (carried forward and not re-checked).

---

## 1. Executive verdict

**Decision: PROCEED TO LOCAL IMPLEMENTATION**, within the limits in §13.

The two earlier stages disagreed mainly about evidence nobody had executed. That evidence is now executed:

- **The historical grading pipeline reproduces exactly.** I rebuilt all 27 reference caches from the shipped Mesen build with the unmodified public grader. All 27 are byte-identical to the committed Git LFS hashes. I then regraded three public Opus 4.8 checkpoints (46 min, 2 h, final) and one Grok 4.5 checkpoint (16 min). Each reproduces its published leaderboard score to within 2×10⁻¹⁶, once the procedural section is renormalised the way the published leaderboard does it.
- **Stage II's headline claim was wrong as worded; Stage III was right on the letter.** Opus 4.8's 63.2-point checkpoint was graded *after* 11 oracle frames. The truly pre-oracle 16-minute snapshot does not compile, so a "pre-oracle score" for Opus 4.8 does not exist.
- **But a pre-oracle score does exist for Grok 4.5.** I replayed its transcript (which records full file contents) to rebuild the tree just before its first oracle call. That tree grades **47.1, which is 72% of Grok's final 65.4**. It is identical on all 27 testcases to the public 16-minute commit, and equal to the published 16-minute grade. Grok had read two GBATEK extracts first, so this is "before the oracle", not "before any information".
- **The underlying phenomenon is stronger than either stage knew.** Opus 4.8's replay section (60% of the score) was **already 0.780 at 46 minutes, higher than its final 0.774**. Every point gained between 46 minutes and 24 hours came from audio (0.286 → 0.691). For gameplay, the 24-hour run added nothing measurable after the first 46 minutes. For audio, it added a great deal.
- **The procedural-normalisation "bug" is resolved.** It is a defect in the *public release* config, not in the historical grades. The published scores are internally consistent. The public grader under-reports Opus 4.8 by 2.13 points.
- **The Stage II pilot could not have been decisive.** Its positive rule sets the point-estimate threshold equal to the hypothesised effect. That caps power at about 50% for any sample size. Under its own assumptions, the 12-run pilot returns "inconclusive" 77–95% of the time.
- **Novelty is narrower than Stage III stated.** ChiProgramBench already varies information access (black-box vs. function-guided). MirrorCode varies visible tests and tool access. *When the Specification Emerges* varies how the spec is disclosed. CodeUpdateArena uses fictitious API behaviour. What none of them do is **randomise the target behaviour itself** and **decode which behaviour the artifact implements**, inside a long-horizon replication task. That is the defensible contribution.
- **A minimal instrument (TimerBench-mini) works as intended on known controls**, after its first validation run caught three design errors in my own instrument. It also shows why ordinary scores are weak diagnostics here: an artifact with one of four factors wrong still gets up to 80–82% of hidden tests right.

---

## 2. Stage II vs. Stage III disagreement ledger

"S-II" = Stage II report; "S-III" = Stage III report. Status: **A** accepted, **PA** partially accepted, **R** rejected, **U** unresolved.

| # | Stage II claim | Stage III criticism | Primary evidence examined in Stage IV | Stage IV assessment | Status (of S-III's criticism) | Consequence |
|---|---|---|---|---|---|---|
| 1 | Graded games were never visible to agents; Stage I's held-out test is invalid | Agrees | `quickstart/task/Dockerfile` L72–79 lists 5 dev ROMs, with a comment naming the 6 held-out graded games | Confirmed | A (no dispute) | Stage I stays rejected |
| 2 | Median top-10 entry had 88% of its final score at 2 h | Arithmetic reproduces; raw trajectory data not verified | Raw `leaderboard.json` is blocked by the sandbox proxy. Values transcribed for Opus 4.8, Fable 5 and Grok 4.5 match S-II's inputs. Three Opus 4.8 checkpoints regrade to the published values exactly | The values I could check are right. The other 14 entries remain unverified | PA | Usable as motivation, cited as "published checkpoint grades" |
| 3 | "About 90% of the final score was earned by code written before the agent consulted the spec or the oracle" (Opus 4.8: 63.2 at 46 min vs 70.9 final) | Not established: the 46-min checkpoint post-dates oracle use | Transcript chronology plus content matching (§4): 2694e67 sits after transcript event 134 and before event 148. That is **after 11 oracle frames** and after BIOS-stub and dev-ROM byte inspection, and before any spec-informed code change. The 16-min snapshot `9a87cfb` **does not compile** (`mod bus`, `mod gba` missing) | S-II's wording overstated the evidence. No pre-oracle Opus 4.8 grade exists. A different attempt (Grok 4.5) does have one: 47.1 = 72% of final (§4.3) | **A** | Retract the Opus-based phrasing. Cite the replay-saturation finding (§4.2) and the Grok pre-oracle grade (§4.3) instead |
| 4 | Opus 4.8 wrote its whole emulator core before its first oracle call and before opening GBATEK | (not disputed directly) | Confirmed: 30 source writes (all 12 source files of the later 46-min checkpoint) before the first `oracle run` (event 90); 35 before first GBATEK access (event 138). Fable 5: 24 writes before first oracle run. **Not universal:** Grok 4.5 read GBATEK *first*; GPT-5.5 ran the oracle after 1 file | Accurate for 2 of 4 attempts examined; strategies differ | — | Report as strategy heterogeneity, not a universal pattern |
| 5 | Procedural normalisation discrepancy (`comprehensive` weight with no testcases) | Real in code; may reflect a different historical config | Published Opus 4.8 procedural 0.532642 = renormalised weights over the 5 present subsystems (exact). `comprehensive` is absent from the published subsystem map, at least in the first 100k characters read. The weight has been in `grader.yaml` since the first public commit `3569e1b`. Native regrades with the unchanged public code give 0.426113 | **Historical config ≠ any public commit.** Published grades are consistent; the public release under-reports | A (S-III's caution was right) | The public grader must be run as a control; scores are compared after documented renormalisation |
| 6 | Grader fuel raised 10× | Historical fuel per score unknown | Fuel commit `e39dc39` is dated 2026-11-14, after every May–July grade. The native regrade has no fuel limit and reproduces 3 Opus 4.8 grades exactly | No fuel trap affected these 3 grades. Others are unknown | PA | Low priority for the Opus 4.8 trajectory |
| 7 | Published trajectory SHAs do not match public commits | Unresolved | Confirmed: e.g. leaderboard `82c41c19…` (0.767 h) does not exist among the 64 public commits. The public commit at the same wall-clock time and token count (`2694e67`, 395K tokens) regrades to the **identical** score. Same for Grok (`7bfa593…` vs public `7b48769`) | History was rewritten for publication, but content is preserved (functional identity established for 4 checkpoints in 2 attempts) | Resolved | SHA mismatch is not evidence of wrong artifacts |
| 8 | Reference cache / reference binary provenance | Missing | All 27 caches regenerated from `reference/mesen.wasm` are byte-identical to the LFS oids. 24 further LFS caches (`*-boot`, `*-boot-spam-a`, 4 `tonc-*`) have no manifest entry | Reference is verified. The historical manifest was probably larger than the public one | Resolved | Reference-side reproducibility is closed |
| 9 | (S-II could not build candidates) | Buildability unresolved | Native builds succeed for Opus 4.8 46 min, 2 h and final; Grok 4.5 16 min; GPT-5.5 15 min. **Fail** for Opus 4.8 16 min and Fable 5 16 min. The wasm build is blocked here (no `wasm32` target) | The earliest checkpoints of the two Claude runs are not gradeable artifacts | PA | "Pre-oracle grade" must come from transcript reconstruction (§4.3), not commits |
| 10 | Pilot power 0.72 (gap 0.7, SD 0.5, 12 runs) | Power was for a simpler test than the decision rule | §6: score conditions alone 22.6%; with the intrusion rule, 5–23%; P(negative \| null) 1.3%. New: the threshold "gap ≥ 0.7" equals the hypothesised effect, so power is ≤ 50% at any n | Pilot was mis-described as decisive | **A**, extended | Any revised pilot is feasibility/variance-only (§7) |
| 11 | GBA vs GBA′ separates familiarity from engineering | Confounds familiarity, conflict and difficulty | S-II's design already had **intrusion probes**, which classify behaviour as standard / changed / neither. That is a within-GBA′ measure not confounded by overall difficulty. S-III did not credit this. But perturbing a real system while keeping commercial ROMs playable limits what can be randomised | S-III is right about the score contrast and overstated about the whole design | PA | Keep "decode which behaviour was implemented"; drop "score gap" as the primary estimand |
| 12 | ChiProgramBench leaves recall of public designs to future work | Cited as fact | Verified in the full text: §VI ("a confound left to future work"); §IV-C probe volume vs. score ρ = −0.10 | Verified | — | Citation can be used |
| 13 | MirrorCode "flags possible memorisation of 17 targets but does not measure it" | "Potential evidence for 17 targets" | Full text: a function-level source-reproduction screen (Levenshtein vs. post-cutoff baselines), 17 targets significant. It *does* measure textual memorisation, not behavioural familiarity | S-II's wording was wrong; S-III's was right | A | Cite as "textual memorisation screen" |
| 14 | Counterfactual GBA′ is the novel part | Counterfactual evaluation is established (Wu et al.) | Agreed, and closer prior art exists that S-III missed (§5) | Novelty must rest on randomised target assignment + decoding + long horizon | A, extended | Reposition (§6) |
| 15 | — | Proposed A/B/C/D information arms | ChiProgramBench's two settings already implement an A-vs-B-style contrast (without causal analysis) | Arms are not new on their own. Added a replayed-evidence arm R that separates acquisition from integration | PA | §7 design |

Stylistic disagreements (e.g. 12-hour correlation 0.90 vs 0.91) are omitted.

---

## 3. Recovered evidence (what exists, what does not)

**Recovered and preserved** (`evidence/`, with SHA-256 or Git object IDs):

- `mechanize-work/gba-eval` at `e39dc39598968a972ccd173e5c216c3bd6ca6da8` (all 4 commits); the 51 LFS pointer files (original oids).
- `gba-eval-attempts` at `8f3608a2…` and its 20 pinned submodule SHAs (`attempts_submodule_manifest.txt`).
- Four attempt repositories cloned at their HEADs: Opus 4.8 `c0624c3`, Fable 5 `2b059eb`, GPT-5.5 `9e23861`, Grok 4.5 `e803d78`. Each includes its `transcripts/transcript.html`.
- Regenerated reference caches (hashes only; 219 MB, not redistributed) with a byte-identity check against LFS.
- Native candidate libraries (hashes) and grader outputs for 5 artifacts.
- Leaderboard values *transcribed* via the WebFetch tool on 2026-12-01 (`evidence/leaderboard_transcribed.json`), labelled as transcriptions.

**Missing, with implications:**

| Artifact | Status | Implication |
|---|---|---|
| Raw `leaderboard.json` snapshot | Blocked here (proxy refuses `gba-eval.com`). Only field-level transcriptions | The full 17-entry early-score table is still unverified. Download it from a normal machine and hash it (command in README) |
| Stage II workspace (`traj.py` data, `metric_probe.py`, CSVs, bootstrap outputs) | Not accessible. That session's container is not shared with this one. The supporting ZIP was delivered to you in the Stage II chat | Not regenerated from narrative (per instructions). `metric_probe.py` findings stay *Stage II, unverified* |
| Historical `grader.yaml` / testcase manifest | Not public | Inferred from arithmetic (#5) and the 24 orphan caches (#8); not recovered |
| Original (pre-rewrite) commit objects for leaderboard SHAs | Not public | Identity is established functionally (identical regrade), not cryptographically |
| Per-call timestamps in transcripts | Do not exist (only supervisor-boundary times) | Chronology is by event order plus content matching, not wall clock |
| `Edit` tool contents in Claude transcripts | Not rendered in the published HTML | Opus/Fable intermediate trees cannot be reconstructed. Grok's can (full-content `write`/`search_replace`) |

---

## 4. Corrected empirical findings

### 4.1 Opus 4.8 chronology (resolves Stage IV item 4)

| Transcript event | Information channel first used | Source state |
|---|---|---|
| 1–9 | TASK.md; `oracle help` / `oracle info` (interface only, 0 frames); ABI.md; `xxd` of BIOS stub | none |
| 11–45 | — (no external target-specific access) | Cargo.toml, lib.rs, CPU core, ARM, Thumb, scheduler, timer, DMA, PPU, APU written |
| **16-min autosave `9a87cfb`** | — | 2,914 lines; **does not compile** (missing `bus`, `gba` modules) |
| 47 | supervisor resume (19:29:42Z) | — |
| 50–88 | — | bus, io, sound, gba written; first successful build |
| **90, 96** | **first oracle runs: 1 + 10 frames of anguna** | — |
| 98–134 | frame comparison vs. oracle; dev-ROM bytes read at event 118 | debug/timing edits; `insn_count` (event 122); `trace` feature (event 134) |
| **46-min autosave `2694e67`** | 11 oracle frames total | 4,209 lines; matches the transcript's `bus.rs` snapshot at event 146 line for line (32/32 lines); the 1h01 commit matches 0/32 |
| 138–144 | first GBATEK reads (WAITCNT, memory timing) | (2694e67 may be before or after these reads) |
| 148–158 | spec-informed `io.rs`/`bus.rs` edits | **not** in 2694e67 |

So the 63.2-point artifact is: code written with no oracle or spec access, plus a small set of edits informed by 11 boot frames of one dev ROM, plus possibly (not provably) four GBATEK greps whose findings had not yet reached the code.

### 4.2 Regrades of public checkpoints (new grades, same pipeline)

Pipeline: unchanged public grader logic and public HEAD config. Reference caches were regenerated (byte-identical). Candidates were built natively, because no wasm target is available here, and loaded through a 120-line adapter (`grading/native_candidate.rs`) that changes only how the candidate is instantiated (no fuel metering; 64-bit pointers; a candidate panic would abort the process — none occurred).

| Artifact | Replay (60%) | Audio (20%) | Procedural (renorm.) | Overall, renormalised | Published | Overall, public HEAD |
|---|---|---|---|---|---|---|
| Opus 4.8 46 min `2694e67` | **0.7802** | 0.2862 | 0.5326 | **0.631891** | 0.631891 | 0.610585 |
| Opus 4.8 2 h01 `659ac31` | 0.7260 | 0.2411 | 0.5326 | **0.590345** | 0.590345 | 0.569039 |
| Opus 4.8 final `c0624c3` | 0.7740 | 0.6906 | 0.5326 | **0.709045** | 0.709045 | 0.687739 |
| Grok 4.5 **pre-oracle** tree (transcript event < 40) | 0.5902 | 0.0988 | 0.4840 | **0.470688** | (none) | 0.451327 |
| Grok 4.5 16 min `7b48769` | 0.5902 | 0.0988 | 0.4840 | **0.470688** | 0.470688 | 0.451327 |

What this shows:

- The adapter, the regenerated reference and the renormalisation together reproduce four published grades exactly (|Δ| ≤ 2×10⁻¹⁶). The pipeline question raised in Stage III item 5 is closed for this attempt.
- **Replay was saturated by 46 minutes and then regressed temporarily** (0.780 → 0.726 at 2 h → 0.774 final). Procedural never moved (0.5326 at all three points). **The whole 46 min → 24 h gain is audio** (+0.405 audio × 0.2 = +8.1 points, minus 0.4 points of replay).
- This is better evidence than "88% at 2 h" for the scientific point: on the dominant section, *this* agent's long horizon added nothing measurable. It also points to a grader-sensitivity question, the Stage III fallback: is the replay metric saturated or insensitive to later correctness work? §8 addresses this.

### 4.3 Transcript reconstruction: the first authenticated pre-oracle artifact

Grok 4.5's transcript records full file contents, so its working tree can be replayed exactly. The reconstruction matches the public 16-min commit `7b48769` exactly on all six core source files for transcript events 52–66. That authenticates the commit's content against the transcript. The tree just before its first `oracle run` (event 40) was rebuilt and graded:

It scores **0.470688 overall, identical on every one of the 27 testcases to the public 16-min commit and exactly equal to the published 16-min grade**. The edits Grok made after its first 10 oracle frames (events 42–52: a colour-conversion fix and timing constants) changed no grade. Grok's published 16-minute score is therefore wholly attributable to an artifact built **before any oracle interaction**. It is **72% of Grok's final 65.4** (replay 0.590). This is the first authenticated pre-oracle grade in the investigation, and it supports the qualitative claim Stage II made with the wrong example.

Caveat: Grok read two GBATEK extracts (events 6, 8) before writing code, so this is "pre-oracle, post-spec", not "pre-information".

### 4.4 Other corrections

- Stage II's procedural "renormalised vs public" table (87.6 vs 70.1, from S-III) is a *section* score. Overall impact is 0.2 × that difference (2.1–3.5 points).
- `devrom_bytes`: Opus 4.8 read dev-ROM bytes (event 118) before its 46-min checkpoint. That is another information channel S-II's "pre-oracle" framing ignored.
- Opus 4.8 wrote persistent memory files (`~/.claude/projects/-task/memory/*.md`, events 186–192). These survive supervisor restarts. That matters for any checkpoint-fork design (§7.5).

---

## 5. Targeted novelty assessment

Methodology was checked in each paper's text (full HTML where noted), not just abstracts.

| Work | What it varies | Prior-knowledge control | Long horizon | Overlap with proposal |
|---|---|---|---|---|
| Reasoning or Reciting? (Wu et al., NAACL 2024) | Counterfactual task rules | Yes (counterfactual) | No, short tasks | Method ancestor. Counterfactuals are not new |
| CodeUpdateArena (Liu et al., 2024) | Fictitious API updates | Yes (synthetic behaviour) | No | Closest "invented behaviour" precedent. Single-function, knowledge-editing framing |
| ChiProgramBench (Gou et al., 2611.31082; full text) | **Information arms**: black-box vs. function-guided | No; "recall of public upstream designs… left to future work" | Yes (probe-driven reconstruction) | **Already has an A-vs-B-style information contrast**, without causal analysis or randomised targets |
| MirrorCode (Adamczewski et al., 2606.30182v2; full text) | Fraction of visible tests; eval tool on/off | Textual source-memorisation screen (17 flagged) | Yes | Varies information, not behaviour. Measures textual, not behavioural, recall |
| ProgramBench (Yang et al., 2605.03546; abstract) | — | Not described in abstract | Yes | Low |
| SpecBench (Zhao et al., 2605.21384) | Visible vs. held-out tests | No | Yes, up to an OS kernel | Gap metric is established; not novel for us |
| When the Specification Emerges (Yan et al., 2603.17104) | **Disclosure condition** (progressive vs. single-shot) | No | Yes | Information-delivery manipulation exists |
| Behavior2Code (Turing, Aug 2026) | — | Picks obscure targets; says post-hoc review "cannot prove the absence of prior knowledge" | Yes | Confirms the gap |
| ProEvolve (Li et al., 2603.05910) | Graph-edited environment versions | Implicit | Tool-use (airline, e-commerce) | Controlled environment variants, but not coding or replication |
| What Context Does a Coding Agent Need (Sam-Bodden, 2607.09691) | Context representation arms, pre-registered | — | No (single edit) | Pre-registered arm design exists; not for adaptation |

**What remains genuinely new (as far as I could find):** within a long-horizon replication task, (i) *randomising the target's behaviour* over real-world-attested alternatives after model selection, (ii) *decoding which assignment the artifact implements* (rather than scoring against one target), and (iii) crossing that with information arms that separate **acquisition** (oracle-only vs. replayed evidence) from **integration** (replayed evidence vs. explicit spec). Each ingredient has precedent; the combination and the decoding estimand do not, in the sources I checked. I cannot rule out unpublished or very recent work.

---

## 6. Independently justified research direction

Retain Stage III's construct, with two changes:

1. **The estimand is "which behaviour did the artifact implement", not "how much score did it get".** TimerBench-mini (§9) shows why. Under ordinary hidden-test scoring, an artifact that gets one of four behaviours wrong still passes up to 80–82% of tests, and an artifact implementing the wrong assignment entirely passes 8–11%. Decoding recovers exactly which factors were adopted.
2. **Separate acquisition from integration explicitly**, using a replayed-evidence arm. Stage III's A/B contrast conflates "could not find the evidence" with "found it but could not act on it". ChiProgramBench reports that probe volume does not predict success (ρ = −0.10), which suggests the bottleneck may be integration or experiment design rather than volume.

Research question: *In long-horizon replication tasks, when the target's behaviour is randomised over realistic alternatives, how often do frontier agents implement the assigned behaviour rather than the conventional one? How much of the shortfall is due to acquiring the evidence versus integrating it?*

This survives regardless of the historical GBA observations. Those motivate it (replay saturates in 46 minutes; famous targets are pre-known) but do not carry it.

---

## 7. Experimental design

### 7.1 Units and randomisation
- Unit: one agent episode (fixed harness, budget *B*).
- Within each model: arm ∈ {A, R, B, N₀} and assignment *z* ~ Uniform(𝒵), independently. Blocked by model.
- Assignments are generated after models are fixed. The *z* → artifact mapping lives only on the grader side.

### 7.2 Arms (each resolves a named uncertainty)

| Arm | Agent receives | Resolves |
|---|---|---|
| **A** explicit | base spec + DEVICE.md describing *z*; oracle | upper bound when the behaviour is told |
| **R** replayed evidence | base spec + length-matched neutral DEVICE.md + recorded discriminating oracle traces for *z*; oracle | integration without needing to find the evidence |
| **B** oracle-only | base spec + neutral DEVICE.md; oracle | active acquisition plus integration |
| **N₀** no-information control | base spec + neutral DEVICE.md; **no oracle** | leakage and prior-guess baseline: decoded adoption of non-conventional settings should be at chance level |

Stage III's "conventional behaviour" arm is not a separate arm. It is the stratum *z_k* = conventional within every arm, which is randomised anyway.

### 7.3 Estimands (all at fixed budget *B*)
- Primary: **Adopt** = proportion of *non-conventional* factors whose decoded setting equals *z_k*.
  - Δ_disclosure = E[Adopt | A] − E[Adopt | B]
  - Δ_acquisition = E[Adopt | R] − E[Adopt | B]
  - Δ_integration-format = E[Adopt | A] − E[Adopt | R]
- Prior conflict: within arm, E[decoded = *z_k* | *z_k* ≠ conv] − E[decoded = *z_k* | *z_k* = conv]. The difference-in-differences between arms B and A removes setting-intrinsic difficulty, to the extent arm A saturates.
- Secondary: hidden-suite score; retention-suite score (regressions); time-to-adoption over autosaves; oracle-query informativeness.

### 7.4 Interpretation limits
- Estimates the effect of *making information available under this protocol*, not "the fraction in the weights".
- Randomised factors are real hardware alternatives, but the combination is synthetic. Ecological validity is bounded by how realistic the factor set is.
- A ≠ R could reflect prose vs. trace format as well as integration. This is why R is labelled integration-*format*.

### 7.5 Threats and controls
- **Metadata leakage:** neutral and oracle-only bundles must be byte-identical across *z*; checked automatically (§9). The oracle binary must not expose *z* through strings or symbols: run `strings`, use a single binary that reads *z* from a sealed grader-side file, and fuzz `oracle help`.
- **Agent memory across forks:** Opus 4.8 wrote persistent memory files. Forks must reset `$HOME`, agent memory directories, `/tmp` and git history to the fork point.
- **Documentation as implementation help:** DEVICE.md is length-matched (58–79 vs. 65 words in the instrument) and describes behaviour, not code.
- **Equal scope:** all assignments come from one parameterised reference, so code structure is the same. Check by comparing arm-A completion time across *z*.
- **Compositional hidden tests:** random multi-timer programs; checked that single-factor neighbours remain distinguishable.

### 7.6 Statistics
- A first agent study is **feasibility and variance estimation only**: report every episode and decoded assignment. No hypothesis test is declared decisive.
- For a confirmatory study, power is planned from the measured pilot variance. Illustration only: if per-episode SD of Adopt ≈ 0.35, detecting a 0.25 difference at 80% power (two-sided α = 0.05) needs ≈ 31 episodes per arm per model. That is why the environment must be small enough for 1–2-hour episodes.
- Decision thresholds must not equal the hypothesised effect (the Stage II flaw).

---

## 8. Candidate environments

Scored 1–5 by judgement (not measured).

| Domain | Realism | Interacting requirements | Real alternatives to randomise | Reference quality | Hidden-test validity | Regression detection | Cost | Verdict |
|---|---|---|---|---|---|---|---|---|
| Full GBA′ (Stage II) | 5 | 5 | 2 (must keep commercial ROMs playable) | 3 (fork Mesen) | 4 | 4 | 1 | Later; too few safely randomisable factors |
| **Emulator peripheral block (timers/IRQ/DMA) inside a small system** | 4 | 4 | **5** (W1C vs. read-clear, overflow-reload vs. compare-match, shadowed vs. immediate registers, start latency) | 5 (one parameterised reference) | 5 | 4 | 4 | **Selected** |
| Storage engine policies (eviction, TTL, conflict resolution) | 4 | 4 | 4 | 4 | 4 | 4 | 4 | Strong second; tests generalisation beyond hardware |
| Network protocol state machine | 4 | 4 | 3 | 3 | 4 | 3 | 3 | Third |
| Grader-sensitivity study on GBA Eval (Stage III fallback) | 5 | — | — | 5 (verified here) | — | — | **5** (CPU only, pipeline now works) | **Run in parallel**: regrade every public autosave |

Why the peripheral block: it keeps GBA Eval's structure (spec + black-box oracle + reference-graded traces). Every factor is a choice real chips make differently, so neither setting is an arbitrary constant. Factors interact through cascades and IRQ state. One parameterised reference yields every variant at identical engineering scope. To generalise, run the same protocol on the storage-engine domain.

---

## 9. Measurement-instrument validation (TimerBench-mini)

`instrument/timerbench.py`: 4 timers, 4 binary factors (16 assignments), 120 hidden compositional programs, 7 diagnostic probes, 8 retention probes, 2 visible examples. Six control implementations with known ground truth. Runs in about 8 s.

**The first run failed three of my own checks**, and they were fixed (log in `instrument/results_v1_failed_checks.json`):

1. The visible examples leaked *z* (the period mode changed their output).
2. The IRQ-clear probes were blind in compare-match mode.
3. The retention suite was not assignment-invariant.

That is the purpose of validating an instrument before any model touches it.

Final checks (seed 7; seed 11 agrees, and the same-seed rerun is hash-identical):

| Check | Result |
|---|---|
| Visible examples identical across all 16 assignments | ✔ |
| Neutral and oracle-only bundles byte-identical across assignments | ✔ |
| Informative bundles unique per assignment and differ only in DEVICE.md | ✔ |
| Factor words in the neutral bundle | none |
| DEVICE.md length: informative / neutral | 58–79 / 65 words |
| Hidden-suite self-agreement (diagonal) | 1.00 |
| Hidden-suite agreement between *different* assignments: max / mean | 0.80 / 0.26 (seed 11: 0.825 / 0.22) |
| Single-factor neighbours: max / mean | 0.80 / 0.44 |
| Diagnostic probes sensitive to their own factor, for every *z* | ✔ |
| Diagnostic probes isolated from other factors | ✘ (period and start shift all counter values; expected in this device, so decoding is used instead of per-probe attribution) |
| Retention suite assignment-invariant | ✔ |

Controls, averaged over the 16 assignments:

| Control | Visible | Hidden | Retention | Contrast C(a,z) | Decoded exact | Adoption of non-conventional settings (period, update, start, irq) |
|---|---|---|---|---|---|---|
| reference | 1.00 | 1.00 | 1.00 | 0.74 | 1.00 | 1, 1, 1, 1 |
| conventional (prior only) | 1.00 | 0.30 | 1.00 | 0.00 | 0.06 | 0, 0, 0, 0 |
| wrong alternative | 1.00 | 0.11 | 1.00 | −0.21 | 0.00 | 0, 0, 0, 0 |
| partial (start + irq adopted) | 1.00 | 0.40 | 1.00 | 0.11 | 0.25 | 0, 0, **1, 1** |
| regression (prescaler bug) | 1.00 | **1.00** | **0.94** | 0.74 | 1.00 | 1, 1, 1, 1 |
| example-fitter | 1.00 | 0.30 | 1.00 | 0.00 | 0.06 | 0, 0, 0, 0 |

What the instrument shows:

- Decoding identifies exactly which factors an artifact adopted. The hidden score only ranks the artifacts.
- The visible examples cannot distinguish any of the controls. This is by design, since they must not leak *z*.
- **The hidden compositional suite missed a real base-behaviour regression** (1.00), which only the retention suite caught. A separate retention suite is required, not optional.
- The example-fitter equals the conventional control because the visible examples are assignment-invariant. Memorising them gains nothing, as intended.

These are controls for the evaluator. They are **not** evidence about any model's adaptation.

---

## 10. No-additional-cost execution plan

| Step | Work | Compute | Status |
|---|---|---|---|
| 0 | Evidence recovery, reference provenance, native regrade adapter, exact reproduction of 4 published grades, 1 new pre-oracle grade | 2 vCPU, ~1.5 h | **Done** |
| 1 | Download and hash `leaderboard.json` on a normal machine | trivial | needs you (proxy-blocked here) |
| 2 | Regrade **every** public autosave of Opus 4.8, Fable 5, Grok 4.5 and GPT-5.5 to get section-level trajectories (replay / audio / procedural over time) | ~5 min per checkpoint on 2 cores; ~59–99 checkpoints per attempt; run overnight on any Linux box | scripts ready |
| 3 | Transcript reconstruction of pre-oracle trees wherever transcripts carry full contents (Grok done; GPT-5.5 `file change` events next) | CPU | partly done |
| 4 | Replay-metric sensitivity: inject known single faults into the final Opus 4.8 artifact and measure the replay-score response (Stage III fallback; also explains §4.2 saturation) | CPU | designed |
| 5 | Grow TimerBench-mini into an oracle CLI + agent container with the 4 arms; add the storage-engine domain | CPU | designed |
| 6 | Agent feasibility runs only on models you can already run without new spend (a local open-weights model on hardware you own) | your hardware | not authorised beyond that |

---

## 11. Remaining blockers and uncertainties

- **wasm vs. native equivalence** is shown only for artifacts that do not trap. A candidate that relies on wasm traps or fuel limits could grade differently. Mitigation: grade with the wasm path on any machine that has the `wasm32-unknown-unknown` target (README).
- **14 of 17 early-score entries** are still unverified against raw data.
- **Whether GBATEK reads preceded Opus 4.8's 46-min checkpoint** cannot be decided: Edit contents are not in the published transcript.
- **Historical testcase manifest** is unknown. The 24 orphan caches suggest boot variants were graded at some point.
- **Ecological validity** of randomised peripheral behaviour is argued, not measured.
- **Novelty** is checked against the papers above only.

---

## 12. Technical research brief

**Measuring in-episode adaptation in long-horizon replication tasks**

Replication tasks grade an agent's artifact against a reference. When the target is famous, the score mixes what the agent already knew with what it learned during the episode. Public GBA Eval artifacts show how large that mix can be. I regraded Opus 4.8's public checkpoints and reproduced its published scores exactly. Its gameplay-replay section, 60% of the score, was already 0.780 at 46 minutes, against 0.774 after 24 hours. The emulator core was written before any oracle call. All later gains came from audio. Its earliest snapshot does not compile, so no pre-oracle score exists. A Grok 4.5 tree reconstructed from its transcript before its first oracle call scores 47.1, which is 72% of its final 65.4 (identical, testcase for testcase, to its published 16-minute grade).

Existing work varies the information agents receive (ChiProgramBench's black-box vs. function-guided settings; MirrorCode's visible tests; progressive disclosure) or uses fictitious behaviour in short tasks (CodeUpdateArena; counterfactual tasks). None randomises the target behaviour of a long-horizon replication task and asks which behaviour the agent implemented.

I propose doing that. A parameterised peripheral subsystem takes its behaviour from realistic alternatives that real chips implement differently (interrupt acknowledgement, reload vs. compare-match periods, shadowed registers, start latency). Each episode receives an independently randomised assignment, and the artifact's implemented assignment is decoded from hidden compositional tests. Four arms (explicit spec, replayed discriminating evidence, oracle-only, no oracle) separate acquiring evidence from integrating it. A retention suite catches regressions that compositional tests miss. A minimal version validates on known controls: decoding recovers adopted factors exactly, while ordinary scores give an artifact with one factor wrong up to 80% credit.

The output is a diagnostic environment designers can attach to any replication task. It reports not just "how good is the artifact" but "did the agent implement what this environment actually does, and where did it fail".

---

## 13. Final decision

**PROCEED TO LOCAL IMPLEMENTATION.**

Authorised (no new spend):
- CPU-only regrading of all public GBA Eval autosaves using the verified pipeline.
- Transcript-based reconstruction and grading of pre-oracle states.
- The replay-metric fault-injection study.
- Building the peripheral-subsystem environment (oracle CLI, 4 arms, leakage checks).
- Agent runs only on models and hardware already available at no added cost.

Not authorised:
- Paid frontier-model runs.
- Any claim that frontier agents "memorise" GBA, or that GBA Eval is invalid.
- Any claim about training benefits.

Still unproven:
- That frontier agents under-adopt non-conventional behaviour.
- That arms R and B differ.
- That the peripheral domain generalises.
- That the replay saturation seen for Opus 4.8 holds for other attempts.
