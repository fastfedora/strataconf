"""
StrataConf is a layered configuration library for Python.

It merges configuration from three layers — defaults < configs < overrides — and adds file and
package includes, `${...}` interpolation with resolvers, `_target_` object instantiation with typed
coercion, argparse-from-YAML, dataclass/Pydantic field-default seeding, active-configuration
tracking, and configuration fingerprinting. It is built on OmegaConf, with resolvers de-namespaced
for more ergonomic expressions.

Construct a `Config`, load one or more layers, then read merged, interpolated values:

    from strataconf import Config

    config = Config(default_config_package="my_package/configs")
    config.load_defaults("configs/defaults.yaml")
    config.load_config("configs/config.yaml")
    config.add_overrides({"server": {"port": 9000}})

    port = config.get("server.port")

StrataConf was extracted from the configuration system of refactor-arena as a standalone,
dependency-light library.
"""

# The re-exports below are ordered to present the public API (Config first), not alphabetically.
# ruff: noqa: I001
from importlib.metadata import version

from .config import Config
from .args_parser import ConfigArgsParser
from .field_parser import ConfigFieldParser
from .config_defaults import config_defaults
from .resolvers import exec_resolver, register_resolver, unregister_resolver
from .fingerprint import create_fingerprint, current_fingerprint
from .utils.config import get_config_item_names, get_config_items
from .utils.ui import confirmed_by_user

__version__ = version("strataconf")

__all__ = [
    "Config",
    "ConfigArgsParser",
    "ConfigFieldParser",
    "__version__",
    "config_defaults",
    "confirmed_by_user",
    "create_fingerprint",
    "current_fingerprint",
    "exec_resolver",
    "get_config_item_names",
    "get_config_items",
    "register_resolver",
    "unregister_resolver",
]
