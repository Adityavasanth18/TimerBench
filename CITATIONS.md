# References and third-party material

## Related work cited in the README and brief

Where the README or brief says something specific about a paper, that point was checked against the
paper's text during the project, with the AI assistance described at the end of this file. The search
for related work was targeted, not a systematic review, so there may be relevant work I missed.

* Wu et al., "Reasoning or Reciting? Exploring the Capabilities and Limitations of Language Models
  Through Counterfactual Tasks", NAACL 2024 (arXiv 2307.02477). Changing a familiar convention to
  expose reliance on memorised conventions.
* The study of library API evolution in code generation, arXiv 2604.09515. Models keep producing outdated
  calls even when updated documentation is in context.
* "That's Deprecated!", arXiv 2510.19116. Deprecated API usage in code generation.
* CodeUpdateArena (Liu et al., 2024). Fictitious API updates for single functions; the closest
  precedent I know of for invented behaviour.
* Yang et al., ProgramBench, arXiv 2605.03546, §4.1 ("Different-language constraint"). Requiring a
  different implementation language to reduce direct reproduction of memorised code. Scores did not fall
  uniformly: the two Claude Opus models dropped, the GPT models rose by 4.2%, and the others stayed
  roughly the same. Python's share of submissions rose from 36% to 51%.
* Adamczewski et al., MirrorCode, arXiv 2606.30182v2. Varies the fraction of visible tests and tool
  access. Screens targets for textual memorisation of source code; 17 were flagged.
* Gou et al., ChiProgramBench, arXiv 2611.31082. Black-box and function-guided reconstruction
  settings. Leaves recall of public upstream designs as a confound for future work (§VI).
* CTE-Bench, arXiv 2609.36647. Predicting how a changed stateful service responds; scores predictions,
  not implementations.
* Other work I compared against during the project (`history/stage4_gba_eval/REPORT.md`, §5): SpecBench
  (arXiv 2605.21384), "When the Specification Emerges" (arXiv 2603.17104), ProEvolve (arXiv 2603.05910),
  "What Context Does a Coding Agent Need" (arXiv 2607.09691), Behavior2Code, EvoCode-Bench,
  SlopCodeBench and SWE-EVO.

## Hardware documentation behind the randomised settings

`docs/PROVENANCE.md` says which setting each source supports and how strongly.

* GBATEK, https://problemkaputt.de/gbatek.htm (community reference for the Game Boy Advance).
* Pan Docs, timer and divider registers, https://gbdev.io/pandocs/Timer_and_Divider_Registers.html
* ST RM0008 (STM32F101xx–STM32F107xx reference manual),
  https://www.st.com/resource/en/reference_manual/cd00171190-stm32f101xx-stm32f102xx-stm32f103xx-stm32f105xx-and-stm32f107xx-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf
  Section numbers change between revisions.
* ST AN5990, cross-series timer overview,
  https://www.st.com/resource/en/application_note/an5990--sr5-e1-line--cross-series-timer-overview-stmicroelectronics.pdf
* Intel 8254 programmable interval timer data sheet, https://www.scs.stanford.edu/23wi-cs212/pintos/specs/8254.pdf
* TI/National PC16550D UART data sheet (clear-on-read status registers),
  https://media.digikey.com/pdf/Data%20Sheets/Texas%20Instruments%20PDFs/PC16550D.pdf
* Microchip ATmega328P data sheet (CTC mode),
  https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7810-Automotive-Microcontrollers-ATmega328P_Datasheet.pdf
  and Microchip online documentation,
  https://onlinedocs.microchip.com/oxy/GUID-0265987E-0E72-4A61-BC22-821E491C6E08-en-US-2/GUID-18F642B0-D991-4917-80D1-8A1512BBAA05.html
  Not re-read directly in Stage V-B.
* ARM Cortex-M3 SysTick, https://support.arm.com/documentation/dui0497/a/Bhccbfia (not re-read directly
  in Stage V-B).
* NanoBoyAdvance release notes, https://github.com/nba-emu/NanoBoyAdvance/releases (only as evidence
  that emulators disagree about GBA timer start latency).

## Third-party code and data

* **GBA Eval** (Mechanize, Inc.), https://github.com/mechanize-work/gba-eval, commit `e39dc39`. It is
  multi-licensed: MIT for the harness and specification, GPL-3.0 for the Mesen reference emulator,
  per-ROM licences for the corpus. Nothing from it is copied here, except that
  `history/stage4_gba_eval/grading/main_rs_native_adapter.patch` is a diff against MIT-licensed harness
  files and so contains some of their lines. The MIT notice is included next to it
  (`LICENSE-MIT-gba-eval`). `native_candidate.rs` is new code written for the regrading.
* **GBA Eval attempts** (mechanize-work/gba-eval-attempts and the per-model attempt repositories). No
  licence is stated, so nothing from them is redistributed: no transcripts, no model-written code, no
  command text. `history/stage4_gba_eval/derived/` holds only counts, event indices and timestamps
  computed from them, and `grading/results/` holds the scores I computed for four public checkpoints and for the
  reconstructed pre-oracle Grok 4.5 code.
* **gba-eval.com leaderboard.** No licence is stated. My transcription of it is not included.

## How this work was produced

I used an AI assistant (Claude, by Anthropic) throughout. It wrote most of the code, the reference and
control implementations and most of the documentation, and ran the validations, while I set the
questions, made the decisions and reviewed the results. The separately written implementation in
`controls/independent_author/` was produced by the same assistant in a separate session that saw only
the specification.
