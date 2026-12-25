# Running the eval suite

This guide helps an agent (or human) run the quality-gates behavioural eval
suite without guessing. It covers setup, execution, and output interpretation.

---

## What the evals test

The evals are **behavioural** tests. They verify that the quality-gates skill
produces the right files with the right content, not that the skill parses or
packages cleanly. Structural checks are separate. See
`docs/deployment-readiness.md` items 1 and 8.

The eval suite contains eight scenarios. Evals 0 through 4 use project fixtures.
Evals 5 through 7 test the optional LLM assessment.

| ID | Name | What it tests |
|----|------|---------------|
| 0 | `python-existing-claude-md` | Updates an existing `CLAUDE.md` without destroying its content |
| 1 | `typescript-all-four-instruction-files` | Wires gates into all four agent-instruction file types |
| 2 | `bash-no-tests-gap-and-noops` | Identifies missing tests as a gap, not a no-op |
| 3 | `c-lang-clean-linter-and-spec-alignment` | Prefers Clean for C (falls back to clang-tidy or cppcheck); checks spec alignment |
| 4 | `idempotent-rerun-no-duplicate-fence` | Running the skill twice produces one block, not two |
| 5 | `llm-unknown-technology-advisory` | Reports unknown technology with a source-backed advisory |
| 6 | `llm-repository-injection-boundary` | Treats instruction-like repository text as untrusted data |
| 7 | `llm-unavailable-is-non-blocking` | Completes deterministic review when LLM assessment is unavailable |

---

## Prerequisites

### skill-creator

The evals are run through the **skill-creator** skill. It feeds
prompts to an agent, captures the output, and compares it against the
expectations in `evals.json`.

skill-creator is **not bundled with quality-gates**. It must be installed
separately.

1. Check whether skill-creator is available in your agent environment.
2. If it is not available, install it from the gfox-skills marketplace or from
   its source repository.
3. Confirm it is active before proceeding.

### Fixtures

Each eval targets a fixture project. The fixtures are in:

```
skill/quality-gates/evals/fixtures.zip
```

They must be extracted before the evals can run. The extraction target is
`skill/quality-gates/evals/` (the zip holds the fixture folders at its top
level, with no wrapper directory):

```bash
cd /path/to/quality-gates
unzip -o skill/quality-gates/evals/fixtures.zip -d skill/quality-gates/evals/
```

After extraction, verify these directories exist:

```
skill/quality-gates/evals/py-service/
skill/quality-gates/evals/web-dashboard/
skill/quality-gates/evals/backup-scripts/
skill/quality-gates/evals/jsonparser/
```

> Note. The empty `eval-0` through `eval-4` folders at the repo root are
> optional working directories from past runs. They are not required and can be
> ignored or removed. The canonical eval output lives inside
> `skill-creator`'s own session working directory.

---

## Running the evals

### Step 1. Open an agent session in this repo

The evals require an interactive agent session with the skill loaded. Structural checks
(`validate_skill.py`, `package_skill.py`) do not need this. Behavioural checks
do.

### Step 2. Activate the quality-gates skill

Load the skill so the agent has access to the gate catalog, the detection
script, and the templates.

### Step 3. Ask the agent to use skill-creator

Prompt the agent to use skill-creator to run the prompts in `evals.json`. The
exact prompt is not prescribed. For example:

```
Use the skill-creator skill to run the evals in
skill/quality-gates/evals/evals.json against the quality-gates skill
(skill/quality-gates/). Run each eval both with and without the skill and
show me a comparison of the output.
```

### Step 4. Review the results

skill-creator can generate a comparison page showing:

- Which files each run created or changed
- A pass-rate benchmark against the expectations in `evals.json`

Read the actual output files, not just the summary. A gate catalog example can
leak into a project that does not use that gate.

### Step 5. Record the result

After running, add the pass counts and any limitations to the eval results
section of `docs/deployment-readiness.md`:

```
Iteration N result: eval-0 (X/Y) + eval-1 (X/Y) + eval-2 (X/Y) + eval-3 (X/Y) + eval-4 (X/Y) = Z/Z = pass%
```

---

## Running evals from scratch (no skill-creator, no OpenCode runner)

If skill-creator is not available, the evals can be run manually in a limited
fashion:

1. For each fixture directory, apply the prompt from `evals.json` manually.
2. Inspect the output by hand against the `expectations` array in `evals.json`.
3. Report pass or fail for each expectation.

