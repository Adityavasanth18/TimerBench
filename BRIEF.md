# Do coding agents implement what the environment specifies, or what they already know?

*Research brief, December 2026. TimerBench 2.2 (reference tb-ref-2.0.0, specification tb-spec-2.1.0, harness tb-exec-2.1.0, suites tb-suites-2.1.0, environment tb-env-2.2.0). No experimental model runs yet.*

## The question

Replication tasks ask an agent to rebuild existing software from documentation, tests or an oracle. If the target is a well-known system, two things feed into what the agent writes: what the environment tells it, and what the model already knows. A task score mixes the two together. I want to measure, for a given agent, how closely its implementation follows environment-specific information when that information departs from a familiar default. I also want to know whether that changes when the system is named as a familiar one, and whether it matters if the information is stated outright, shown as recorded traces, or left to be discovered through an oracle.

I came to this while regrading public GBA Eval checkpoints. I rebuilt Grok 4.5's code from its transcript as it stood just before its first call to the reference emulator. In the native regrade it scored 47.1, against a published final score of 65.4, and at that point it had read two short specification extracts. That is a single trajectory, and general competence explains it just as well as memorisation does. It is why I started asking the question. It isn't evidence for an answer.

## What existing work covers

Conflict between context and memory in code generation is already documented. Models keep emitting outdated library calls even when updated documentation is in context ([arXiv 2604.09515](https://arxiv.org/abs/2604.09515)), and changing a familiar convention exposes reliance on memorised conventions (Wu et al., *Reasoning or Reciting?*, NAACL 2024). Among replication benchmarks, ProgramBench ([arXiv 2605.03546](https://arxiv.org/abs/2605.03546), §4.1) requires a different implementation language to reduce direct reproduction of memorised source code, and its scores did not fall uniformly across models. MirrorCode screens its targets for textual memorisation of source code, which is different from familiarity with how a program behaves. ChiProgramBench varies the information given but leaves recall of public designs as a confound. CTE-Bench ([arXiv 2609.36647](https://arxiv.org/abs/2609.36647)) asks models to predict how a changed stateful service responds.

What I want to do differently is randomise the target's behaviour in an implementation task, then decode which setting the finished artifact implements. My search of related work was targeted rather than systematic, so I'm not claiming priority or novelty. Switching language can limit direct code copying, but the model still knows how the target behaves.

## Proposed measurement

TimerBench is a small cycle-accurate peripheral. Four of its behaviours are each randomised between two settings: how the period is defined, when reload writes take effect, start latency, and how interrupt flags are cleared. That gives 16 assignments, and everything else is specified identically in every condition. A decoder on the grader's side runs hidden probe programs, chosen so that their reference outputs under the two settings of one behaviour never coincide, whatever the other three behaviours are set to. Each output votes for one setting or for neither, and the decoder abstains when there are too few votes or they conflict. Probes are regenerated for each episode and exclude every program shown to the agent. A separate retention suite checks shared functionality and is never decoded. It does overlap with the visible examples: 5 exact and 23 canonical overlaps across 21 seeds.

My first score credited the agent for adopting non-default settings. That was a mistake, because a constant implementation of every non-default setting scores perfectly on all 15 assignments that contain one. I now score each behaviour by signed agreement: +1 if the decoded setting matches the assignment, −1 if it is the other setting, and 0 if the decoder abstains. Assignments are drawn from all 16 in complementary pairs. With random assignment, the expected score is the effect of the assignment on the decoded setting. For one behaviour with settings a and b, assigned setting z and decoded setting d:

E[t] = ½[P(d=a | z=a) − P(d=a | z=b)] + ½[P(d=b | z=b) − P(d=b | z=a)].

This is zero when the distribution of decoded outcomes doesn't depend on the assignment. Within a pair, identical decoded outcomes cancel exactly; that is enough for the aggregate to cancel, but the aggregate can cancel without it. If decoder errors or abstentions depend on the assignment, they bias the score, so every submission also gets a blind human assessment. Counterbalancing and signed agreement are standard tools. I'm applying them to behaviour measured directly from what an agent built.

## What the preliminary work shows so far

Everything so far tests the instrument. None of it tests agents.

After calibration I froze the decoder's thresholds. Two evaluations on fresh seeds then gave no false attributions, under the existing control labels, in 33,760 factor decisions. These covered 28 families of adversarial synthetic implementations: lookup tables of the disclosed evidence, random and malformed output, crashes, and partial, contradictory and per-instance-inconsistent code. The decisions share implementations and seeds, so they aren't independent reliability trials. One known weakness is that an implementation that picks the right setting but has a bug in it can still get credit, which happened in 243 factor decisions across the two held-out evaluations.

An implementation written in a separate session, from the specification alone, agrees with the reference on 23,872 runs. But the reference, the controls and that second implementation were all written by an AI model (Claude), the second implementation by the same model family. So the agreement checks don't amount to independent authorship, and no code from a model under test has been decoded yet.

On hardware grounding, every assignment includes at least one hardware-inspired setting, and four include a setting I couldn't find on any real device. No assignment corresponds to a documented device.

On statistics, the sign-flip test addresses the sharp null that no episode responds to its assignment. The t lower bound I proposed adding isn't sufficient for general weak-null inference with eight pairs; the [audit addendum](docs/decisions/PUBLICATION_AUDIT.md) documents a zero-mean counterexample. Two gates from a targeted re-test are still formally failed. Before Phase 1, the confirmatory rule for average effects has to be revised, and its error control and power established.

The biggest risk is that the measurement doesn't discriminate. Agents may follow explicitly stated deviations almost every time, which would leave agreement near its maximum in every condition. I don't know yet whether that happens. And even near-maximal agreement in short completions wouldn't rule out failures that build up over long sessions.

## Smallest next experiment

An identity-framing pilot: 32 single completions with no tools. The 16 assignments, in 8 complementary pairs, are crossed with two framings that differ in a single sentence naming the system, either "the Game Boy Advance timer unit" or a fictional "K7 timer unit". The full technical specification is the same in both. All 32 submissions are assessed blind before the targets and decoder outputs are revealed.

The contrast I care about is on the three behaviours that GBA documentation covers. If agreement is lower under the GBA framing and the errors pull toward GBA behaviour, that is a framing effect. It would fit reliance on memorised knowledge without proving it; separating the two would need a second familiar system with different conventions. High agreement under both framings would tell me something about these sampled completions, but wouldn't show that no effect exists. If the decoder fails on model-written code, fixing the instrument comes before anything else.

## Two questions I'd value your view on

1. Have you seen agents in replication environments implement behaviour they remember over behaviour the environment specifies? If so, would you trust a measurement that perturbs the target and decodes which version was built, or does the perturbation change the task too much to tell you anything about the original environment?

2. Where would you expect a familiar-system effect to show up in current agents: when the specification is first read, or later, as the code grows and context gets summarised? The answer decides whether the first real study should use single completions or long sessions.
