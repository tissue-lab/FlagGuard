\# FlagGuard — Human-in-the-Loop AI Agent for Flagsmith



FlagGuard is a CLI agent built for \*\*Track 02 (AI Agents \& Feature Flags)\*\* of Toggle Wars. It automates the full feature-flag lifecycle—from plain-English experiment planning to stale-flag auditing and automated code cleanup—while keeping a human in the approval loop before any change touches Flagsmith or your repository.



\## How Flagsmith Is Used

\- \*\*Flagsmith Admin REST API (`/api/v1/projects/{id}/features/`):\*\* FlagGuard queries live project flags to audit codebases, creates new `MULTIVARIATE` flags directly from natural-language prompts, and archives retired flags once a winning variant is rolled out.

\- \*\*Flagsmith Python SDK (`demo\_app/checkout.py`):\*\* Demonstrates `get\_experiment\_flag()` usage that FlagGuard scans, refactors, and cleans up after an experiment concludes.



\## Core Commands

1\. `python flagguard.py plan "<prompt>"` — Drafts a multivariate flag, hypothesis, and traffic split using Gemini, previews the configuration, and waits for human approval (`y/N`) before creating it in Flagsmith.

2\. `python flagguard.py audit <folder>` — Cross-references active Flagsmith flags against local code to surface \*\*ACTIVE\*\*, \*\*STALE\*\*, and \*\*GHOST\*\* flags.

3\. `python flagguard.py cleanup <flag\_name> --winner <value> --path <folder>` — Generates a unified diff removing the flag and losing branches, asks for human approval before modifying files, and offers to archive the flag in Flagsmith.



\## Setup

```bash

git clone <your-repo-url>

cd flagguard

pip install -r requirements.txt

cp .env.example .env

\# Fill in FLAGSMITH\_ORG\_API\_KEY, FLAGSMITH\_PROJECT\_ID, and GEMINI\_API\_KEY

