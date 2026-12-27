# Customer Integration Hub

Multi-tenant CLI for managing customer AI integrations — onboarding, health checks, config sync, and deployment orchestration.

Built for Forward Deployed Engineers who manage AI deployments across multiple customer environments.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Integration Hub CLI                    │
├──────────┬──────────┬──────────┬──────────┬─────────────┤
│ onboard  │  health  │   sync   │  deploy  │    audit    │
├──────────┴──────────┴──────────┴──────────┴─────────────┤
│                   Config Manager                         │
│            (YAML configs per customer)                   │
├─────────────────────────────────────────────────────────┤
│                  Customer Environments                   │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐   │
│  │ Acme AI │  │ Beta Co │  │ Gamma   │  │  ...    │   │
│  │ (prod)  │  │ (stage) │  │ (prod)  │  │         │   │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘   │
│       │            │            │             │         │
│  ┌────▼────────────▼────────────▼─────────────▼────┐   │
│  │          Shared Infrastructure Layer             │   │
│  │   Model Endpoints · Vector DBs · Pipelines       │   │
│  └──────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

## Quick Start

```bash
# Install
pip install -e .

# Onboard a new customer
cih onboard --config templates/customer_config.yaml --customer acme-corp

# Check health across all deployments
cih health --all

# Sync config changes to a customer
cih sync --customer acme-corp --apply

# Deploy with canary rollout
cih deploy --customer acme-corp --strategy canary --canary-percent 10

# Generate audit report
cih audit --customer acme-corp --format markdown --days 30
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `cih onboard` | Validate config, provision resources, run connectivity tests, generate handoff doc |
| `cih health` | Check API latency, model endpoints, pipeline freshness, storage across deployments |
| `cih sync` | Diff customer config vs golden template, apply updates with rollback support |
| `cih deploy` | Blue-green and canary deployments with automatic rollback on health failure |
| `cih audit` | Deployment history, config change trail, compliance report generation |

## Deployment Flow

```
1. Onboard          2. Configure         3. Deploy           4. Monitor
   ┌──────┐           ┌──────┐           ┌──────┐           ┌──────┐
   │Validate│ ──────▶ │ Sync │ ──────▶  │Canary│ ──────▶  │Health│
   │Config  │         │Config│          │ 10%  │          │Check │
   └──────┘           └──────┘          └──┬───┘          └──┬───┘
                                           │                 │
                                      ┌────▼────┐      ┌────▼────┐
                                      │Promote  │      │  Alert  │
                                      │to 100%  │      │& Rollback│
                                      └─────────┘      └─────────┘
```

## Customer Config

Each customer gets a YAML config in `configs/<customer>/config.yaml`:

```yaml
customer:
  id: acme-corp
  tier: enterprise
  region: us-east-1

model:
  provider: anthropic
  endpoint: https://api.anthropic.com/v1
  model_id: claude-sonnet-4-20250514

rag:
  vector_db: qdrant
  chunk_size: 512
  overlap: 50

guardrails:
  pii_detection: true
  topic_boundaries: ["company-docs", "product-support"]
  max_tokens_per_request: 4096
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Type check
mypy cli/

# Lint
ruff check cli/
```

## License

MIT
