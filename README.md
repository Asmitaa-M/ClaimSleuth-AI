# ClaimSleuth AI
Evidence-grounded investigation of hospital pricing. **All bundled data is synthetic.**

## Run
    pip install -r requirements.txt
    python make_data.py
    uvicorn app:app
Open http://127.0.0.1:8000 and upload synthetic_mrf.csv. Test with `pytest -s`.

## Architecture
```mermaid
flowchart LR
 A[CSV or JSON] --> B[Validate and normalise] --> C[Peer benchmarks] --> D[Signals and score]
 D --> E[NetworkX graph] --> G[FastAPI and dashboard]
 D --> F[Template explanations] --> G
 D --> H[CSV and JSON reports]
```

## Method
Peers: one median per other hospital, narrowest level with 5+ hospitals. Flag: (robust |z|>3.5 or IQR outlier) and 25%+ from median.
Score: distribution 45/35, deviation up to 30, Isolation Forest 10, repeat in 3+ DRGs 15; multiplied by 1, 0.8 or 0.5 for confidence. Weights are hand-set, not calibrated.
Exposure proxy: rate above peer median, per record. It is not savings or loss.

## Responsible AI
Synthetic or public data only; no PHI. No patient decisions, claim denials or fraud claims. A human reviews every finding.
MRF rates are not paid claims. Small peer groups, mixed service definitions and bad data cause false positives.
GenAI disclosure: code and documentation were drafted with Claude (Anthropic); the running app calls no LLM.

## Three-minute demo script
- 0:00 Problem: hospital price files are hard to compare.
- 0:30 Upload the file; show rejected rows.
- 1:00 Open a top case: benchmark, signals, source row.
- 1:40 Change the peer group and compare the result.
- 2:10 Show connected patterns for Synthetic Hospital 03.
- 2:40 Download the report; state the limits.

## Status against Problem Statement 2
Built: top-4 DRG data (871, 470, 291, 064), case-rate, per-diem and percent-of-charge normalization with formulas kept per record, validation statuses (INVALID, QUARANTINED, INSUFFICIENT_DATA), placeholder and APR-DRG detection, percentile-order check, hospital aliases in all API output (set CS_INTERNAL=1 for names), Medicare ratio display.
**Medicare weights, lengths of stay and base rate in pay.py are illustrative, not CMS-verified. The ratio is displayed but never scored.**
Not built: real MRF acquisition (the sandbox cannot reach CMS or hospital sites), streaming for multi-GB files, CMS Table 5, Provider and Service and HCRIS integration, peer grouping by ownership and teaching status, severity inversion, PostgreSQL, Next.js, Docker, charts, visual graph, PDF reports, PPT deck, Playwright tests.
