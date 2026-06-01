# MCP Integration

TokenLens exposes an MCP (Model Context Protocol) server so AI agents can query pricing, estimate costs, and apply optimizations.

## Starting the MCP server

```bash
python -m tokenlens.mcp
```

The server communicates over stdio using JSON-RPC.

## Available tools

### `suggest_model`

Suggest the cheapest LLM model capable of handling a given task.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `task` | string | Yes | Description of the task |
| `provider` | string | No | Restrict to a specific provider |
| `max_cost_per_million_tokens` | number | No | Maximum cost ceiling |

**Example request:**

```json
{"method": "tools/call", "params": {"name": "suggest_model", "arguments": {"task": "Summarize a 10-page legal document", "provider": "anthropic"}}}
```

### `estimate_cost`

Estimate the cost of an LLM API call.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `provider` | string | Yes | Provider name |
| `model` | string | Yes | Model ID |
| `input_tokens` | integer | Yes | Input token count |
| `output_tokens` | integer | Yes | Output token count |
| `requests_per_day` | integer | No | For monthly projection |
| `use_batch` | boolean | No | Use batch pricing |
| `use_cache` | boolean | No | Use cached input pricing |

### `audit`

Scan a directory for LLM API calls and suggest cheaper models.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `directory` | string | Yes | Path to scan |
| `volume` | integer | No | Calls/month (default: 1000) |

### `apply_recommendations`

Apply model swap recommendations to source files.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `directory` | string | Yes | Path to project |
| `volume` | integer | No | Calls/month (default: 1000) |
| `dry_run` | boolean | No | Preview without writing |
| `recommendations` | array | No | Specific swaps to apply |

## Integration with Claude Code

Add to your Claude Code MCP config (`~/.claude/mcp.json`):

```json
{
  "mcpServers": {
    "tokenlens": {
      "command": "python",
      "args": ["-m", "tokenlens.mcp"],
      "env": {}
    }
  }
}
```

Claude Code can then call TokenLens tools directly during coding sessions to check costs and suggest cheaper models.

## Integration with Cursor

Add to Cursor's MCP settings (`.cursor/mcp.json` in your project):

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

## Example workflow

1. Agent writes code using `claude-opus-4-6`
2. Agent calls `estimate_cost` → sees $0.045/call
3. Agent calls `suggest_model` with the task description
4. Gets recommendation for `claude-sonnet-4-6` at $0.018/call (60% savings)
5. Agent calls `apply_recommendations` to swap the model ID

## Protocol details

- Transport: stdio (stdin/stdout)
- Format: JSON-RPC 2.0
- Methods: `tools/list`, `tools/call`
