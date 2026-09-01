import inspect
from collections.abc import Callable, Mapping
from functools import wraps
from typing import Any, get_type_hints

from .config import Config
from .utils.typing import to_type


def config_defaults[T](
    config_path: str,
    config: Config | Callable[[], Config] | None = None,
    *,
    transformers: dict[str, Callable[[Any], Any]] | None = None,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """
    Decorator that fills the values for parameters that are not passed with the defaults from config.

    The configuration is taken from the `config` argument when provided, which can be either a
    `Config` instance or a zero-argument callable that returns one (resolved on each call). When
    `config` is not provided, it is read from the decorated function's `config` parameter instead,
    which must then be present.

    Parameters that are passed as None are not filled with the defaults. If a complex type is defined
    for a parameter and the config value is a mapping, the type is instantiated using that mapping.

    Args:
        config_path: Path in config to get defaults from.
        config: The configuration to read defaults from, or a callable returning it. When omitted,
            the decorated function must declare a `config` parameter that supplies it at call time.
        transformers: Optional dict mapping param names to transformation functions that take the
            config value and return the transformed value.
    """

    def decorator(function: Callable[..., T]) -> Callable[..., T]:
        type_hints = get_type_hints(function)
        signature = inspect.signature(function)

        if config is None and "config" not in signature.parameters:
            raise ValueError(
                f"Function {function.__name__} decorated with @config_defaults must be passed a "
                f"`config` argument or declare a `config` parameter"
            )

        @wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            bound = signature.bind(*args, **kwargs)
            # DON'T apply defaults yet - we need to know what was actually passed

            if config is not None:
                active_config = config() if callable(config) else config
            else:
                active_config = bound.arguments.get("config")

            if active_config is None:
                return function(*args, **kwargs)

            config_section = active_config.get(config_path)
            if not config_section:
                return function(*args, **kwargs)

            for param_name in signature.parameters:
                if param_name == "config":
                    continue

                # Only fill if parameter was NOT passed at all
                if param_name not in bound.arguments:
                    config_value = config_section.get(param_name)
                    if config_value is not None:
                        if transformers and param_name in transformers:
                            config_value = transformers[param_name](config_value)
                        elif isinstance(config_value, Mapping) and param_name in type_hints:
                            param_type = type_hints[param_name]
                            config_value = to_type(config_value, param_type)

                        bound.arguments[param_name] = config_value

            # Now apply defaults for any remaining unset parameters
            bound.apply_defaults()

            return function(**bound.arguments)

        return wrapper

    return decorator
