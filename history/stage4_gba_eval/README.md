# Stage IV package — GBA Eval reconciliation, evidence recovery, instrument validation

Start with `REPORT.md`, which contains all 12 deliverables and the final decision. `PROGRESS.md` lists what is done, what is partial, and what is blocked.

## Contents

| Path | What it is |
|---|---|
| `REPORT.md` | Verdict, disagreement ledger, corrected findings, novelty, design, environment comparison, instrument results, plan, blockers, brief, decision |
| `evidence/MANIFEST.md` | Primary sources: repo URLs + HEAD SHAs, transcript SHA-256s, key-file hashes, built-artifact hashes |
| `evidence/attempts_submodule_manifest.txt` | The 20 attempt-repo SHAs pinned by `gba-eval-attempts` |
| `evidence/lfs_pointers/` | The 51 original Git LFS pointer files for `corpus/reference-cache` (oids = SHA-256 of the real caches) |
| `evidence/regenerated_refcache_sha256.txt`, `refcache_provenance.txt` | Hashes of the 27 caches regenerated here; all 27 equal their LFS oids |
| `evidence/leaderboard_transcribed.json` | Field-level **transcription** of the public leaderboard (raw file not downloadable from this sandbox) |
| `derived/*_chronology.json` | First use of each information channel per attempt (Opus 4.8, Fable 5, GPT-5.5, Grok 4.5) |
| `derived/grok_16m_reconstruction.json` | Transcript events whose reconstructed tree equals Grok's public 16-min commit |
| `derived/procedural_normalization.txt` | Arithmetic showing published scores use renormalised procedural weights |
| `grading/results/*/summary.json` (+ per-testcase JSON) | New grades of 5 artifacts; `grading/grade_summaries.json` compares them with published values |
| `grading/native_candidate.rs`, `grading/main_rs_native_adapter.patch` | The only change to the grader: load a native `.so` candidate instead of wasm (scoring untouched) |
| `scripts/` | Transcript parser, chronology, tree reconstruction, native build, grade summariser, normalisation check |
| `stats/decision_rule_power.py` + output | Monte Carlo of the Stage II pilot's *actual* decision rules (200k reps/cell) |
| `instrument/timerbench.py` + results | TimerBench-mini measurement-instrument validation (seeds 7 and 11; the v1 run whose checks failed is kept) |

## Reproduce

Linux or WSL2, Python 3.10+, Rust (stable), git. No paid services.

```bash
# 0. Sources (git reads only)
git clone https://github.com/mechanize-work/gba-eval.git && git -C gba-eval checkout e39dc39
for r in claude-opus-4-8 claude-fable-5 gpt-5-5 grok-4-5; do
  git clone https://github.com/mechanize-work/gba-eval-attempt-$r.git att-$r; done

# 1. Chronology (no execution of agent code)
python3 -I scripts/parse_transcript.py att-claude-opus-4-8/transcripts/transcript.html opus48_events.jsonl
python3 -I scripts/chronology.py opus48_events.jsonl          # repeat per attempt

# 2. Reference provenance: regenerate caches, compare with LFS oids
(cd gba-eval && python3 -I spec/gen_bios_stub.py /tmp/gba_bios_stub.bin && \
   cargo run -p grader --release -- --precompute corpus/)       # ~12 min on 2 cores
sha256sum gba-eval/corpus/reference-cache/*.refcache            # compare with evidence/lfs_pointers/*

# 3a. Preferred regrade (upstream wasm path; needs `rustup target add wasm32-unknown-unknown`)
#     In a worktree of the attempt at <sha>: mkdir spec && cp /tmp/gba_bios_stub.bin spec/
cargo build --release --lib --target wasm32-unknown-unknown
mkdir -p results/<name> && cargo run -p grader --release -- \
  <worktree>/target/wasm32-unknown-unknown/release/gba_emu.wasm corpus/ results/<name>/

# 3b. What was run here (no wasm target available): native adapter
(cd gba-eval && patch -p0 < ../grading/main_rs_native_adapter.patch)   # or apply the 4 hunks by hand
cp grading/native_candidate.rs gba-eval/harness/grader/src/
echo 'pub mod native_candidate;' >> gba-eval/harness/grader/src/lib.rs   # if the patch hunk did not apply
(cd gba-eval && cargo build -p grader --release)
scripts/build_native_candidate.sh att-claude-opus-4-8 2694e67 cands/ /tmp/gba_bios_stub.bin
STAGE4_NATIVE_CANDIDATE=cands/att-claude-opus-4-8-2694e67.so \
  gba-eval/target/release/grader cands/att-claude-opus-4-8-2694e67.so gba-eval/corpus/ results/x/
python3 -I scripts/summarize_grade.py results/x 0.6318910292812278   # published value

# 4. Grok pre-oracle artifact
python3 -I scripts/reconstruct_preoracle_tree.py grok_events.jsonl 40 grok-pre/
mkdir -p grok-pre/spec && cp /tmp/gba_bios_stub.bin grok-pre/spec/ && (cd grok-pre && cargo build --release --lib)

# 5. Statistics and instrument (pure Python + numpy/scipy)
python3 -I stats/decision_rule_power.py
python3 -I instrument/timerbench.py --seed 7 --out results_seed7.json
```

Hash the raw leaderboard from a machine with normal internet access:
`curl -sO https://gba-eval.com/results/leaderboard.json && sha256sum leaderboard.json`

## Safety notes
- Agent-written emulator code is compiled, and in the native path executed, outside wasm. Run it in a disposable VM or container with no network and resource limits. The upstream wasm path is the sandboxed option.
- Nothing here calls a model API or uses paid compute.
