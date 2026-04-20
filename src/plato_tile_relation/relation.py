"""Explicit tile-to-tile relationships."""
import time
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

class RelationType(Enum):
    DEPENDS_ON = "depends_on"
    EXTENDS = "extends"
    CONTRADICTS = "contradicts"
    SUPPORTS = "supports"
    SUPERSEDES = "supersedes"
    RELATED_TO = "related_to"

@dataclass
class TileRelation:
    source: str
    target: str
    rel_type: RelationType
    strength: float = 1.0
    created_at: float = field(default_factory=time.time)
    metadata: dict = field(default_factory=dict)

class RelationGraph:
    def __init__(self):
        self._out: dict[str, list[TileRelation]] = defaultdict(list)
        self._in: dict[str, list[TileRelation]] = defaultdict(list)
        self._all: list[TileRelation] = []

    def add(self, source: str, target: str, rel_type: str, strength: float = 1.0) -> TileRelation:
        rel = TileRelation(source=source, target=target,
                          rel_type=RelationType(rel_type), strength=strength)
        self._out[source].append(rel)
        self._in[target].append(rel)
        self._all.append(rel)
        return rel

    def remove(self, source: str, target: str, rel_type: str = "") -> bool:
        before = len(self._all)
        rt = RelationType(rel_type) if rel_type else None
        self._out[source] = [r for r in self._out[source]
                            if not (r.target == target and (rt is None or r.rel_type == rt))]
        self._in[target] = [r for r in self._in[target]
                           if not (r.source == source and (rt is None or r.rel_type == rt))]
        self._all = [r for r in self._all
                    if not (r.source == source and r.target == target and (rt is None or r.rel_type == rt))]
        return len(self._all) < before

    def dependents(self, tile_id: str) -> list[str]:
        return [r.source for r in self._in.get(tile_id, []) if r.rel_type == RelationType.DEPENDS_ON]

    def dependencies(self, tile_id: str) -> list[str]:
        return [r.target for r in self._out.get(tile_id, []) if r.rel_type == RelationType.DEPENDS_ON]

    def contradictions(self, tile_id: str) -> list[str]:
        results = []
        for r in self._out.get(tile_id, []):
            if r.rel_type == RelationType.CONTRADICTS:
                results.append(r.target)
        for r in self._in.get(tile_id, []):
            if r.rel_type == RelationType.CONTRADICTS:
                results.append(r.source)
        return results

    def transitive_deps(self, tile_id: str, max_depth: int = 5) -> set[str]:
        visited = set()
        queue = [(tile_id, 0)]
        while queue:
            tid, depth = queue.pop(0)
            if tid in visited or depth >= max_depth:
                continue
            visited.add(tid)
            for dep in self.dependencies(tid):
                if dep not in visited:
                    queue.append((dep, depth + 1))
        visited.discard(tile_id)
        return visited

    def cluster(self, tile_id: str) -> set[str]:
        """Find all tiles transitively connected to tile_id."""
        visited = set()
        queue = [tile_id]
        while queue:
            tid = queue.pop(0)
            if tid in visited:
                continue
            visited.add(tid)
            for r in self._out.get(tid, []):
                if r.target not in visited:
                    queue.append(r.target)
            for r in self._in.get(tid, []):
                if r.source not in visited:
                    queue.append(r.source)
        return visited

    @property
    def stats(self) -> dict:
        types = defaultdict(int)
        for r in self._all:
            types[r.rel_type.value] += 1
        return {"relations": len(self._all), "tiles": len(set(
            [r.source for r in self._all] + [r.target for r in self._all])),
            "types": dict(types)}
