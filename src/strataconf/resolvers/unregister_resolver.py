from omegaconf import OmegaConf


def unregister_resolver(name: str) -> bool:
    """
    Unregister a previously registered resolver.

    Like registration, this affects the global OmegaConf resolver registry for the whole process.

    Args:
        name: The name of the resolver to remove, e.g., `exec`.

    Returns:
        True if a resolver with that name existed and was removed, otherwise False.
    """
    return OmegaConf.clear_resolver(name)
