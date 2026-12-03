# History

`v1_instrument/` is the first TimerBench (Stage IV). It is kept because `tests/test_v1_defects.py`
checks that three defects found in it by review still fail there: the decoder always returned an
answer, the reference cache was keyed by suite name, and disclosed evidence was reused for decoding.
Its results files are the original runs.

`stage4_gba_eval/` is the GBA Eval regrading work that started the project. `REPORT.md` is the report as
written at the time; some of its conclusions were revised later (see `docs/decisions/`). It used
mechanize-work/gba-eval (MIT for the harness; the Mesen reference emulator is GPL-3.0) and the public
attempts in mechanize-work/gba-eval-attempts. The adapter and patch in `grading/` are mine and modify
MIT-licensed harness code. The chronology files in `derived/` are summaries computed from public
transcripts (event counts, event indices and timestamps). The command snippets the originals contained
were removed here, because the attempts repository states no licence; the originals are in the private
archive. Transcripts,
model-written emulator code, the transcribed leaderboard and LFS pointers are not included; see
`EXCLUDED.txt` at the repository root.

The regrading used a native build, not the upstream WebAssembly grader. The leaderboard values it was
compared with were transcribed from the website because the raw file could not be fetched, and most
early-checkpoint entries were never verified.
