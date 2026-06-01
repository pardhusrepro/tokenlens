# CI Integration

TokenLens enforces LLM cost budgets in your CI pipeline. The `check` command exits with code 1 when budgets are exceeded.

## GitHub Actions

```yaml
# .github/workflows/tokenlens.yml
name: TokenLens Cost Check
on: [pull_request]

jobs:
  cost-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - run: pip install tokenlens

      - name: Check budget
        run: tokenlens check . --max-monthly-cost 500

      - name: Cost diff (comment on PR)
        run: |
          tokenlens diff . --base origin/main --format json > cost-diff.json
          echo "### 💰 TokenLens Cost Report" >> $GITHUB_STEP_SUMMARY
          echo '```json' >> $GITHUB_STEP_SUMMARY
          cat cost-diff.json >> $GITHUB_STEP_SUMMARY
          echo '```' >> $GITHUB_STEP_SUMMARY
```

## GitLab CI

```yaml
# .gitlab-ci.yml
tokenlens:
  stage: test
  image: python:3.12-slim
  script:
    - pip install tokenlens
    - tokenlens check . --max-monthly-cost 500
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
```

## Budget policy config

Create `tokenlens.config.json` in your repo root:

```json
{
  "defaultVolume": 1000,
  "ignore": ["**/test/**", "**/fixtures/**"],
  "budgets": {
    "warn": 0.01,
    "block": 0.05,
    "maxMonthlyCost": 500,
    "requireApproval": 100,
    "approvers": ["@platform-team"]
  }
}
```

| Field | Description |
|-------|-------------|
| `warn` | Per-call cost that triggers a warning |
| `block` | Per-call cost that fails the check |
| `maxMonthlyCost` | Total monthly budget ceiling |
| `requireApproval` | Monthly cost threshold requiring manual approval |
| `approvers` | Teams/users who can approve over-budget PRs |

## Git pre-commit hook

```bash
tokenlens init --hook pre-commit
```

This installs a hook that runs `tokenlens check .` before each commit. Configure thresholds in `tokenlens.config.json`.

## Environment variables

Override config in CI without committing secrets:

```yaml
env:
  TOKENLENS_VOLUME: "5000"
  TOKENLENS_CONFIG: "./tokenlens.config.json"
```

## Per-path volume overrides

Different parts of your codebase may have different call volumes:

```json
{
  "overrides": [
    { "pattern": "src/batch/**", "volume": 50000 },
    { "pattern": "src/internal/**", "volume": 100 }
  ]
}
```

## Fail on cost increase

Block PRs that increase costs:

```bash
tokenlens diff . --base origin/main --fail-on-increase
```
