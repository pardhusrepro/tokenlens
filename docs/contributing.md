# Contributing

## Dev setup

```bash
git clone https://github.com/pardhusrepro/tokenlens.git
cd tokenlens
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

## Running tests

```bash
# All tests with coverage
make test

# Or directly
pytest --cov=tokenlens

# Specific test file
pytest tests/unit/test_scanner.py

# With verbose output
pytest -v
```

## Linting and formatting

```bash
# Lint
make lint
# or: ruff check src/ tests/

# Format
make format
# or: ruff format src/ tests/

# Type check
make typecheck
# or: mypy src/tokenlens
```

## Project structure

```
src/tokenlens/
├── cli/            # Typer CLI commands
├── scanner/        # Code scanning (detects LLM API calls)
├── estimator/      # Cost estimation logic
├── providers/      # Pricing database and model lookup
│   └── data/       # JSON pricing files per provider
├── recommender/    # Smart alternative suggestions
├── fixer/          # Auto-fix model IDs in source
├── enforcer/       # Budget enforcement logic
├── mcp/            # MCP server for AI agents
├── config/         # Config loading and resolution
├── models/         # Pydantic data models
├── telemetry/      # OpenTelemetry integration
└── utils/          # Shared utilities
```

## Adding a new provider

1. Create `src/tokenlens/providers/data/<provider>.json`:

```json
{
  "provider": "newprovider",
  "last_updated": "2026-05-23",
  "last_verified": "2026-05-23",
  "source": "https://newprovider.com/pricing",
  "models": [
    {
      "id": "model-id",
      "name": "Model Name",
      "aliases": [],
      "status": "current",
      "input_cost_per_million": 1.0,
      "output_cost_per_million": 5.0,
      "context_window": 128000,
      "max_output_tokens": 8192,
      "supports_vision": false,
      "supports_tools": true,
      "supports_prompt_caching": false,
      "supports_reasoning": false,
      "supports_computer_use": false,
      "capabilities": ["code", "general"]
    }
  ]
}
```

2. Add the provider to the `Provider` enum in `src/tokenlens/models/`.

3. Add scanner patterns for the provider's SDK in `src/tokenlens/scanner/`.

4. Add tests in `tests/unit/test_providers.py`.

## Adding or updating models

Edit the relevant `src/tokenlens/providers/data/<provider>.json` file. Required fields:

- `id` — The model ID used in API calls
- `name` — Human-readable name
- `input_cost_per_million` — Cost per 1M input tokens (USD)
- `output_cost_per_million` — Cost per 1M output tokens (USD)
- `context_window` — Max context in tokens
- `max_output_tokens` — Max output in tokens
- `capabilities` — Array of: `code`, `reasoning`, `general`, `creative`, `vision`, `search`

Optional fields: `aliases`, `cache_read_input_cost_per_million`, `batch_input_cost_per_million`, `knowledge_cutoff`, etc.

## Adding scanner patterns

Scanner patterns live in `src/tokenlens/scanner/`. To detect a new SDK:

1. Add regex patterns that match the API call syntax
2. Extract: provider, model ID, file path, line number
3. Add test cases in `tests/unit/test_scanner.py`

## Pull request guidelines

- Run `make test lint typecheck` before submitting
- Keep PRs focused — one feature or fix per PR
- Update pricing data separately from code changes
- Add tests for new functionality
- Follow existing code style (enforced by ruff)
