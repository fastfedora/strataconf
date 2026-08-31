"""
Generic construction/fingerprint fixtures for the test suite (stand-ins for domain types).
"""

from dataclasses import dataclass, field

from pydantic import BaseModel


@dataclass
class HalsteadMetrics:
    unique_operators: int = 0
    volume: float = 0.0


@dataclass
class CyclomaticComplexityMetrics:
    total: float = 0.0


@dataclass
class CodeQualityMetrics:
    halstead: HalsteadMetrics = field(default_factory=HalsteadMetrics)
    cyclomatic_complexity: CyclomaticComplexityMetrics = field(
        default_factory=CyclomaticComplexityMetrics
    )


@dataclass
class FileHalsteadMetrics:
    volume: float = 0.0


@dataclass
class FileCodeQualityMetrics:
    path: str = ""
    halstead: FileHalsteadMetrics = field(default_factory=FileHalsteadMetrics)


class GenerateConfig(BaseModel):
    temperature: float | None = None
    max_tokens: int | None = None
