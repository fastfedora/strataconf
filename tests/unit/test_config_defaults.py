from dataclasses import dataclass

import pytest

from strataconf import Config
from strataconf.config_defaults import config_defaults


@dataclass
class Options:
    verbose: bool = False
    level: int = 0


def make_config(values: dict) -> Config:
    config = Config()
    config.add_defaults(values)
    return config


class TestConfigDefaultsValidation:
    def test_missing_config_source_raises_at_decoration(self):
        with pytest.raises(ValueError, match="argument or declare a `config` parameter"):

            @config_defaults("some.path")
            def no_config_source(value: int = 1) -> int:
                return value


class TestConfigDefaults:
    def test_fills_unpassed_parameters_from_config(self):
        config = make_config({"section": {"name": "from-config", "count": 5}})

        @config_defaults("section")
        def func(config: Config, name: str = "default", count: int = 0) -> tuple:
            return (name, count)

        assert func(config=config) == ("from-config", 5)

    def test_explicitly_passed_values_are_not_overridden(self):
        config = make_config({"section": {"name": "from-config"}})

        @config_defaults("section")
        def func(config: Config, name: str = "default") -> str:
            return name

        assert func(config=config, name="explicit") == "explicit"

    def test_explicitly_passed_none_is_left_alone(self):
        # Passing None explicitly must not be replaced by the config default
        config = make_config({"section": {"name": "from-config"}})

        @config_defaults("section")
        def func(config: Config, name: str | None = "default") -> str | None:
            return name

        assert func(config=config, name=None) is None

    def test_falls_back_to_signature_default_when_config_lacks_key(self):
        config = make_config({"section": {"other": 1}})

        @config_defaults("section")
        def func(config: Config, name: str = "sig-default") -> str:
            return name

        assert func(config=config) == "sig-default"

    def test_no_config_value_returns_unmodified(self):
        @config_defaults("section")
        def func(config: Config | None = None, name: str = "sig-default") -> str:
            return name

        assert func(config=None) == "sig-default"

    def test_missing_config_section_returns_unmodified(self):
        config = make_config({"other": {}})

        @config_defaults("section")
        def func(config: Config, name: str = "sig-default") -> str:
            return name

        assert func(config=config) == "sig-default"

    def test_mapping_value_is_instantiated_to_typed_parameter(self):
        config = make_config({"section": {"options": {"verbose": True, "level": 2}}})

        @config_defaults("section")
        def func(config: Config, options: Options | None = None) -> Options | None:
            return options

        assert func(config=config) == Options(verbose=True, level=2)

    def test_transformer_is_applied(self):
        config = make_config({"section": {"name": "lower"}})

        @config_defaults("section", transformers={"name": str.upper})
        def func(config: Config, name: str = "default") -> str:
            return name

        assert func(config=config) == "LOWER"


class TestConfigDefaultsFromDecoratorArgument:
    def test_config_instance_fills_function_without_config_param(self):
        config = make_config({"section": {"name": "from-config", "count": 5}})

        @config_defaults("section", config)
        def func(name: str = "default", count: int = 0) -> tuple:
            return (name, count)

        assert func() == ("from-config", 5)

    def test_callable_provider_is_resolved_on_each_call(self):
        config = make_config({"section": {"name": "from-provider"}})

        @config_defaults("section", lambda: config)
        def func(name: str = "default") -> str:
            return name

        assert func() == "from-provider"
