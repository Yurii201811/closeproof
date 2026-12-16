# BalanceDocket

[![CI](https://github.com/Yurii201811/closeproof/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Yurii201811/closeproof/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-2563eb.svg)](pyproject.toml)
[![License MIT](https://img.shields.io/badge/license-MIT-287a50.svg)](LICENSE)

How much of a SEK 120,000 annual invoice belongs in June? BalanceDocket puts the
service dates and calculation beside the invoice so a reviewer can check the result,
record a decision and export the supporting workpaper.

[Watch the 2 min 52 sec demo](https://youtu.be/lCoD5W-rCQs) · [Run locally](#judge-quick-start) · [Mobile view](plugins/closeproof/assets/closeproof-mobile.png) · [Build Week entry](https://devpost.com/software/balancedocket)

![BalanceDocket shows invoice INV-4821, its service dates and the June allocation beside the close workflow](plugins/closeproof/assets/closeproof-desktop.png)

*In this synthetic example, 16 of the 365 service days fall in June. The calculation assigns
SEK 5,260.27 to June expense and SEK 114,739.73 to the prepaid asset.*

## Judge quick start

Run the included example with **Python 3.11+ and Bash on macOS or Linux**.
The prebuilt demo works without Node.js, an account or an AI model.
It uses synthetic data and makes no changes to an accounting system.

```bash
git clone https://github.com/Yurii201811/closeproof.git
cd closeproof
./scripts/run_closeproof_prebuilt.sh
```

1. Open [the local reviewer](http://127.0.0.1:4173) and select **Adjustments**.
2. Check the highlighted service period on invoice **INV-4821** against the 16-day allocation.
3. Enter a rationale and approve, request evidence or reject the adjustment in the local demo.
4. Download the workpaper and compare it with the [completed example](plugins/closeproof/assets/closeproof-completed.png).

**To continue a review**, stop the server with Ctrl-C and run the same launcher
again. It checks the saved case, invoice and decision log in `.local/closeproof-demo`
before reopening the review. An unsubmitted rationale stays in the browser only.

**To try a different decision**, run `CLOSEPROOF_PORT=4187 ./scripts/run_closeproof_prebuilt.sh`
and open [port 4187](http://127.0.0.1:4187). Each port uses a separate directory
by default. See [saved reviews](docs/balancedocket-demo.md#saved-reviews) for how
to choose a fresh directory or recover after a failed check.

For a [command-line demo](docs/balancedocket-demo.md#run-the-installed-cli-outside-the-checkout),
the installed Python package includes all three synthetic inputs. Run
`accounting-agent closeproof-demo --resume` from any writable directory.

## How the review works

| Stage | Responsibility |
| --- | --- |
| Evidence | A synthetic ledger and PDF supply the amounts and service dates. |
| Controls | Python checks duplicates, cutoff and prepayments, then calculates the allocation. |
| Optional advice | A model can flag uncertainty and cite the supplied evidence. It cannot change the calculation or approve a decision. |
| Review | A person records a rationale. The workpaper links the decision to its supporting evidence. |

The default demo runs locally without requesting advice. The [optional advisory guide](docs/balancedocket-demo.md#add-gpt-56-advice-with-your-existing-codex-sign-in)
explains model access, usage limits, validation and what may leave the machine.
Only use the bundled synthetic material.

## Development

To rebuild and verify the React interface, use Node.js 20.19+ or 22.12+ and npm
alongside Python. Run these commands from the repository root with the demo stopped.

```bash
npm --prefix apps/closeproof-web ci
./scripts/verify_closeproof.sh
```

This generates a temporary case, runs the Python and web tests, builds the interface and compares it with the bundled copy. It leaves saved reviews in place.
For changes to a control, include a synthetic case that demonstrates the calculation.
Keep real invoices, client details and credentials out of the repository.

[Build and verification guide](docs/balancedocket-demo.md) · [Product](PRODUCT.md) · [Design](DESIGN.md) · [Accounting Agent guide](docs/accounting-agent-guide.md)

## Project history and license

BalanceDocket was built for OpenAI Build Week 2026 using selected parts of Accounting Agent.
The repository, commands and plugin retain the `closeproof` name for compatibility.
The [provenance record](docs/build_week_provenance.md) distinguishes inherited work from the competition submission.

The recorded Codex run requested `gpt-5.6-sol`. Its output passed validation, but the CLI did not
report which model responded. See [the submission notes](docs/balancedocket-demo.md#how-codex-and-gpt-56-contributed)
for the scope of the model’s contribution.

[MIT license](LICENSE) © 2026 Yurii Bakurov · [Third-party notices](THIRD_PARTY_NOTICES.md)
