# Quick Start

Get cost estimates for your LLM API calls in under 5 minutes.

## 1. Install

```bash
pip install tokenlens
```

## 2. Scan your project

```bash
tokenlens estimate .
```

TokenLens scans `.py`, `.ts`, and `.js` files for LLM API calls and estimates monthly costs.

Example output:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            TokenLens Estimate                                │
├──────────────┬──────┬───────────┬──────────────────┬────────┬────────┬──────┤
│ File         │ Line │ Provider  │ Model            │ $/call │ $/month│      │
├──────────────┼──────┼───────────┼──────────────────┼────────┼────────┤      │
│ src/chat.py  │   42 │ anthropic │ claude-sonnet-4-6│ $0.0045│ $4.50  │      │
│ src/embed.py │   18 │ openai    │ gpt-4o           │ $0.0035│ $3.50  │      │
└──────────────┴──────┴───────────┴──────────────────┴────────┴────────┴──────┘

Total estimated monthly cost: $8.00
```

## 3. Set call volume

Default is 1,000 calls/month. Override with `--volume`:

```bash
tokenlens estimate . --volume 10000
tokenlens estimate . --volume high    # 10,000
tokenlens estimate . --volume medium  # 1,000
tokenlens estimate . --volume low     # 100
```

## 4. Check budget compliance

```bash
tokenlens check . --max-monthly-cost 50
```

Exits with code 1 if budget is exceeded — use in CI.

## 5. Get JSON output

```bash
tokenlens estimate . --format json
```

## Next steps

- [CLI Reference](cli-reference.md) — all commands and flags
- [CI Integration](ci-integration.md) — enforce budgets in PRs
- [MCP Integration](mcp-integration.md) — use with AI agents
