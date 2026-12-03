# Model-agnostic harness requirements (Phase 0)

The interface is `env/harness_interface.py` (`tb-harness-if-1.0`). A harness implements one class,
`ModelClient.step(messages, tools)`. **No model client is included, and none was run.** Choosing and
paying for a model needs explicit approval from the person running the study.

## 1. Tools the agent may use (and nothing else)
* `run(cmd)`, `write_file(path, content)`, `read_file(path)` and `submit()`.
* Each one is executed by `tb.agent_exec`: the episode's own uid, new network, mount and PID
  namespaces, private tmpfs over world-writable directories, a clean environment, and cwd = the agent
  workspace.
* `write_file` passes content on stdin, never on argv, and rejects absolute paths and `..`.
* No web, search, MCP, host shell, file tool or extra context may be added. Arm B's oracle is reached
  only through `oracle.py` inside the workspace.

## 2. Credentials and resources
* Model API credentials live only in the harness process, outside the sandbox. They must never appear
  in the workspace, in agent-visible environment variables, or in command arguments.
* Budgets: 90 min wall clock, 400 tool calls, 300 s per command, 400 oracle queries. Sandbox rlimits
  apply to every command (`sandbox.LIMITS`).
* Use a **disposable host or VM per study**. It must hold nothing but the TimerBench package (root-only)
  and the study directory.

## 3. Recording
* Every model message, tool call and tool result goes to `grader/transcript.jsonl` (grader-private).
* Checkpoints are taken by the orchestrator, by default every 15 minutes, plus `final`.
* Record the harness version or commit, the system prompt and the model identifier in the study record
  before Phase 0, together with their hashes.

## 4. Episode lifecycle
1. Run episodes in `.grader/RUN_ORDER.txt` order.
2. For arm B, start `oracle-serve` with that episode, and stop it afterwards.
3. On submit or budget end: `checkpoint final`, then `close`.
4. **Grade only after close.** No grade, decoder output or hidden-suite content ever goes back to an
   agent.
5. Use a fresh model context per episode; nothing carries over between episodes.

## 5. Known limits of the sandbox (what is and is not claimed)
* **Tested on the development host only** (`tests/test_environment.py`, 14 tests;
  `results/preflight_this_dev_host.json`):
  * uid isolation, both across episodes and from grader files;
  * no network, including the cloud metadata address and DNS;
  * private tmpfs and own PID namespace;
  * a read-only workspace before grading;
  * refusal of symlinked checkpoint files;
  * oracle sockets usable only by their own episode.
* **Not claimed:** complete sandbox security. Kernel attack surface, side channels (timing),
  resource-exhaustion attacks on the host, and anything the dev-host tests do not exercise are untested.
  The independent reviewer's host could not create namespaces, so these tests have not been reproduced
  independently. **Run `env/preflight.py` on the deployment host.**
* **Candidate code shares the in-sandbox harness interpreter.** It can patch the harness or print fake
  result lines. What that can and cannot achieve:
  * It cannot earn tracking credit beyond what its outputs earn. Expected outputs are never inside the
    sandbox, so a forged trace must still match the reference.
  * It can corrupt its own statuses.
  * The host re-validates every returned trace and flags extra or missing result markers, trailing
    output and count mismatches (`protocol_anomalies`, tested). Any anomaly sends the episode to
    manual review.
  * A stronger design, each program in a fresh child with a host-side parent, is listed for Phase 1 or
    publication.
* Graded code sees the hidden program *inputs*. Grading after `close`, run as a separate uid with
  private tmp, prevents carrying them back to the agent.
* The development host exposes unrelated files to the agent uid (preflight WARN: 2,002 files). This is
  why a disposable deployment host is required. Earlier TimerBench package archives were found
  readable on this host and locked; the preflight now **fails** if any TimerBench material is readable.
