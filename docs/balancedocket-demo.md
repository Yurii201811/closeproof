# BalanceDocket demo and Build Week notes

[Return to the quick start](../README.md#judge-quick-start) · [Provenance](build_week_provenance.md) · [Submission](devpost_submission.md)

Run commands from the repository root. Start with the local synthetic example. Model advice and the Codex plugin are optional. The competition notes below describe the original submission and its limits.

## Build and run the reviewer

To rebuild the reviewer from source first, install Node.js 20.19+ or 22.12+ and
npm, then run:

```bash
./scripts/run_closeproof_demo.sh
```

The launcher uses port 4173 by default. To keep a second case in a separate output directory, select another port.

```bash
CLOSEPROOF_PORT=4187 ./scripts/run_closeproof_prebuilt.sh
```

The default run stores state in `.local/closeproof-demo`; a non-default port
stores it in `.local/closeproof-demo-$CLOSEPROOF_PORT` (for example,
`.local/closeproof-demo-4187`). The launcher prints the resolved state directory
and advisory case path. `CLOSEPROOF_OUTPUT` may be used to choose a different
dedicated directory explicitly.

### Saved reviews

Both launchers use `closeproof-demo --resume`. The first launch creates the example.
On restart, the launcher checks the saved snapshot, invoice PDF, advisory context
and decision log. A current decision still opens the same workpaper. A change in
advice can make the previous decision stale, in which case a new human decision
is required before export. Unsubmitted text is lost on page reload.

If a check fails, keep the original files together. Restore the complete directory
from a known good copy if you have one. To run a separate example without touching
the old files, choose a new directory.

```bash
CLOSEPROOF_OUTPUT=.local/second-review ./scripts/run_closeproof_prebuilt.sh
```

**The direct command `closeproof-demo` without `--resume` starts over.** It resets
the decision log and advisory state in its output directory. Stop the server and
save a copy of any workpaper you need before using that command deliberately.

### Install the optional Codex plugin

The local reviewer works without a plugin or an OpenAI account. To add the
BalanceDocket workflow to a plugin-capable Codex installation from this clone:

```bash
codex plugin marketplace add .
codex plugin add closeproof@personal
```

Start a new Codex task so the installed skill is discovered, then invoke
`$closeproof`. The plugin orchestrates the same local scripts and may optionally
use the operator's existing Codex sign-in for the bounded advisory step.

### Supported and tested platforms

- Supported runtime: macOS or Linux with Bash and Python 3.11+. The source-build
  route additionally needs a Vite-compatible Node.js release and npm.
- Verified on July 14, 2026: macOS 27.0 arm64, Python 3.11.5, Node.js 25.4.0,
  npm 11.7.0, Codex CLI 0.144.0, Chromium through the in-app Browser flow,
  Playwright Firefox/WebKit desktop and 320×800 reduced-motion smoke runs, and
  native Safari keyboard, VoiceOver, and maximum-zoom checks.
- Native Windows is not supported because the local event log uses POSIX file
  locking. Linux and WSL remain unverified release surfaces. Safari verification
  is limited to the macOS version above rather than a broad version-support
  claim.

## What the demo proves

The golden path takes a bundled synthetic GL CSV and a deterministically
generated text PDF through duplicate, cutoff, and prepaid controls; shows one
ambiguous Adjustments exception; adds a citation-bound GPT-5.6 interpretation
through Codex in the competition flow; requires a human
approve/request-evidence/reject decision; and exports a hash-bound workpaper.
The no-model fallback preserves the deterministic review but does not replace
GPT-5.6's material competition role. Neither path performs an ERP write or
accounting action.

### Run the installed CLI outside the checkout

The Python package includes the synthetic June ledger, invoice text and policy.
In an activated virtual environment, install the package from the repository
root with `python -m pip install .` or install a locally built wheel. Then open
a writable directory and run the command below.

```bash
accounting-agent closeproof-demo --resume
```

The first run builds the case in `.local/closeproof-demo` under the current
directory. Repeat the command from the same directory to verify and reopen
the saved review. Use `--output PATH` to select another directory. An explicit
`--fixture PATH` selects a directory of synthetic inputs for a new case and
still has to reproduce the pinned snapshot. Reopening a saved case uses the
saved evidence. The visual reviewer and launch scripts require the checkout.

### Run the deterministic demo manually

Prerequisites: Python 3.11+, Node.js 20.19+ or 22.12+, and npm.

```bash
python3 -m accounting_agent.cli closeproof-demo --resume
npm --prefix apps/closeproof-web ci
npm --prefix apps/closeproof-web run build
python3 -m accounting_agent.cli closeproof-serve
```

Open <http://127.0.0.1:4173>. If that port is occupied, pass another loopback
port, for example `--port 4187`.

The default path is deterministic, model-free, API-free, and network-off. It
does not require an OpenAI account. It writes only ignored local artifacts under
`.local/closeproof-demo`:

- `case.json` — evidence-bound reviewer state;
- `invoice_INV-4821.pdf` — generated synthetic text PDF;
- `manifest.json` — inputs, outputs, snapshot, and zero-call counters;
- `decision-events.jsonl` and its chain head — created only after a human action.

The exact control result is SEK 5,260.27 June expense and SEK 114,739.73 prepaid
asset from 16 of 365 inclusive service days. A newly generated case starts with the
advisory `not_requested`; it contains no fixture or simulated model response.

### Add GPT-5.6 advice with your existing Codex sign-in

The primary competition path uses Codex signed in through ChatGPT and the
GPT-5.6 access included with the operator's eligible plan allowance. It does not
need a separate API key or API billing account. Plan availability, rate limits,
and usage terms still apply; subscription-backed use is not universally free.

Use `status` to inspect saved advice. Only run `prepare` when requesting
new advice. It replaces any completed advice with a pending state, even if
you have yet to record a human decision. If a decision already exists, a
changed advisory context makes it stale.

The commands below are alternatives for the steps you need. Choose a single
provider route for new advice.

```bash
python3 -m accounting_agent.cli closeproof-advisory status
python3 -m accounting_agent.cli closeproof-advisory prepare
python3 -m accounting_agent.cli closeproof-advisory import
python3 -m accounting_agent.cli closeproof-advisory codex \
  --confirm-use-codex-allowance
python3 -m accounting_agent.cli closeproof-advisory api \
  --enable-network-advisory
```

Those defaults target the port-4173 state in `.local/closeproof-demo`. For a
demo started on another port, pass its port-scoped case and keep the prepared
request/manual response in that same state directory. For example, after
starting with `CLOSEPROOF_PORT=4187`:

```bash
state_dir=.local/closeproof-demo-4187
case_path="$state_dir/case.json"

python3 -m accounting_agent.cli closeproof-advisory status \
  --case "$case_path"
python3 -m accounting_agent.cli closeproof-advisory prepare \
  --case "$case_path" \
  --output "$state_dir/advisory-request.json"
python3 -m accounting_agent.cli closeproof-advisory import \
  --case "$case_path" \
  --input "$state_dir/advisory-output.json"
python3 -m accounting_agent.cli closeproof-advisory codex \
  --case "$case_path" \
  --confirm-use-codex-allowance
python3 -m accounting_agent.cli closeproof-advisory api \
  --case "$case_path" \
  --enable-network-advisory
```

- `status` reports the current provider/provenance advisory envelope without
  making an advisory request.
- `prepare` writes the citation-bounded prompt, evidence packet, and response
  schema to `.local/closeproof-demo/advisory-request.json` by default.
- `codex` is the judged path: use the existing Codex sign-in, request the
  concrete Codex catalog model `gpt-5.6-sol`, validate the structured result,
  and retain its provenance. The optional Responses API route uses the
  `gpt-5.6` API alias, which OpenAI maps to GPT-5.6 Sol; BalanceDocket does not
  silently substitute between provider identifiers.
- `import` validates a structured result produced from the prepared prompt. For
  the manual fallback, paste the prompt into ChatGPT, choose GPT-5.6, save only
  the requested JSON to `.local/closeproof-demo/advisory-output.json`, and import it.
  A ChatGPT subscription is an interactive product entitlement, not an API
  credential.
- `api` is an optional Responses API route. It must require explicit opt-in and
  `OPENAI_API_KEY` supplied through an approved secret mechanism. BalanceDocket
  must never print or persist the key.

All advisory routes may send or expose only the bundled synthetic source
excerpts and deterministic amounts. Validation rejects unknown citations,
changed amounts, malformed output, or a false `cannot_approve` invariant.
Provider-authored prose is never persisted or rendered: BalanceDocket retains only
the validated citations, uncertainty, exact amounts, and whether evidence was
flagged, then generates controlled display language locally. Codex and API
results must also pass the available model/provenance checks. A manual
ChatGPT import remains labeled `Unverified model identity` unless its identity
can be independently established. If advisory generation is unavailable, the
local case remains reviewable and exportable with the advisory marked not
requested or unavailable.

The Build Week recording must show a real Codex run requesting `gpt-5.6-sol`
whose structured output passes BalanceDocket validation. Codex CLI `0.144.0` did
not report the returned model identity in the retained run, so the repository
does not claim that identity was independently verified. A fixture advisory,
manual text pasted without validated provenance, or API-shaped mock response is
not acceptable as competition proof. Run `/feedback` in the primary Codex task
and retain the returned session ID for the submission.

## Verification and submission material

From the root of an unpacked Python source distribution, run
`python3 -m unittest discover -s tests` to test the package with the included
synthetic fixtures. The full Git checkout also tests the launcher, frontend,
repository settings and demo media.

Install the frontend dependencies with `npm --prefix apps/closeproof-web ci` before running the verification script.

### Verify BalanceDocket

Verification builds a separate case in a temporary directory so your saved
review and workpaper remain available.

```bash
./scripts/verify_closeproof.sh
```

Or run the layers separately:

```bash
python3 -m unittest tests.test_closeproof tests.test_closeproof_media
npm --prefix apps/closeproof-web test
npm --prefix apps/closeproof-web run build
python3 -m unittest discover
```

See [PRODUCT.md](../PRODUCT.md), [DESIGN.md](../DESIGN.md), the
[Build Week plan](closeproof_buildweek_plan.md), the
[problem validation](problem_validation.md), the
[provenance record](build_week_provenance.md), the
[demo script](closeproof_demo_script.md), and the
[submission checklist](closeproof_submission_checklist.md). The submitted
Devpost record lives in
[docs/devpost_submission.md](devpost_submission.md).

## How Codex and GPT-5.6 contributed

Codex accelerated the Build Week work end to end: competition and practitioner
research, repository mapping, product architecture, Python and React
implementation, UI mockup iteration, browser checks, accessibility tests,
security review, and plugin/release packaging. The human entrant selected the
Work & Productivity track and controller persona, chose the evidence-first
exception-review wedge, required the local/API-free default, kept calculations
deterministic, prohibited ERP writes and model approval authority, and accepted
the final product direction.

GPT-5.6 has a deliberately material but bounded role: interpret the ambiguous
synthetic service-period exception, cite only the supplied evidence, preserve
the exact deterministic amounts, state uncertainty, and flag missing evidence.
BalanceDocket discards its prose and renders those validated selections through
local controlled-language templates for human review. A retained Codex CLI run
requested `gpt-5.6-sol` and its output passed BalanceDocket validation; Codex CLI
0.144.0 did not report the
returned model identity, so this repository does not claim independent model
attestation. The [Build Week provenance](build_week_provenance.md) records
the detailed timeline, inherited-code boundary, acceleration, and human/model
decision split.

## Pre-existing and open-source components

BalanceDocket meaningfully extends selected primitives from a pre-existing
Accounting Agent foundation. Only the dedicated BalanceDocket case, controls,
snapshot and citation contract, bounded GPT-5.6 evaluator, human decision
chain, React reviewer, Codex plugin, workpaper export, tests, and release
material added during the Build Week submission period are presented as the
competition contribution. The dated boundary and file-level evidence are in
[the Build Week provenance record](build_week_provenance.md).

The reviewer uses React, React DOM, Scheduler, and Lucide React under their
respective open-source licenses. Exact runtime versions, upstream projects,
copyright notices, and license texts are recorded in
[THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md); the npm lockfile retains the
complete dependency graph.
