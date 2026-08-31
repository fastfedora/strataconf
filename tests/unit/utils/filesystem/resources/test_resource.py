import os
import tempfile
from pathlib import Path

import pytest

from strataconf.utils.filesystem import resource


class TestResourceWithFiles:
    """Tests for the resource context manager with file paths."""

    def test_opens_file_path(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("key: value\n")
            temp_path = f.name

        try:
            with resource(temp_path) as file:
                content = file.read()
                assert "key: value" in content
        finally:
            os.unlink(temp_path)

    def test_opens_path_object(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("key: value\n")
            temp_path = Path(f.name)

        try:
            with resource(temp_path) as file:
                content = file.read()
                assert "key: value" in content
        finally:
            temp_path.unlink()

    def test_file_not_found_raises(self):
        with pytest.raises(FileNotFoundError), resource("/nonexistent/path/file.yaml"):
            pass


class TestResourceWithPackages:
    """Tests for the resource context manager with package resources."""

    def test_opens_package_absolute(self):
        with resource("package://fixtures/configs/defaults.yaml") as file:
            content = file.read()
            assert "setting:" in content

    def test_package_not_found_raises(self):
        with (
            pytest.raises(ValueError, match="Package .* not found"),
            resource("package://nonexistent_package/file.yaml"),
        ):
            pass

    def test_resource_not_found_raises(self):
        with (
            pytest.raises(FileNotFoundError, match="not found in package"),
            resource("package://fixtures/nonexistent/file.yaml"),
        ):
            pass

    def test_invalid_package_path_raises(self):
        with (
            pytest.raises(ValueError, match="Missing package name or path"),
            resource("package://invalid_path_no_slash"),
        ):
            pass

    def test_unresolved_package_path_raises(self):
        """Package paths must be fully resolved (package://)."""
        with (
            pytest.raises(ValueError, match="must be fully resolved"),
            resource("package:file.yaml"),
        ):
            pass


class TestResourceIntegration:
    """Integration tests for resource with OmegaConf."""

    def test_works_with_omegaconf_load(self):
        from omegaconf import OmegaConf

        with resource("package://fixtures/configs/defaults.yaml") as file:
            config = OmegaConf.load(file)
            assert "setting" in config

    def test_nested_includes_scenario(self):
        """Test the real-world scenario of loading configs with includes."""
        from omegaconf import OmegaConf

        with resource("package://fixtures/configs/scenarios/sample.yaml") as file:
            config = OmegaConf.load(file)
            # This file has includes, but OmegaConf.load doesn't process them
            # It should at least load the file correctly
            assert "includes" in config
            assert "setting" in config
