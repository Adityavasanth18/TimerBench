# Do coding agents implement what the environment specifies, or what they already know?

*Research brief, December 2026. TimerBench 2.2 (reference tb-ref-2.0.0, specification tb-spec-2.1.0,
harness tb-exec-2.1.0, suites tb-suites-2.1.0, environment tb-env-2.2.0). No experimental model runs yet.*

## The question

Replication tasks ask an agent to rebuild existing software from documentation, tests or an oracle.
When the target is a well-known system, the implementation reflects two sources: what the environment
says, and what the model already knows. A task score does not separate them. I would like to measure,
for a given agent, how far its implementation follows environment-specific information when that
information departs from a familiar default. I also want to know whether this depends on the system
being named as a familiar one, and on whether the information is stated, shown as recorded traces, or
has to be discovered through an oracle.

The question came out of regrading public GBA Eval checkpoints. Grok 4.5's code, rebuilt from its
transcript as it stood just before its first call to the reference emulator, scored 47.1 in the native regrade, compared with the published final score of 65.4. By then it had read two short specification extracts. That is one trajectory, and it is equally
consistent with general competence. I take it as the reason to ask the question, not as evidence of
memorisation.

## What existing work covers

Context-versus-memory conflict in code generation is documented. Models keep emitting outdated library
calls even with updated documentation in context
([arXiv 2604.09515](https://arxiv.org/abs/2604.09515)). Changing a familiar convention exposes reliance
on memorised conventions (Wu et al., *Reasoning or Reciting?*, NAACL 2024). Among replication benchmarks,
ProgramBench ([arXiv 2605.03546](https://arxiv.org/abs/2605.03546), §4.1) requires a different
implementation language to reduce direct reproduction of memorised source code. Its scores did not fall uniformly across models.
MirrorCode screens its targets for textual memorisation of source code, which is a different thing from
familiarity with behaviour. ChiProgramBench varies the information given, but leaves recall of public
designs as a confound. CTE-Bench
([arXiv 2609.36647](https://arxiv.org/abs/2609.36647)) asks models to predict how a changed stateful
service responds. The proposed distinction here is to randomise target behaviour in an implementation task and decode
which setting the resulting artifact implements. The related-work search was targeted, not systematic;
I do not claim priority or established novelty. A language switch can constrain direct code copying,
but it does not remove knowledge of how the target behaves.

## Proposed measurement

TimerBench is a small cycle-accurate peripheral with four behaviours, each randomised between two
settings: the period definition, when reload writes take effect, start latency, and interrupt-flag
clearing. That gives 16 assignments. Everything else is specified identically in all conditions. A
grader-side decoder runs hidden probe programs whose reference outputs under the two settings of one
behaviour never coincide, whatever the other behaviours are set to. Each output votes for a setting or
for neither, and the decoder abstains when votes are few or conflicting. Probes are regenerated per
episode and exclude every program disclosed to the agent. A separate retention suite, which checks
shared functionality and is never decoded, does overlap the visible examples: 5 exact and 23 canonical
overlaps across 21 seeds.

My first score credited adoption of non-default settings. That was a mistake: a constant implementation
of every non-default setting scores perfectly on all 15 assignments that contain one. I now use signed
agreement per behaviour: +1 if the decoded setting matches the assignment, −1 if it is the other
setting, 0 if the decoder abstains. Assignments are drawn from all 16 in complementary pairs. Under
random assignment the expected score is the effect of the assignment on the decoded setting. For one
behaviour with settings a and b, assigned setting z and decoded setting d:

E[t] = ½[P(d=a | z=a) − P(d=a | z=b)] + ½[P(d=b | z=b) − P(d=b | z=a)].

This is zero when the distribution of decoded outcomes does not depend on the assignment. Within a pair,
identical decoded outcomes cancel exactly. That is sufficient but not necessary for aggregate
cancellation. Decoder errors or abstentions that depend on the assignment would bias the score, which
is why every submission also gets a blind human assessment. Counterbalancing and signed agreement are
standard tools; the contribution, if there is one, is applying them to behaviour decoded from code
written over long tasks.

## What the preliminary work shows, and does not

All results so far concern the instrument, not agents.

* **Decoder precision.** Thresholds were frozen after calibration. Two evaluations on fresh seeds then
  produced no false attributions under the existing control labels in 33,760 factor decisions, across 28 families of adversarial
  synthetic implementations: lookup tables of the disclosed evidence, random and malformed output,
  crashes, and partial, contradictory and per-instance-inconsistent code. These decisions share
  implementations and seeds; they are not independent reliability trials.
* **Agreement with the specification.** An implementation written in a separate session from the
  specification alone agrees with the reference on 23,872 runs.
* **What the authorship means.** The reference, the controls and that second implementation were all
  written by an AI model (Claude), the latter by the same model family. So the agreement checks are not
  independent authorship, and no code from a model under test has been decoded.
* **Known weakness.** Implementations that choose the right setting but contain a bug in it can still
  receive credit (243 factor decisions across the two held-out evaluations).
* **Hardware grounding.** Every assignment includes at least one hardware-inspired setting, and four
  include one I could not find on any real device. No assignment corresponds to a documented device.
* **Statistics.** The sign-flip test addresses the sharp null that no episode responds to its assignment.
  The proposed additional t lower bound is not sufficient for general weak-null inference with eight
  pairs; a zero-mean counterexample is documented in the [audit addendum](docs/decisions/PUBLICATION_AUDIT.md).
* **Open gates.** Two gates from a targeted re-test remain formally failed. The confirmatory average-effect
  rule must be revised and its error control and power established before Phase 1.

The most serious risk is that the measurement does not discriminate. Agents may implement explicitly
stated deviations nearly always, leaving agreement near its maximum in every condition. I do not know
whether that happens. Near-maximal agreement in short completions would also not rule out failures that
build up over long sessions.

## Smallest next experiment

An identity-framing pilot: 32 single completions, no tools. The 16 assignments in 8 complementary pairs
are crossed with two framings that differ only in one sentence naming the system, "the Game Boy Advance
timer unit" or a fictional "K7 timer unit". The full technical specification is identical in both. All
32 submissions are assessed blind before targets and decoder outputs are revealed.

The contrast of interest is on the three behaviours for which GBA documentation exists. Lower agreement
under the GBA framing, pulling toward GBA behaviour, would be a framing effect: consistent with reliance
on memorised knowledge, not proof of it. Telling the two apart would need a second familiar system with
different conventions. High agreement under both framings would be limited evidence about these sampled
completions, not evidence that no effect exists. Decoding failures on model-written code would mean
fixing the instrument before anything else.

## Two questions I would value an answer to

1. Have you seen agents in replication environments implement remembered behaviour over behaviour the
   environment specifies? If so, is perturbing the target and decoding which version was built a
   measurement you would trust, or does perturbation change the task too much to be informative about
   the original environment?
2. Where would you expect a familiar-system effect to show up in current agents: when the specification
   is first read, or later, as code grows and context is summarised? The answer decides whether the
   first real study should use single completions or long sessions.
