# CLI Reference

All commands support `--help` for inline documentation.

```bash
tokenlens [COMMAND] --help
```

---

## `tokenlens estimate`

Estimate monthly LLM API costs for a codebase.

```bash
tokenlens estimate [PATH] [OPTIONS]
```

| Flag | Short | Description |
|------|-------|-------------|
| `--volume` | `-n` | Calls/month (number or `low`/`medium`/`high`) |
| `--format` | `-f` | Output format: `table`, `json`, `csv` |
| `--config` | `-c` | Path to config file |

**Examples:**

```bash
tokenlens estimate .
tokenlens estimate src/ --volume 5000 --format json
tokenlens estimate . -n high -f csv > costs.csv
```

---

## `tokenlens check`

Check costs against budget thresholds. Exits with code 1 on violation.

```bash
tokenlens check [PATH] [OPTIONS]
```

| Flag | Short | Description |
|------|-------|-------------|
| `--volume` | `-n` | Calls/month |
| `--format` | `-f` | Output format: `table`, `json` |
| `--config` | `-c` | Path to config file |
| `--max-monthly-cost` | | Fail if total exceeds this |
| `--max-cost-per-call` | | Fail if any single call exceeds this |

**Examples:**

```bash
tokenlens check . --max-monthly-cost 100
tokenlens check . --max-cost-per-call 0.05
tokenlens check src/ --config tokenlens.config.json --format json
```

---

## `tokenlens init`

Initialize TokenLens in a project (config file + git hooks).

```bash
tokenlens init [OPTIONS]
```

| Flag | Description |
|------|-------------|
| `--hooks/--no-hooks` | Install git pre-commit hook (default: yes) |
| `--config/--no-config` | Create config file (default: yes) |
| `--hook` | Specific hook to install (e.g., `pre-commit`, `pre-push`) |

**Examples:**

```bash
tokenlens init
tokenlens init --no-hooks
tokenlens init --hook pre-push
```

---

## `tokenlens diff`

Show cost difference between two git revisions.

```bash
tokenlens diff [PATH] [OPTIONS]
```

| Flag | Short | Description |
|------|-------|-------------|
| `--base` | | Base git ref (default: HEAD~1) |
| `--head` | | Head git ref (default: working tree) |
| `--volume` | `-n` | Calls/month |
| `--format` | `-f` | Output format: `table`, `json` |
| `--fail-on-increase` | | Exit 1 if cost increased |
| `--config` | `-c` | Path to config file |

**Examples:**

```bash
tokenlens diff .
tokenlens diff . --base main --head feature-branch
tokenlens diff . --fail-on-increase
```

---

## `tokenlens audit`

Audit for cost optimization opportunities. Finds expensive calls and suggests cheaper alternatives.

```bash
tokenlens audit [PATH] [OPTIONS]
```

| Flag | Short | Description |
|------|-------|-------------|
| `--volume` | `-n` | Calls/month |
| `--format` | `-f` | Output format: `table`, `json` |
| `--config` | `-c` | Path to config file |

**Examples:**

```bash
tokenlens audit .
tokenlens audit src/ --volume 5000 --format json
```

---

## `tokenlens fix`

Apply cost-saving model swaps to source files.

```bash
tokenlens fix [PATH] [OPTIONS]
```

| Flag | Short | Description |
|------|-------|-------------|
| `--volume` | `-n` | Calls/month |
| `--config` | `-c` | Path to config file |
| `--dry-run` | | Preview changes without applying |
| `--provider` | | Target provider for swaps |
| `--min-savings` | | Minimum monthly savings to suggest |
| `--format` | `-f` | Output format: `table`, `json` |

**Examples:**

```bash
tokenlens fix . --dry-run
tokenlens fix src/ --provider openai --min-savings 10
tokenlens fix . --format json
```

---

## `tokenlens price`

Look up model pricing.

```bash
tokenlens price [PROVIDER] [MODEL] [OPTIONS]
```

| Flag | Description |
|------|-------------|
| `--input-tokens` | Input token count for cost calculation |
| `--output-tokens` | Output token count for cost calculation |
| `--volume`, `-n` | Calls/month |
| `--list` | List current models |
| `--list-all` | List all models including legacy |
| `--format`, `-f` | Output format: `table`, `json` |
| `--compare` | Compare with another model |

**Examples:**

```bash
tokenlens price anthropic claude-sonnet-4-6
tokenlens price openai gpt-4o --input-tokens 1000 --output-tokens 500
tokenlens price --list
tokenlens price anthropic claude-opus-4-6 --compare openai gpt-4o
```

---

## `tokenlens calibrate`

Calibrate estimates using production usage data from provider APIs.

```bash
tokenlens calibrate [PATH] [OPTIONS]
```

| Flag | Short | Description |
|------|-------|-------------|
| `--provider` | | Provider to calibrate from |
| `--dry-run` | | Preview without saving |
| `--days` | | Days of usage data to fetch (default: 30) |
| `--format` | `-f` | Output format: `table`, `json` |
| `--config` | `-c` | Path to config file |

**Examples:**

```bash
tokenlens calibrate . --provider anthropic --days 7
tokenlens calibrate . --dry-run
```

---

## `tokenlens update-pricing`

Update local pricing data. By default refreshes from bundled provider data; with `--dynamic`, fetches live prices from LiteLLM's community database.

```bash
tokenlens update-pricing [OPTIONS]
```

| Flag | Description |
|------|-------------|
| `--dynamic` | Fetch live pricing from LiteLLM community database at runtime |
| `--provider` | Only update pricing for a specific provider |
| `--dry-run` | Show what would be updated without writing changes |

**Examples:**

```bash
tokenlens update-pricing                          # Refresh from bundled data
tokenlens update-pricing --dynamic                # Fetch live from LiteLLM DB
tokenlens update-pricing --dynamic --provider openai  # Live prices for OpenAI only
tokenlens update-pricing --dynamic --dry-run      # Preview live price changes
```

---

## Global options

| Flag | Short | Description |
|------|-------|-------------|
| `--version` | `-v` | Show version |
| `--help` | | Show help |

## Environment variables

| Variable | Description |
|----------|-------------|
| `TOKENLENS_VOLUME` | Default call volume (overrides config) |
| `TOKENLENS_CONFIG` | Path to config file |

## Config file

TokenLens looks for `tokenlens.config.json` in the current directory and parent directories.

```json
{
  "defaultVolume": 1000,
  "ignore": ["**/test/**", "**/node_modules/**"],
  "overrides": [
    { "pattern": "src/batch/**", "volume": 50000 }
  ],
  "budgets": {
    "warn": 0.01,
    "block": 0.05,
    "maxMonthlyCost": 500,
    "requireApproval": 100,
    "approvers": ["@platform-team"]
  }
}
```