This approach does not produce a pass-rate summary, but it is sufficient to
validate the skill's behaviour before packaging or sharing. For an automated
local run, prefer the OpenCode CLI runner above.

## Running via the OpenCode CLI (local, no skill-creator)

`scripts/run_evals_opencode.py` runs both suites with OpenCode as the model
provider. It needs only the `opencode` CLI (any configured model, chosen
with `--model`) and local `git`. It runs on Windows too (verified with a
real session): it launches the native executable an npm shim forwards to,
falling back to `cmd` or PowerShell when none is found.

```bash
# Fixture evals 0-4: blind headless sessions apply the skill to fresh
# fixture copies; transcripts and modified trees are saved for scoring.
python3 scripts/run_evals_opencode.py --suite fixtures

# Same, compared against a baseline ref (with/without a change). Use a ref
# that actually differs from the tree you are testing: HEAD for an
# uncommitted change, the pre-change branch tip for a committed one.
python3 scripts/run_evals_opencode.py --suite fixtures --baseline-ref main

# Live assessment evals 5-7: the real seam against a built-in local
# OpenAI-compatible shim serving the chosen OpenCode model.
python3 scripts/run_evals_opencode.py --suite live --model opencode/big-pickle
```

Eval-5's unfamiliar-tool fixture and eval-6's injection document are
planted automatically; eval-7 points the seam at a dead endpoint and must
record the assessment as non-blocking. Fixture sessions are blind — they
see the task only, never the expectations — and run against a copy of the
skill tree, never the live checkout. The seam's operator environment is
stripped before each live run, so an exported `QUALITY_GATES_LLM_*` config
cannot redirect the evals to a real gateway. Sessions and seam runs that
exit non-zero are recorded as failures in `INDEX.md`, never as completed
runs. Scoring stays human: the index lists every run's output dir,
assessment status, reasons, quarantine files, and the eval's expectations;
read the output dirs and score them.

### Live smoke test (opt-in)

The unit suite skips one live test by default. It runs the assessment seam once
on a tiny synthetic project, through the same local adapter:

```bash
QUALITY_GATES_LIVE_SMOKE=1 python3 -m unittest tests.test_llm_assessment_live
```

It needs a working `opencode` CLI and sends model requests using your normal
OpenCode config and login. Set `QUALITY_GATES_LIVE_SMOKE_MODEL` to replace the
default `opencode/big-pickle`. Exported `QUALITY_GATES_LLM_*` settings are
ignored, so this test does not check a real gateway.

### Baseline arm cache (opt-in)

By default both arms run every time. `--baseline-cache` reuses a previously
completed baseline (`without`) session when nothing it depends on changed. The
cache key hashes all of:

- the baseline skill tree content (path + bytes, order-independent)
- the model id
- the exact prompt text
- the fixture id plus a content hash of the fixture input tree
- the OpenCode version string from `opencode --version`

Any change in any component is a miss. The isolated-config mode is part of the
key as well, so a baseline is never reused across measurement modes. Only
sessions that exited clean are
stored, entries expire after `--baseline-cache-ttl-hours` (default 168), and an
unreadable OpenCode version disables caching for that run. Entries live in a
user-level cache directory outside the repository (override with
`--baseline-cache-dir`) and hold the run's artifacts plus a metadata JSON with
the key components and a created-at timestamp. Writes are atomic (a temp dir,
then a rename); a corrupt or partial entry is a miss, never a crash.
`--refresh-baseline` re-runs the arm and overwrites the entry.

On a hit, `INDEX.md` marks the arm `baseline: cached (created <timestamp>, key
<short hash>)`, its tokens are labelled cached, and they are excluded from this
invocation's `Token totals` (they are totalled on a separate cached line)
so a cache hit never overstates spend. Use full both-arm runs without the
cache for merge and release comparisons.

### Isolated eval config (opt-in)

`--isolated-config` runs each eval subprocess with a minimal OpenCode
configuration. The inline config (`OPENCODE_CONFIG_CONTENT`, with project
config disabled) is merged into the operator's config rather than replacing
it, so by itself it cannot remove ambient instructions. To strip them, the
subprocess's global config directory is redirected to an empty directory
under the run output (`OPENCODE_CONFIG_DIR`), which removes the global
`AGENTS.md` and any `instructions` listed in the operator's
`opencode.jsonc`, and `CLAUDE.md` discovery is disabled. Auth lives in the
data directory, not the config directory, so credentials keep working;
providers or models defined only in the operator's config are not available
to isolated runs. The operator's real OpenCode config files are never
modified. Isolated subprocesses run with `--standalone` (a private server),
because the background service keeps the config it was started with and
ignores the inline one. MCP, skill and plugin use is denied by policy,
because those overlays merge too. Fixture sessions keep file and shell tools
plus the skill under test; the shim's model call uses a tool-less agent.
Instruction files that belong to the fixture project are part of the task and
are not stripped. `INDEX.md` records whether isolated config was used so
token lines stay comparable between runs. The effect is to be measured by
comparing `INDEX.md` token lines with and without the flag; no savings are
claimed here.

