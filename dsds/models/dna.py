"""Decision DNA — hidden engineering-problem metadata that drives case design.

The scenario is generated FROM the DNA, not the other way around.
Students never see raw DNA during a run; instructors and generators do.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Intensity(str, Enum):
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class DecisionDNA:
    """Quantitative profile of the engineering problem.

    Intensities describe *how much the problem cares* about each dimension.
    A good case's DNA should make one or two dimensions dominate.
    """

    lookup: Intensity = Intensity.MEDIUM
    insertion: Intensity = Intensity.MEDIUM
    deletion: Intensity = Intensity.LOW
    ordering: Intensity = Intensity.NONE
    priority: Intensity = Intensity.NONE
    duplicates: Intensity = Intensity.MEDIUM  # how much duplicates matter
    memory: Intensity = Intensity.MEDIUM
    scalability: Intensity = Intensity.MEDIUM
    concurrency: Intensity = Intensity.LOW
    persistence: Intensity = Intensity.LOW
    realtime: Intensity = Intensity.LOW
    range_query: Intensity = Intensity.NONE
    sequential_scan: Intensity = Intensity.LOW

    # Free-form tags for generators / search
    tags: list[str] = field(default_factory=list)
    notes: str = ""

    def dominant_dimensions(self, threshold: Intensity = Intensity.HIGH) -> list[str]:
        """Dimensions at or above threshold — these should drive the learning objective."""
        order = [
            Intensity.NONE,
            Intensity.LOW,
            Intensity.MEDIUM,
            Intensity.HIGH,
            Intensity.CRITICAL,
        ]
        thresh_i = order.index(threshold)
        dims: list[str] = []
        for name, value in asdict(self).items():
            if name in ("tags", "notes"):
                continue
            if isinstance(value, str):
                try:
                    iv = Intensity(value)
                except ValueError:
                    continue
                if order.index(iv) >= thresh_i:
                    dims.append(name)
        return dims

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        # enums already serialized as values via asdict if we use .value — fix
        for k, v in list(d.items()):
            if isinstance(v, Enum):
                d[k] = v.value
            elif isinstance(v, str) and k not in ("notes",) and k != "tags":
                pass  # already string from Intensity
        return d

    def summary_lines(self) -> list[str]:
        lines = []
        for name, value in self.to_dict().items():
            if name in ("tags", "notes"):
                continue
            lines.append(f"  {name:16s} = {value}")
        if self.tags:
            lines.append(f"  tags: {', '.join(self.tags)}")
        if self.notes:
            lines.append(f"  notes: {self.notes}")
        return lines

    def __str__(self) -> str:
        return "DecisionDNA(\n" + "\n".join(self.summary_lines()) + "\n)"
