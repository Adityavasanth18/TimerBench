# GitHub release preparation

This is a private review candidate based on TimerBench 2.2.

- Condensed the README; added citation metadata and byte-preserving Git attributes.
- Moved the internal release checklist out of the Git-ready package (the original archive retains it).
- Removed workspace-specific paths in the changelog and historical patch headers; made the historical power script output path relative to its own location. The patch has not been applied to the upstream grader in this review.
- Preserved core instrument code, experimental protocols, historical freeze manifests and recorded results. The root MANIFEST.sha256 is regenerated for this packaging revision; historical manifests document older snapshots and are not rewritten.
- No new agent experiments or license selection. External literature and hardware citations, redistribution rights, and the deployment environment still need review before public release.
