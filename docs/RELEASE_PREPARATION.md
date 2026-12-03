# GitHub release preparation

This is a private review candidate based on TimerBench 2.2.

- Condensed the README; added citation metadata and byte-preserving Git attributes.
- Moved the internal release checklist out of the Git-ready package (the original archive retains it).
- Removed workspace-specific paths in the changelog and historical patch headers; made the historical power script output path relative to its own location. The patch has not been applied to the upstream grader in this review.
- Preserved core instrument code, experimental protocols, historical freeze manifests and recorded results. The root MANIFEST.sha256 is regenerated for this packaging revision; historical manifests document older snapshots and are not rewritten.
- No new agent experiments or license selection. External literature and hardware citations, redistribution rights, and the deployment environment still need review before public release.

## December 3, 2026 documentation review

The publication audit addendum records the weak-null counterexample and puts the proposed Phase 1 average-effect inference rule on hold. Current README, brief and limitations distinguish synthetic-control validation from general decoder reliability and avoid claims of established novelty. Provenance labels now match the frozen code. The original protocol, freeze manifests, scientific code and stored evidence are unchanged. The root manifest covers the revised documentation. No new model experiments were run. Licensing and third-party redistribution remain subject to author review before public release.

A subsequent editorial pass simplified wording in the README, brief, limitations and audit addendum, aligned the ProgramBench wording in the references, and labelled the Stage IV report as historical. The report's original body, frozen protocols and experimental evidence remain unchanged.
