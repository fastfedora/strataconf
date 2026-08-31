def clamp(value: float, low: float | None = None, high: float | None = None) -> float:
    if low is not None:
        value = max(value, low)
    if high is not None:
        value = min(value, high)
    return value
