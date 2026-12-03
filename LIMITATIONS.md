# Limitations and open issues

This is the full list as of TimerBench 2.2. For each item: what is wrong or unknown, why it matters,
and what would settle it. The decision records in `docs/decisions/` have the original classification.

## Nothing has been measured on agents

No model has been run as an experimental subject. All implementations evaluated so far were
developed as part of this project using the same AI assistant (Claude): the reference, a second
implementation, a third written in a separate session, and 28 synthetic control families. That a decoder reads these correctly
says little about code from a model under test, which can fail in ways I did not think to write
controls for. The proposed pilot and the Phase 0 feasibility study exist to find this out. Their
assessment is blind, because the decoder cannot check itself.

The study may also fail to discriminate. If agents implement explicitly stated deviations almost
every time, agreement will be near its maximum in every condition, and the measurement will separate
nothing. I do not know whether this happens. High agreement under both framings in the pilot would be
limited evidence about those sampled completions, not evidence that no framing effect exists.

## What the score can and cannot show

* The score measures the effect of the assignment on the *decoded* setting. Reading that as an effect
  on the implemented behaviour needs the blind assessment.
* Exact cancellation within a complementary pair needs identical decoded outcomes. The aggregate can
  cancel without that. Its expectation is zero when decoded outcomes do not depend on the assignment.
  Decoder errors or abstentions that do depend on the assignment can bias the score in either
  direction. `tests/` has an example where they produce a score of 0.5 with no correct implementation.
* A framing effect in the pilot would be consistent with reliance on memorised knowledge, but would
  not show it. Separating the name from the knowledge behind it needs a second familiar system whose
  conventions differ.

## Decoder

* **Lenient credit inside a behaviour.** A behaviour is credited when at least 30% of its probes match
  the assigned setting and none match the other. An implementation that chooses the right setting but
  has a bug inside it is still credited: 113 and 130 such decisions in the two held-out evaluations.
  None of these is a false attribution, but credit does not mean a faithful implementation. The
  measure meant to separate the two (now called `nc_diag_unanimous_and_cond_retained`) failed its gate,
  and a preflight counterexample shows it is not full fidelity either. Phase 0 therefore reports
  tracking, diagnostic consistency, compositional correctness and retention separately, with no
  composite.
* **Two prespecified gates remain formally failed** (Addendum 2: G5″ and G7′). Both failed only through
  3 false regression flags on a clean control that did not reproduce. A later, narrower test under
  induced load passed (Addendum 3) after the harness switched to CPU-time limits. A full re-run of
  Addendum 2 is required before any confirmatory study.
* **Fixes whose test failed.** After G7 failed, two fixes went into 2.1: a corrected activity rule for
  one control defect (`compare_event_on_wrap`, which removed 7 label errors), and interrupt-flag
  write-then-read sequences in conditional retention (for the one genuine miss, a clearing defect that
  seed 401's programs never exercised). The diagnostic probes were not changed. Addendum 2 was the
  prespecified test of these fixes, and it is the test that formally failed.
* **Retention overlaps the visible examples.** The invariant retention suite does not exclude the four
  visible example programs: 5 exact and 23 canonical overlaps across 21 seeds. Retention is never used
  for decoding, so the score is unaffected, but retention is slightly inflated. The fix is to exclude
  visible programs in `suites.retention()`. Not applied, because the instrument is frozen.
* **Oracle timing channel.** Untested. An agent could in principle time oracle calls to learn
  something about the assignment. I see no obvious dependence, but have not measured it.

## Ground truth

* The separately written implementation came from the same model family as the reference. Agreement on
  23,872 runs and 24 hand-derived cases shows the code matches the text as that family reads it. A
  shared misreading would not show up. An implementation by a person, or by a different model family,
  would address this.
* The 24 audit cases were derived from the specification by hand in the same project. They are the
  only check that does not go through an implementation.
* The separately written implementation's author listed 13 behavioural ambiguities, and resolved all
  of them the way the reference does. Twelve are now written into the specification (2.1.0, behaviour
  unchanged). The thirteenth is a redundant sentence. An agent could still resolve some point I have
  not noticed differently, and a mismatch of that kind would look like an implementation error.

## Hardware grounding

No assignment as a whole corresponds to a documented device. Settings are labelled vendor, community,
inspired or synthetic (`docs/PROVENANCE.md`). Both start-latency settings and clear-on-read are
"inspired": my interpretations or composites of documented behaviour. Immediate reload in overflow
mode is synthetic: I could not find it on any device. All 16 assignments contain inspired settings;
4 also contain a setting classified as synthetic, leaving 12 with weakest provenance 'inspired'. The GBA's own timer start latency is not documented, and emulators
disagree. Two vendor citations (ARM SysTick, ATmega328P CTC) could not be re-read directly. Section
numbers in ST manuals change between revisions and need checking against the cited revision.

## Statistics and power

* The planned sign-flip test is exact only for the sharp null (no episode responds to its assignment),
  and is valid only because pair orientation is randomised. Under a weak null with skewed effects it
  rejected 17.1% of the time. A further counterexample shows that the proposed combination of the
  sharp-null test and t lower bound can also exceed the nominal false-positive rate under a weak null.
  The rule is on hold; see `docs/decisions/PUBLICATION_AUDIT.md`.
* A revised average-effect method needs justified error control and power analysis before Phase 1.
* The power analysis is sensitive to abstention and build-failure rates on real agent code, which are
  unknown.

## Infrastructure

* The sandbox needs root and Linux namespaces (`unshare -n -m -p`, `setpriv`). It has been tested only
  on my development host. Other hosts need the list of world-writable directories in the sandbox
  re-checked, and `env/preflight.py` must pass on the deployment host.
* Untrusted code runs in the harness's interpreter. Tampering with the result protocol is detected and
  sent to manual review, not prevented. Running each program in a fresh child process is the stronger
  design, listed for Phase 1.
* Graded code sees hidden program inputs, though never expected outputs. Grading is allowed only
  after an episode is closed, so nothing can be carried back into the workspace.
* No model client exists. `env/harness_interface.py` defines the interface, and the harness has to be
  written and frozen before Phase 0. Choosing the model, harness and host is still open.

## Scope

One small peripheral, four binary behaviours. Nothing here says how the measurement behaves on large
systems, on behaviours that interact more, or on tasks where the familiar version is a whole program
rather than a timer convention. A second environment is future work.

## Historical evidence (Stage IV)

* The GBA Eval regrading used a native build of the grader, not the upstream WebAssembly path, which
  could not be built here. Grades are native-path reproductions only.
* The leaderboard values used for comparison were transcribed from the website. The raw leaderboard
  file could not be fetched, and 14 of 17 early-score entries were never verified.
* The Grok 4.5 observation is one trajectory, and is equally consistent with general competence. It
  motivated the question; it is not evidence of memorisation.
