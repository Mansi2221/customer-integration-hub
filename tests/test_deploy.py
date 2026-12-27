"""Tests for deployment orchestration."""

from __future__ import annotations

from pathlib import Path

from cli.deploy import Deployment, DeployStatus, Strategy, record_deployment


class TestDeployment:
    def test_default_values(self) -> None:
        dep = Deployment(customer_id="test-corp")
        assert dep.strategy == Strategy.CANARY
        assert dep.status == DeployStatus.PENDING
        assert dep.canary_percent == 10
        assert len(dep.id) == 12

    def test_to_dict_serializes_enums(self) -> None:
        dep = Deployment(customer_id="test-corp", strategy=Strategy.BLUE_GREEN)
        data = dep.to_dict()
        assert data["strategy"] == "blue-green"
        assert data["status"] == "pending"


class TestRecordDeployment:
    def test_writes_json_file(self, tmp_path: Path) -> None:
        dep = Deployment(customer_id="test-corp", version="v1.2.0")
        path = record_deployment(tmp_path, dep)
        assert path.exists()
        assert path.suffix == ".json"

    def test_creates_directory_if_missing(self, tmp_path: Path) -> None:
        nested = tmp_path / "deep" / "path"
        dep = Deployment(customer_id="test-corp")
        path = record_deployment(nested, dep)
        assert path.exists()
