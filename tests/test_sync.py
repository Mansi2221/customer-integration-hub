"""Tests for config sync."""

from __future__ import annotations

from pathlib import Path

import yaml

from cli.sync import compute_diff, create_backup, deep_merge, load_config


class TestDeepMerge:
    def test_merges_nested_dicts(self) -> None:
        base = {"a": 1, "nested": {"x": 10, "y": 20}}
        override = {"nested": {"y": 99, "z": 30}}
        result = deep_merge(base, override)
        assert result == {"a": 1, "nested": {"x": 10, "y": 99, "z": 30}}

    def test_override_wins_on_scalar(self) -> None:
        result = deep_merge({"a": 1}, {"a": 2})
        assert result["a"] == 2

    def test_preserves_base_keys(self) -> None:
        result = deep_merge({"a": 1, "b": 2}, {"c": 3})
        assert result == {"a": 1, "b": 2, "c": 3}


class TestLoadConfig:
    def test_loads_yaml(self, tmp_path: Path) -> None:
        path = tmp_path / "test.yaml"
        path.write_text(yaml.dump({"key": "value"}))
        config = load_config(path)
        assert config["key"] == "value"


class TestCreateBackup:
    def test_creates_backup_file(self, tmp_path: Path) -> None:
        config = tmp_path / "config.yaml"
        config.write_text("test: true")
        backup = create_backup(config)
        assert backup.exists()
        assert ".bak.yaml" in backup.name
        assert backup.read_text() == "test: true"


class TestComputeDiff:
    def test_detects_value_change(self) -> None:
        diff = compute_diff({"a": 1}, {"a": 2})
        assert "values_changed" in diff

    def test_no_diff_on_equal(self) -> None:
        diff = compute_diff({"a": 1}, {"a": 1})
        assert not diff
