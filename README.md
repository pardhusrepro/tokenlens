# TokenLens

[![PyPI](https://img.shields.io/pypi/v/tokenlens)](https://pypi.org/project/tokenlens/)
[![Python](https://img.shields.io/pypi/pyversions/tokenlens)](https://pypi.org/project/tokenlens/)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![CI](https://github.com/pardhusrepro/tokenlens/actions/workflows/ci.yml/badge.svg)](https://github.com/pardhusrepro/tokenlens/actions)

**FinOps CLI for LLM API costs.** Scan code, estimate token spend, recommend cheaper models, and block over-budget PRs.

---

## Quick Start

```bash
pip install tokenlens
tokenlens estimate .
```

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          TokenLens Estimate                                │
├─────────────┬──────┬───────────┬──────────────────┬─────────┬────────────┤
│ File        │ Line │ Provider  │ Model            │ $/call  │ $/month    │
├─────────────┼──────┼───────────┼──────────────────┼─────────┼────────────┤
│ src/chat.py │   42 │ anthropic │ claude-opus-4-6  │ $0.0450 │ $45.00     │
│ src/sum.py  │   15 │ openai    │ gpt-4o           │ $0.0035 │  $3.50     │
└─────────────┴──────┴───────────┴──────────────────┴─────────┴────────────┘
Total estimated monthly cost: $48.50
```

## Features

| Feature | Description |
|---------|-------------|
| **Code Scanner** | Detects LLM API calls in `.py`, `.ts`, `.js` files |
| **Cost Estimation** | Projects monthly costs from token counts and pricing data |
| **Smart Recommendations** | Suggests cheaper models with equivalent capabilities |
| **Auto-Fix** | Rewrites model IDs in source files automatically |
| **Budget Enforcement** | Pre-commit hooks and CI gates for cost control |
| **MCP Integration** | AI agent tools via Model Context Protocol |
| **Calibration** | Corrects estimates with real provider usage data |
| **Multi-Provider** | Anthropic, OpenAI, Google, xAI, Perplexity |

## CLI Commands

```bash
tokenlens estimate .                    # Estimate costs
tokenlens check . --max-monthly-cost 500  # CI budget gate
tokenlens audit .                       # Find savings opportunities
tokenlens fix . --dry-run               # Preview model swaps
tokenlens diff . --base main            # Cost diff between branches
tokenlens price anthropic claude-sonnet-4-6  # Look up pricing
tokenlens calibrate . --provider openai # Calibrate from production
tokenlens init                          # Set up config + hooks
tokenlens update-pricing                # Refresh pricing data (--dynamic for live)
```

## CI Integration

```yaml
# .github/workflows/tokenlens.yml
- run: pip install tokenlens
- run: tokenlens check . --max-monthly-cost 500
```

Fails the build if estimated costs exceed your budget. See [CI Integration docs](docs/ci-integration.md).

## Pricing Updates

TokenLens ships with bundled pricing data updated each release. For the latest prices:

```bash
tokenlens update-pricing              # Refresh from static provider data
tokenlens update-pricing --dynamic    # Fetch live prices from LiteLLM community DB
```

A [GitHub Actions workflow](.github/workflows/sync-pricing.yml) runs daily to keep pricing in sync automatically.

## MCP for AI Agents

TokenLens runs as an MCP server for Claude Code, Cursor, and other AI agents:

```json
{
  "mcpServers": {
    "tokenlens": {
      "command": "python",
      "args": ["-m", "tokenlens.mcp"]
    }
  }
}
```

Tools: `suggest_model`, `estimate_cost`, `audit`, `apply_recommendations`. See [MCP docs](docs/mcp-integration.md).

## Configuration

Create `tokenlens.config.json`:

```json
{
  "defaultVolume": 1000,
  "ignore": ["**/test/**"],
  "overrides": [
    { "pattern": "src/batch/**", "volume": 50000 }
  ],
  "budgets": {
    "block": 0.05,
    "maxMonthlyCost": 500
  }
}
```

## Supported Providers

| Provider | Example Models |
|----------|---------------|
| Anthropic | claude-opus-4-6, claude-sonnet-4-6, claude-haiku-3-5 |
| OpenAI | gpt-4o, gpt-4o-mini, o3, o3-mini |
| Google | gemini-3.1-pro-preview, gemini-2.5-flash |
| xAI | grok-3, grok-3-mini |
| Perplexity | sonar-pro, sonar-reasoning-pro, sonar |

Full list: [Supported Models](docs/supported-models.md)

## Documentation

- [Installation](docs/installation.md)
- [Quick Start](docs/quick-start.md)
- [CLI Reference](docs/cli-reference.md)
- [Supported Models](docs/supported-models.md)
- [CI Integration](docs/ci-integration.md)
- [MCP Integration](docs/mcp-integration.md)
- [FAQ](docs/faq.md)
- [Contributing](docs/contributing.md)

## Development

```bash
git clone https://github.com/pardhusrepro/tokenlens.git
cd tokenlens
pip install -e '.[dev]'
make test
```

## License

Apache-2.0
