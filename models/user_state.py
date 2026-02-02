from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class FeatureExtraction:
    category: Optional[str] = None
    functionality: Optional[str] = None
    manufacturing: Optional[str] = None
    material: Optional[str] = None
    purpose: Optional[str] = None
    parameters: Dict[str, str] = field(default_factory=dict)
    input_text: str = ""


@dataclass
class PendingQuestion:
    key: str
    prompt: str
    is_critical: bool = True


@dataclass
class UserState:
    user_id: str
    mode: Optional[str] = None
    features: FeatureExtraction = field(default_factory=FeatureExtraction)
    answers: Dict[str, str] = field(default_factory=dict)
    pending_questions: List[PendingQuestion] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)
