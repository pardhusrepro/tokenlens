# FAQ

## Safety

**1. Does TokenLens send my code anywhere?**
No. All scanning and estimation happens locally. No code leaves your machine.

**2. Does it modify my code by default?**
No. Only `tokenlens fix` (without `--dry-run`) writes to files. All other commands are read-only.

**3. Is it safe to run in CI?**
Yes. The `check` and `diff` commands are read-only and only output results. They never modify source files.

**4. Does it need API keys?**
No. Pricing data is bundled locally. API keys are only needed for `calibrate` (to fetch usage data from providers).

**5. Can it accidentally break my code?**
The `fix` command only replaces model ID strings. Use `--dry-run` first to preview changes. Always review diffs before committing.

## Accuracy

**6. How accurate are the cost estimates?**
Estimates use heuristics for token counts (based on prompt patterns in your code). They're directionally correct but not exact — use `calibrate` with production data for precision.

**7. How does it estimate token counts?**
TokenLens analyzes the code around API calls to infer prompt sizes. It uses tiktoken for tokenization and applies multipliers based on detected patterns (templates, RAG, etc.).

**8. What if my prompts are loaded from external files?**
TokenLens estimates based on what it can see in the source. For dynamic prompts, configure volume overrides or use `calibrate` with real usage data.

**9. How often is pricing data updated?**
Bundled pricing is updated with each release. Run `tokenlens update-pricing` to fetch the latest from provider APIs.

**10. Does it account for prompt caching discounts?**
Yes. If your code uses caching patterns, TokenLens factors in reduced input costs where providers support it.

## Features

**11. What languages does it scan?**
Python (`.py`), TypeScript (`.ts`), and JavaScript (`.js`).

**12. What providers are supported?**
Anthropic, OpenAI, Google (Gemini), xAI (Grok), and Perplexity.

**13. Can I add custom providers?**
Yes. Add a JSON file to `src/tokenlens/providers/data/` following the existing format. See [Contributing](contributing.md).

**14. Does it detect SDK calls or raw HTTP?**
Both. It recognizes official SDK patterns (`openai.chat.completions.create`, `anthropic.messages.create`, etc.) and raw HTTP calls to known API endpoints.

**15. Can I ignore certain files or directories?**
Yes. Add patterns to the `ignore` array in `tokenlens.config.json`:
```json
{ "ignore": ["**/test/**", "**/fixtures/**"] }
```

**16. Can different paths have different volumes?**
Yes. Use `overrides` in config:
```json
{ "overrides": [{ "pattern": "src/batch/**", "volume": 50000 }] }
```

**17. What does the `fix` command actually change?**
It replaces model ID strings in your source files (e.g., `"claude-opus-4-6"` → `"claude-sonnet-4-6"`). Nothing else.

**18. Can I restrict fixes to a specific provider?**
Yes: `tokenlens fix . --provider openai`

**19. What's the difference between `estimate` and `audit`?**
`estimate` shows current costs. `audit` shows costs plus optimization recommendations.

**20. How does `diff` work?**
It compares cost estimates between two git refs (default: HEAD~1 vs working tree) and shows the delta.

## Pricing Data

**How do I get the latest model prices?**
Two options: (1) Upgrade TokenLens (`pip install --upgrade tokenlens`) — each release bundles fresh pricing. (2) Run `tokenlens update-pricing --dynamic` to fetch live prices from LiteLLM's community database without upgrading.

**Where does pricing data come from?**
TokenLens sources pricing from [LiteLLM's community-maintained database](https://github.com/BerriAI/litellm), which aggregates pricing across providers. Static snapshots are bundled at release time; `--dynamic` queries the database directly for real-time data.

## Troubleshooting

**21. "No LLM API calls found"**
TokenLens didn't detect any recognized API patterns. Check that your files use standard SDK calls and aren't in an ignored directory.

**22. "Unknown model: xyz"**
The model ID wasn't found in the pricing database. Run `tokenlens update-pricing` or check for typos. Unknown models are skipped but reported.

**23. Volume seems wrong**
Check resolution order: CLI `--volume` > config overrides > `TOKENLENS_VOLUME` env var > config `defaultVolume` > 1000.

**24. Config file not found**
TokenLens searches for `tokenlens.config.json` starting from CWD and walking up. Set `TOKENLENS_CONFIG` env var for explicit path.

**25. CI check passes locally but fails in pipeline**
Ensure the same config file and volume settings are available in CI. Check that `TOKENLENS_VOLUME` isn't set differently in your CI environment.
