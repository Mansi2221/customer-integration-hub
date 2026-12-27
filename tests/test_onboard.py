"""Tests for customer onboarding flow."""

from __future__ import annotations

from pathlib import Path
from textwrap import dedent

import pytest
import yaml

from cli.onboard import CustomerConfig, provision_customer_directory, run_connectivity_tests, validate_config


@pytest.fixture
def valid_config_file(tmp_path: Path) -> Path:
    """Write a minimal valid customer config to a temp file."""
    config = {
        "customer_id": "test-corp",
        "tier": "starter",
        "region": "us-west-2",
        "model": {
            "provider": "anthropic",
            "endpoint": "https://api.anthropic.com/v1",
            "model_id": "claude-sonnet-4-20250514",
            "api_key_env": "MODEL_API_KEY",
        },
        "rag": {
            "vector_db": "qdrant",
            "endpoint": "http://localhost:6333",
            "collection": "test-docs",
            "chunk_size": 256,
            "overlap": 25,
        },
        "guardrails": {
            "pii_detection": True,
            "topic_boundaries": ["support"],
            "max_tokens_per_request": 2048,
        },
    }
    path = tmp_path / "config.yaml"
    path.write_text(yaml.dump(config))
    return path


@pytest.fixture
def invalid_config_file(tmp_path: Path) -> Path:
    """Write a config missing required fields."""
    path = tmp_path / "bad_config.yaml"
    path.write_text(yaml.dump({"customer_id": "broken"}))
    return path


class TestValidateConfig:
    def test_valid_config_parses(self, valid_config_file: Path) -> None:
        config = validate_config(valid_config_file)
        assert config.customer_id == "test-corp"
        assert config.tier == "starter"
        assert config.model.provider == "anthropic"
        assert config.rag.chunk_size == 256

    def test_invalid_config_raises(self, invalid_config_file: Path) -> None:
        with pytest.raises(Exception):
            validate_config(invalid_config_file)

    def test_defaults_applied(self, valid_config_file: Path) -> None:
        config = validate_config(valid_config_file)
        assert config.model.api_key_env == "MODEL_API_KEY"


class TestProvisionDirectory:
    def test_creates_directory_structure(self, tmp_path: Path) -> None:
        customer_dir = provision_customer_directory(tmp_path, "acme-corp")
        assert customer_dir.exists()
        assert (customer_dir / "deployments").exists()
        assert (customer_dir / "logs").exists()

    def test_idempotent(self, tmp_path: Path) -> None:
        provision_customer_directory(tmp_path, "acme-corp")
        customer_dir = provision_customer_directory(tmp_path, "acme-corp")
        assert customer_dir.exists()


class TestConnectivityTests:
    def test_returns_results_for_all_services(self, valid_config_file: Path) -> None:
        config = validate_config(valid_config_file)
        results = run_connectivity_tests(config)
        assert len(results) == 2
        services = [r["service"] for r in results]
        assert any("Model API" in s for s in services)
        assert any("Vector DB" in s for s in services)

    def test_results_contain_latency(self, valid_config_file: Path) -> None:
        config = validate_config(valid_config_file)
        results = run_connectivity_tests(config)
        for result in results:
            assert "latency_ms" in result
            assert isinstance(result["latency_ms"], int)
