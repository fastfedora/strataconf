import pytest

from strataconf.utils.imports import import_symbol


class TestImportSymbol:
    def test_imports_class(self):
        from strataconf import Config

        assert import_symbol("strataconf.Config") is Config

    def test_imports_function(self):
        assert import_symbol("strataconf.utils.imports.import_symbol") is import_symbol

    def test_imports_from_stdlib(self):
        from pathlib import Path

        assert import_symbol("pathlib.Path") is Path

    def test_missing_attribute_raises_value_error(self):
        with pytest.raises(ValueError, match="Cannot import 'NoSuchClass' from 'strataconf'"):
            import_symbol("strataconf.NoSuchClass")

    def test_missing_attribute_preserves_cause(self):
        with pytest.raises(ValueError) as exc_info:
            import_symbol("strataconf.NoSuchClass")

        assert isinstance(exc_info.value.__cause__, AttributeError)

    def test_no_dot_path_raises_value_error(self):
        with pytest.raises(ValueError, match="Invalid import path: justaname"):
            import_symbol("justaname")

    def test_missing_module_raises(self):
        with pytest.raises(ModuleNotFoundError):
            import_symbol("strataconf.no_such_module.thing")
