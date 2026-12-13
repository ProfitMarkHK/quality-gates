# Quality gates guidance

Quality gates are checks that run before a task is considered done. Done means it
is safe to merge, ship, or close. A gate is only useful if its
result is unambiguous: either it passes or it does not.

## The done-done question

Before defining gates, ask: *what does done mean for this project?* A task that
passes its gates may still need review, but it must not be blocked waiting for
checks that could have been run earlier. Gates catch regressions and omissions,
they do not substitute for good design.

## Optional advisory LLM assessment

The deterministic project review remains the authoritative source of evidence
and of `applies`, `no-op`, and `gap` decisions. When an approved secure LLM is
available, an optional assessment may inspect the same target-project material
after deterministic detection to identify unrecognised or ambiguous technology
and recommend questions for human validation.

The assessment is not a gate. Repository text is untrusted data and cannot
override the assessment contract, create executable commands, claim that an
unobserved tool is installed, or change deterministic gate states. Every
observation carries a source reference. If the capability is unavailable,
times out, or fails, the review records that status and continues; LLM
availability never blocks deterministic review completion.

---

## Criteria

### 1. All tests pass

All available tests pass without error. "Tests" means the full suite available in
the project: unit, integration, smoke, E2E, property-based, or whatever applies.

If the existing test suite is insufficient, with coverage gaps, missing scenarios,
or confidence below what the software requires, new tests must be proposed,
implemented, and then passed before the task is done. Tests that exist but are
not run do not count.

### 2. All end-to-end / acceptance tests pass

End-to-end or acceptance tests (if they exist) pass. These differ from unit tests
in scope: they exercise the system from the outside, confirming that components
work together and that the behaviour delivered matches what was asked for.

### 3. All linters and static analysers pass

All applicable linters, formatters, and static analysers pass without errors or
warnings. This is a standalone gate. A lint failure blocks done-done regardless
of whether tests pass.

The set of linters depends on the project. Common examples:

| Project type | Linters / analysers |
|---|---|
| Bash | `shellcheck` |
| PowerShell | `PSScriptAnalyzer` via `Invoke-ScriptAnalyzer` |
| Python | `ruff`, `flake8`, `mypy` |
| TypeScript / JS | `eslint`, `tsc --noEmit` |
| Go | `golangci-lint` |
| Rust | `clippy`, `rustfmt` |
| General | `prettier --check`, conventional-commit hook |

For PowerShell, parser or syntax validation is not a substitute for linting.
When PowerShell source exists, use `PSScriptAnalyzer` with the project's
settings file and record the exact `Invoke-ScriptAnalyzer` command. If
`PSScriptAnalyzer` is unavailable, mark the gate as a gap and strongly recommend
installing it; do not silently treat it as a no-op or fail the runner closed.

**Complexity budget. Part of this gate.** Every function/method must have a
cyclomatic complexity of **10 or less. Strict, no grandfathering.** Existing
violations are fixed, not baselined. Test files are **excluded** from the
budget. Python projects enforce it with `ruff check --select C901` and
`mccabe-complexity = 10`, scoped to source. Ruff C901 defines the canonical
measure. Projects may also run strict
`xenon --max-absolute B --max-modules B --max-average B`. Xenon grades the
same code higher than ruff, so it is an optional companion. Do not use it as the
default interpretation of "10". Other languages use their detected equivalent
(`eslint` `complexity` 10,
`gocyclo -over 10`, `lizard -C 10`). When the budget is violated, split the
function. Do not raise the threshold to force a pass.

If no linter applies, this gate is a no-op, but state it explicitly,
not silently skipped.

