# Supported Models

TokenLens tracks pricing for models across 5 providers. Pricing is bundled and updated via `tokenlens update-pricing`.

## Anthropic

| Model ID | Name | Input $/1M | Output $/1M | Context | Capabilities |
|----------|------|-----------|------------|---------|--------------|
| `claude-opus-4-6` | Claude Opus 4.6 | $5.00 | $25.00 | 1M | Code, Reasoning, Vision |
| `claude-sonnet-4-6` | Claude Sonnet 4.6 | $3.00 | $15.00 | 200K | Code, Reasoning, Vision |
| `claude-haiku-3-5` | Claude Haiku 3.5 | $0.80 | $4.00 | 200K | Code, General |

## OpenAI

| Model ID | Name | Input $/1M | Output $/1M | Context | Capabilities |
|----------|------|-----------|------------|---------|--------------|
| `gpt-4o` | GPT-4o | $2.50 | $10.00 | 128K | Code, Reasoning, Vision |
| `gpt-4o-mini` | GPT-4o Mini | $0.15 | $0.60 | 128K | Code, General |
| `o3` | o3 | $10.00 | $40.00 | 200K | Reasoning, Code |
| `o3-mini` | o3 Mini | $1.10 | $4.40 | 200K | Reasoning, Code |

## Google

| Model ID | Name | Input $/1M | Output $/1M | Context | Capabilities |
|----------|------|-----------|------------|---------|--------------|
| `gemini-3.1-pro-preview` | Gemini 3.1 Pro | $2.00 | $12.00 | 1M | Code, Reasoning, Vision, Search |
| `gemini-2.5-flash` | Gemini 2.5 Flash | $0.15 | $0.60 | 1M | Code, General |
| `gemini-2.0-flash` | Gemini 2.0 Flash | $0.10 | $0.40 | 1M | Code, General |

## xAI

| Model ID | Name | Input $/1M | Output $/1M | Context | Capabilities |
|----------|------|-----------|------------|---------|--------------|
| `grok-3` | Grok 3 | $3.00 | $15.00 | 131K | Code, Reasoning |
| `grok-3-mini` | Grok 3 Mini | $0.30 | $0.50 | 131K | Code, General |

## Perplexity

| Model ID | Name | Input $/1M | Output $/1M | Context | Capabilities |
|----------|------|-----------|------------|---------|--------------|
| `sonar-pro` | Sonar Pro | $3.00 | $15.00 | 200K | Search, General |
| `sonar-reasoning-pro` | Sonar Reasoning Pro | $2.00 | $8.00 | 128K | Search, Reasoning |
| `sonar` | Sonar | $1.00 | $1.00 | 128K | Search, General |

## Pricing features

All providers support standard input/output pricing. Additional pricing tiers where available:

| Feature | Anthropic | OpenAI | Google | xAI | Perplexity |
|---------|-----------|--------|--------|-----|------------|
| Prompt caching | ✓ | ✓ | ✓ | ✓ | ✗ |
| Batch pricing | ✓ | ✓ | ✗ | ✓ | ✗ |
| Extended context pricing | ✓ | ✗ | ✓ | ✗ | ✗ |

## Model aliases

TokenLens resolves common aliases automatically:

```
gpt-4o-2024-11-20  →  gpt-4o
claude-opus-4-6-20250805  →  claude-opus-4-6
xai/grok-3  →  grok-3
```

## Adding models

Pricing data lives in `src/tokenlens/providers/data/<provider>.json`. See [Contributing](contributing.md) for how to add or update models.
