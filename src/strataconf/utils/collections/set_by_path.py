from collections.abc import MutableMapping
from typing import Any


def set_by_path(obj: dict, path: str, value: Any) -> dict:
    """
    Set `value` at the dot-separated `path` within `obj`, creating intermediate dictionaries as
    needed, and return `obj`.

    Covers dot-separated string keys, the format Config paths use. Any intermediate value that is
    not a mapping is replaced with a new dictionary. For instance, `set_by_path({}, "a.b.c", 1)`
    returns `{"a": {"b": {"c": 1}}}`.

    Args:
        obj: The dictionary to modify in place.
        path: A dot-separated path of string keys.
        value: The value to set at the leaf of the path.

    Returns:
        The modified `obj`, for convenience.
    """
    target = obj
    keys = path.split(".")

    for key in keys[:-1]:
        branch = target.get(key)
        if not isinstance(branch, MutableMapping):
            branch = {}
            target[key] = branch
        target = branch

    target[keys[-1]] = value

    return obj