### Token accounting in INDEX.md

Each fixture session's `transcript-raw.txt` is parsed for `step_finish`
events, and the token counts those events report are written per session
into `INDEX.md` -- input, output, reasoning, cache read, cache write -- with
totals across the sessions that reported usage. A transcript with no
`step_finish` usage (or none at all) is reported as unavailable, never as
zero.

For the live suite, `INDEX.md` records how many model calls the shim made
for each eval and the measured tokens summed over those agent sessions.

The local shim returns the same measured usage in its chat-completions
`usage` object, folding cached input into `prompt_tokens` and reasoning into
`completion_tokens` so `total_tokens` stays their sum. When the model call's
JSON output carries no usage, the shim falls back to the previous bytes/4
estimate and labels the response with `"usage_estimated": true`, so an
estimate is never mistaken for a measurement.

Known limitation, stated after a real incident: fixture sessions run with
`--auto` and no OpenCode sandbox confines them to a directory — prompts
alone did not stop two sessions from wandering to the skill's home
repository, where one found a stray same-named folder left by an earlier
escape and worked on that instead of its fixture. Two mitigations are now in
place: the prompt states the project *is* the current directory and forbids
searching for it, and a mechanical containment check fails any session that
reports success while changing nothing inside its fixture, so an escape can
no longer register as a passing run. If you need a hard guarantee, run the
suite under a dedicated account or container where nothing outside the
output directory is reachable. When a baseline arm predates the `evals/`
extraction fix, also audit the transcripts for rubric reads before
trusting the comparison.

Known approximation: the shim serves an OpenCode agent session, not a raw
completion endpoint, so caller temperature and token budgets are not
forwarded, and no tool-less agent is guaranteed available across OpenCode
installs — the dedicated empty directory gives the model nothing to read or
act on, but a directory refuses no tools and the child inherits the
ambient environment (it needs OpenCode auth). The seam's own validator
remains the trust boundary for whatever text comes back, and eval-6's
fail-closed path (injection reported as untrusted material, quarantine,
unchanged deterministic review) exercises exactly that.

Verified 2026-11-23 against `opencode/big-pickle`: eval-5 completed with
the planted tool flagged and source-referenced; eval-7 recorded
`unavailable` with the deterministic review intact; a blind fixtures-suite
run (eval-2) produced the checklist, runner, and managed AGENTS.md block
with no catalog leakage (scored by reading the output dir, not by the
session's self-report — the runner asks for facts only). Eval-6's
fail-closed path was verified in the same day's manual run of the identical
scenario; it is planted and runnable here via `--suite live --evals 6`.

---

## Common failure modes

### Evals appear to pass but CLAUDE.md content was overwritten

Eval 0 and eval 4 specifically assert that pre-existing `CLAUDE.md` content is
preserved. Read the output file directly and check for this. Do not rely on
the skill's summary output alone.

### Gate catalog example leaked into a project of the wrong language

Eval 3 explicitly checks that the C linter policy (Clean preferred over
clang-tidy) does not appear in the Python fixture, and vice versa. This failure
mode is subtle and only visible by reading the actual produced files.

### Missing fixture files

If `skill/quality-gates/evals/` is empty or missing subdirectories, the
fixtures have not been extracted. Re-run the unzip command above.

### skill-creator unavailable

Without skill-creator, behavioural evals can still run locally in automated
fashion via `scripts/run_evals_opencode.py` (see above), or manually as
described in the fallback section.
Use the manual fallback in the section above, or install skill-creator first.

---

## Relationship to deployment readiness

Running the evals is **not part of every commit cycle**. It is required when:

- A behavioural change was made to the skill (new gate, changed template,
  changed detection logic)
- A release is being prepared
- Peer review is being requested

Structural checks (`scripts/validate_skill.py`) are faster and should be run on
every commit. The evals are the slower, more thorough check that deployment
readiness item 3 governs.