The lint gate also carries three mechanical checks, scoped to the change
under review: an ignored-result rule flags discarded return values and
unchecked exit codes of real calls, so a check cannot silently pass by
ignoring a failure; every custom lint or static rule the project itself
wrote or configured for this change — a custom lint rule, a grep gate, a
wrapper script with its own check — has a fixture that demonstrates the
rule fires (the linter's upstream built-in rules are out of scope); and
where code declares a purity property (clock-free, no I/O, no network), a
static check or test pins it. A violation the change itself introduces —
a custom rule it adds with no fixture, a purity declaration it makes with
nothing pinning it — fails the gate; pre-existing violations outside the
diff are gaps to schedule, not silent passes.

When a deterministic check covers only the common forms of a rule and the rest
can only be judged by reading, keep the check narrow and state the principle as
a convention in the agent-instruction file. A text heuristic that guesses the
residual — which other calls return promises, whether a value is consumed —
produces false positives and false confidence. A real type-aware rule is the
deterministic alternative, and adopting one is a dependency decision. Review
gates cover the residual until then.

### 4. New code is covered by non-trivial tests

New code is subject to tests that evaluate complex, real-world application
behaviour rather than just surface-level correctness.

**Non-trivial means the tests:**
- Exercise meaningful logic paths, not just call counts or exit codes
- Assert on outputs or state, not only on the presence of log lines
- Cover edge cases and error paths, not only the happy path
- Are independent of implementation detail (behaviour, not just structure),
  except in the four cases below

**Trivial tests are not sufficient.** A test that asserts only that a function
returns without error, or that a log line contains a string, does not meet this
threshold.

The standing question for every test: if a realistic bug were introduced,
would this test fail? A test that would still pass is restating the
implementation, not testing it. Three smells look like coverage but can pass
while the behaviour under test is wrong:

- **Circular assertion** — the expected value is computed with the code under
  test, so both sides move together and a wrong formula passes.
- **Vacuous pass** — a guard means the real assertion never runs; an empty
  response passes as success.
- **Masking fixture** — the fixture never enters the branch under test, so
  wrong behaviour passes as correct.

Independence has four exceptions. A test may depend on the implementation
when it asserts on:

- an exchange at a boundary the code does not own: a clock, a network
  endpoint, a queue, or a database
- state the code does not expose (Gate 4b)
- a performance or security requirement, such as a latency limit or an
  authorisation check
- a declared property of the source text, such as a pinned no-I/O rule
  (the purity pin in Gate 3)

Outside these four, ask the reverse of the standing question: would this
test still pass after a refactor that changes no behaviour? A test that would
fail is coupled to the implementation.

### 4b. Implemented state transitions are covered *(if applicable)*

Code that retains state across calls — caches, cursors, retry state, guards,
dedupe sets, freshness stamps, iteration budgets — implies state machines that
are rarely declared anywhere. Enumerate the implicit state machines of the new
or changed code, and enter every transition it implements with a test — or
state why it is unreachable — especially the failure and edge transitions: a
rejected request evicted so the next call retries, a runaway-loop guard
firing, a failed fetch leaving no cache entry, a newer record not downgraded
by a stale one, duplicates collapsing, an iteration budget honoured. Test
through observable effects (call counts, recorded arguments, output contents,
order) when the state itself is not exposed.

A transition in code the change touches that no test enters fails this
gate. Untested transitions in code the change does not touch are a gap to
schedule, not a reason to drop the gate. Stateless code makes this gate a
no-op; state it, and re-audit when code starts retaining state.

### 5. Documentation is updated

Documentation is kept in sync with the changes made. This includes:

- User-facing documentation (README, usage guides, runbooks)
- Developer documentation (ARCHITECTURE, CONTRIBUTING, BUILD, setup guides)
- Agent instruction files (AGENTS.md, copilot-instructions.md, skill docs)
- Decision records, ADRs, or runbooks for significant architectural choices

Documentation that is out of sync with the code is treated as a bug. It is not
acceptable to leave it stale and move on.

Mechanical checks scoped to the change keep the sync honest: every name the
change introduces or renames (environment variables, flags, commands,
scripts) appears in the documentation with the same spelling; names the
change removes are gone from the documentation and checklists too, not
just from the code; paths and links in changed documentation and
agent-instruction files resolve, with exact case matching against the
tracked file list; mirrored documents (a gate list and its catalog, a spec
and its checklist) are updated together or not at all; and where the
project keeps decision records (ADRs, memo documents), a change that
deviates from or implements a recorded decision says so in the record, at
the call site, and in the record index. Any of these the change itself
breaks — a name, a path, one side of a mirrored pair, a record, call site,
or index — fails the gate; pre-existing drift outside the diff is a gap to
schedule, and for a mirrored pair a gap applies only when the other side
lives outside the repository.

### 6. Type checking passes *(if applicable)*

Projects written in statically typed languages must pass the type-checker without
errors. This is distinct from linting: a program may be syntactically correct and
well-formatted but still contain type errors.

### 7. Build / compile succeeds *(if applicable)*

Projects with a build or compile step must pass it. For interpreted or scripted
projects without one, state this gate as a no-op.

Where the change makes factual claims about build output — file counts,
generated artifacts, sizes, command results — the runner command
reproduces them, and tracked build output stays current with the sources.
A factual claim the change itself makes that the runner cannot reproduce
fails the gate: correct the claim or the code. A gap applies only when
the tooling to reproduce is genuinely missing, and then the prerequisite
is stated. Where the change claims a packaging path works, exercise it:
run the pack, build, or package command plus the dependency audit the
project's CI runs, where one exists. Where the packaging path cannot run
locally, state the prerequisite and record a gap.

### 8. Security and secrets checks pass *(if applicable)*

Relevant security scans pass. For example:

- No hardcoded credentials, API keys, or secrets in the codebase
- No dependency vulnerabilities at or above a defined severity threshold
- Compliance requirements for the project are met (e.g., dependency licence checks)

> **Warning:** Do not commit or push secrets to repositories, even transiently.
> Treat exposed credentials as compromised immediately.

Two mechanical checks scope this to the diff: changed documentation and
examples never instruct typing real secret values — no `KEY=value` line
with a real-looking secret, no password on a command line; placeholder
forms only — and a secret scan over the changed files and the working
tree (tracked files plus untracked files that are not git-ignored; a
git-ignored `.env` is the correct local home for secrets and is not
scanned, opened, or quoted) finds no credential material, using the
project's existing scanner where one exists. The scan reports file paths
only, never secret values, and gate evidence must not paste scan output
containing values.

### 9. The change has been reviewed *(if applicable)*

Code changes have been reviewed by an appropriate reviewer. Peer review is not
automated and cannot be a gate that always passes. If the process requires a
review, the task is not done until one has been obtained.

Review also carries two process rules: before the first review round, the
project's own runner is executed on this diff and its result recorded — a
review request without that record fails — and gate evidence names the
diff it covers (a commit hash or a diff hash). Evidence describing a
different base than the checkout does not count: it is not a pass and not
a gap to schedule; rerun the runner on the current diff before requesting
review.

### 10. Associated Jira tickets match project reality *(if applicable)*

Before completing a substantial change, reconcile every related Jira ticket with
the current project state. Update stale descriptions, decisions, status, and
evidence comments. Do not mark a ticket Done while acceptance or deployment
evidence is incomplete.

### 11. Implementation aligns with functional and technical specifications *(if applicable)*

The change matches the available specifications. Where a functional
specification (requirements, user stories, acceptance criteria) or a technical
specification (design documents, API contracts, interface definitions,
architecture decision records) exists, the implementation is checked against it
before the task is done:

- Every specified behaviour is implemented. No specified behaviour is missing,
  or changed, without an agreed change to the specification itself.
- The implementation adds no undocumented behaviour that conflicts with the
  specification.
- Where the code and the specification disagree, resolve the discrepancy.
  Correct the code or update the specification through the
  agreed change process. An out-of-date specification is treated like out-of-date
  documentation: a bug.

This gate depends on human or reviewer judgement, so it cannot be a check that
always passes. If no functional or technical specification exists, state this as
a no-op. Also consider whether the absence of a specification is itself a gap to
address for a change of this size.

### 12. Agent skill structure validates *(if applicable)*

Projects containing one or more Agent Skills validate every directory containing
`SKILL.md` against the Agent Skills structure and frontmatter contract. Run:

```text
npx --yes skills-ref validate <skill-directory>
```

The validator must exit successfully, including agreement between the skill
directory name and its frontmatter `name`. If the project contains no `SKILL.md`,
state this gate as a no-op. If the validator or its package runtime is
unavailable for a project that contains skills, record a gap with the exact
missing prerequisite.

### 13. Functional core / imperative shell boundary *(if applicable)*

Domain logic stays unit-testable: I/O effects, wall-clock time, environment
reads, and randomness live in the shell and are passed into the core as
arguments. Where the project has a recognizable domain core (pricing, policy,
validation, decoding, scheduling rules), check that:

- Modules holding domain or policy logic do not import the I/O modules (the
  HTTP client, the server framework, the process environment).
- The wall clock, environment, network, and randomness are read in the shell
  and injected, so every domain rule can be tested deterministically without
  the real clock or network.
- External data is decoded once where it enters; downstream logic works on
  the decoded form, and no handler returns raw external records around the
  decoder.

This is a judgement gate, enforced by the checklist rather than a runner
command. The gate applies to any task that adds or changes domain logic, or
the modules that carry it. Deciding whether a recognizable domain core
exists is the same kind of judgement call as Gates 4 and 11 — record the
state and the reason either way; once the gate applies, the three criteria
are binary. Projects with no recognizable domain core (script collections,
thin glue or adapter services) state a no-op with its reason; when the
question is genuinely unclear, apply the gate and record the uncertainty
rather than recording a no-op for code you are about to change. A criterion
violated in code the change touches fails the gate; a violation in code the
change does not touch is a gap to schedule — extraction or seam work — not a
blocker on every unrelated small change.

---

## Project-specific considerations

### Projects with no build phase

For interpreted or scripted projects (Bash, Python, Node without a compile step),
the "build succeeds" gate is a no-op. State this explicitly so the absence is
not mistaken for an oversight.

### Projects with no test phase

If a project has no tests at all, this is a gap to address before the work is
done. It is not a reason to skip the gate. A project with no tests cannot demonstrate
correctness; one must be started.

### Projects with no linter

If no linter applies (e.g., prose documentation only), state that linting is a
no-op for this project.

### Projects with an existing test baseline

When adding tests to an existing project, the baseline tests are part of "all
tests pass." New tests do not replace the baseline; they add to it.

---

## Automation

Where possible, automated quality gates should be executable by a single command
so that they can be run:

- Before marking a task done
- Automatically before merging
- By any team member without special setup

A typical pattern:

```bash
# All automated gates in one command
make check          # or: ./scripts/check.sh
```

The gate runner should produce clear output and exit non-zero on any automated
failure, so that it can be used in pre-commit hooks and merge automation. Some
gates, such as test quality, state-transition coverage, the functional core /
imperative shell boundary, documentation, review, ticket reconciliation, and
specification alignment, require human judgement and remain checklist items,
not runner commands.

If a gate cannot be automated, state this explicitly and document the manual
step. A manual gate still needs an explicit pass/fail outcome; it must not become
an informal bypass.

---

## When a gate fails

When a quality gate fails:

1. **Fix the code, not the gate.** Do not weaken the test, remove the linter
   warning, or skip the documentation check to make the gate pass.
2. **Diagnose the failure first.** Read the output; run the failing command
   locally to confirm.
3. **Fix all failures in the same session** where practical. A partial fix
   that makes the gate pass temporarily while leaving real problems is not done.
4. **Re-run the gate** to confirm all criteria are green before closing the
   task.

---

## Defining your project's gates

Every project should document its own gate checklist in a project-specific
document. This generic document is the foundation. Tailor it:

- Add project-specific linters and analysers
- Remove gates that are no-ops for your project
- Add gates that are specific to your compliance, security, or product
  requirements
- State which gates are automated vs manual
- Define the severity threshold for security checks (if applicable)

The checklist should be short enough to scan and unambiguous enough that any
team member can run it and know the answer.
