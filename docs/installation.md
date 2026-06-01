# Installation

## pip (recommended)

```bash
pip install tokenlens
```

## pipx (isolated environment)

```bash
pipx install tokenlens
```

## From source

```bash
git clone https://github.com/pardhusrepro/tokenlens.git
cd tokenlens
pip install -e '.[dev]'
```

## Shell completions

```bash
# Bash
tokenlens --install-completion bash

# Zsh
tokenlens --install-completion zsh

# Fish
tokenlens --install-completion fish
```

Restart your shell after installing completions.

## Verify installation

```bash
tokenlens --version
# tokenlens 1.0.0
```

## Requirements

- Python 3.11+
- No API keys needed for local scanning

## Optional extras

```bash
# OpenTelemetry support for production calibration
pip install tokenlens[telemetry]

# All extras (dev + telemetry)
pip install tokenlens[all]
```
