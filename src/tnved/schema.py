from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass(frozen=True)
class AlternativeCode:
    code: str
    relevance_percent: float
    explanation: str


@dataclass(frozen=True)
class ClassificationResult:
    mode: str
    main_code: str
    main_relevance_percent: float
    alternatives: List[AlternativeCode] = field(default_factory=list)
    explanation: str = ""
    key_features: Dict[str, str] = field(default_factory=dict)
    missing_features: List[str] = field(default_factory=list)
