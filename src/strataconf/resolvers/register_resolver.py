from omegaconf import OmegaConf, Resolver


def register_resolver(name: str, resolver: Resolver, *, replace: bool = False) -> None:
    """
    Register a resolver for use in `${name:...}` interpolations.

    Resolvers are registered globally with OmegaConf, so a resolver registered here is available to
    every config in the process and all OmegaConf instances, not just a single `Config` instance.

    Args:
        name: The name the resolver is invoked by, e.g., `env` for `${env:...}`.
        resolver: The function that computes the resolved value from the interpolation arguments.
        replace: Whether to replace an existing resolver of the same name. When False (the default),
            an already-registered name is left untouched.
    """
    if replace or not OmegaConf.has_resolver(name):
        OmegaConf.register_new_resolver(name, resolver, replace=replace)
