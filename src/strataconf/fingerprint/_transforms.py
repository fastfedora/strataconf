import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from packaging.version import Version

# A transform piped onto a fingerprint method: a name with optional arguments, e.g., `minor_version`
# or `exclude(a, b)`.
TRANSFORM_PATTERN = r"[a-z_]+(?:\([\w\-, ]*\))?"

_EXCLUDE_TRANSFORMS = ("exclude", "exclude_recursive")


def _major_version(value: Any) -> str:
    version = Version(str(value))
    if version.release[0] == 0:
        raise ValueError(
            f"The 'major_version' transform is unusable for a 0.x version ('{value}'): every 0.x "
            "release would collapse to '0' and match unrelated releases. Use 'minor_version' or "
            "'release_version' instead."
        )
    return str(version.release[0])


def _minor_version(value: Any) -> str:
    return ".".join(str(part) for part in Version(str(value)).release[:2])


def _release_version(value: Any) -> str:
    return Version(str(value)).base_version


# Transforms applied to each individual value, recursing into collections.
VALUE_TRANSFORMS: dict[str, Callable[[Any], Any]] = {
    "major_version": _major_version,
    "minor_version": _minor_version,
    "release_version": _release_version,
}


def apply_transform(value: Any, transform: str) -> Any:
    """
    Applies a transform to a fingerprint value.

    Version transforms recurse into collections: a scalar is transformed directly, while every
    element of a sequence and every value of a mapping is transformed recursively, preserving the
    shape of the collection. Strings and bytes are treated as scalars.

    The `exclude` and `exclude_recursive` transforms drop the named keys from a mapping, either from
    its top level only or from every level, including in mappings inside sequences. Other values are
    returned unchanged.

    Args:
        value: The value to transform.
        transform: The transform, with any arguments (e.g., `minor_version` or `exclude(a, b)`).

    Returns:
        The transformed value.

    Raises:
        ValueError: If the transform is unknown or its arguments are invalid.
    """
    name, raw_args = _parse_transform(transform)

    if name in _EXCLUDE_TRANSFORMS:
        keys = [key.strip() for key in (raw_args or "").split(",")]
        if not all(keys):
            raise ValueError(
                f"The '{name}' transform requires one or more comma-separated keys: '{transform}'"
            )
        return _exclude_keys(value, frozenset(keys), recursive=name == "exclude_recursive")

    transform_func = VALUE_TRANSFORMS.get(name)
    if transform_func is None:
        available = ", ".join(sorted([*VALUE_TRANSFORMS, *_EXCLUDE_TRANSFORMS]))
        raise ValueError(f"Unknown fingerprint transform '{transform}'. Available: {available}")
    if raw_args is not None:
        raise ValueError(f"The '{name}' transform does not take arguments: '{transform}'")
    return _transform_value(value, transform_func)


def _parse_transform(transform: str) -> tuple[str, str | None]:
    """
    Split a transform into its name and raw arguments. The arguments are `None` if there are no
    parentheses. A malformed transform is returned whole as the name, so it is reported as unknown.
    """
    if not re.fullmatch(TRANSFORM_PATTERN, transform):
        return transform, None
    name, paren, raw_args = transform.partition("(")
    return name, raw_args.removesuffix(")") if paren else None


def _exclude_keys(value: Any, keys: frozenset[str], recursive: bool) -> Any:
    if isinstance(value, Mapping):
        return {
            key: _exclude_keys(item, keys, recursive) if recursive else item
            for key, item in value.items()
            if key not in keys
        }
    if recursive and isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_exclude_keys(item, keys, recursive) for item in value]
    return value


def _transform_value(value: Any, transform_func: Callable[[Any], Any]) -> Any:
    if isinstance(value, Mapping):
        return {key: _transform_value(item, transform_func) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_transform_value(item, transform_func) for item in value]
    return transform_func(value)
