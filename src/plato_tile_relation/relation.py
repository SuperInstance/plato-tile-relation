"""Tile relations — directed graphs with transitive closure, cycle detection, weights, and paths."""
import time
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
from collections import defaultdict, deque

class RelationType(Enum):
    DEPENDS_ON = "depends_on"
    DERIVED_FROM = "derived_from"
    CONTRADICTS = "contradicts"
    SUPPORTS = "supports"
    CONTAINS = "contains"
    REFERENCES = "references"
    SUPERSEDES = "supersedes"
    RELATED = "related"

class RelationStrength(Enum):
    WEAK = 0.3
    NORMAL = 0.5
    STRONG = 0.8
    CERTAIN = 1.0

@dataclass
class Relation:
    source: str
    target: str
    relation_type: RelationType
    strength: float = 0.5
    bidirectional: bool = False
    metadata: dict = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)

@dataclass
class PathResult:
    source: str
    target: str
    path: list[str]
    relations: list[str]
    total_weight: float
    hops: int

class TileRelation:
    def __init__(self):
        self._outgoing: dict[str, list[Relation]] = defaultdict(list)
        self._incoming: dict[str, list[Relation]] = defaultdict(list)
        self._all: list[Relation] = []
        self._tile_count = 0

    def add(self, source: str, target: str, relation_type: str = "related",
            strength: float = 0.5, bidirectional: bool = False,
            metadata: dict = None) -> Relation:
        rt = RelationType(relation_type)
        rel = Relation(source=source, target=target, relation_type=rt,
                      strength=strength, bidirectional=bidirectional,
                      metadata=metadata or {})
        self._outgoing[source].append(rel)
        self._incoming[target].append(rel)
        self._all.append(rel)
        self._tile_count = len(set(self._tiles()))
        if bidirectional:
            back = Relation(source=target, target=source, relation_type=rt,
                           strength=strength, bidirectional=True, metadata=metadata or {})
            self._outgoing[target].append(back)
            self._incoming[source].append(back)
            self._all.append(back)
        return rel

    def remove(self, source: str, target: str, relation_type: str = "") -> int:
        removed = 0
        for direction, store in [("out", self._outgoing), ("in", self._incoming)]:
            key = source if direction == "out" else target
            other = target if direction == "out" else source
            before = len(store[key])
            if relation_type:
                store[key] = [r for r in store[key] if not (
                    (direction == "out" and r.target == other and r.relation_type.value == relation_type) or
                    (direction == "in" and r.source == other and r.relation_type.value == relation_type))]
            else:
                store[key] = [r for r in store[key] if not (
                    (direction == "out" and r.target == other) or
                    (direction == "in" and r.source == other))]
            removed += before - len(store[key])
        self._all = [r for r in self._all if not (
            (r.source == source and r.target == target) or
            (r.source == target and r.target == source))]
        return removed

    def neighbors(self, tile_id: str, direction: str = "out",
                  relation_type: str = "") -> list[str]:
        store = self._outgoing if direction == "out" else self._incoming
        rels = store.get(tile_id, [])
        if relation_type:
            rels = [r for r in rels if r.relation_type.value == relation_type]
        if direction == "out":
            return list(set(r.target for r in rels))
        return list(set(r.source for r in rels))

    def relations_of(self, tile_id: str) -> list[Relation]:
        outgoing = self._outgoing.get(tile_id, [])
        incoming = self._incoming.get(tile_id, [])
        return outgoing + incoming

    def find_path(self, source: str, target: str, max_depth: int = 10) -> Optional[PathResult]:
        """BFS shortest path."""
        if source == target:
            return PathResult(source, target, [source], [], 0.0, 0)
        visited = {source}
        queue = deque([(source, [source], [], 0.0)])
        while queue:
            current, path, rels, weight = queue.popleft()
            if len(path) > max_depth:
                continue
            for rel in self._outgoing.get(current, []):
                if rel.target in visited:
                    continue
                new_path = path + [rel.target]
                new_rels = rels + [rel.relation_type.value]
                new_weight = weight + (1.0 - rel.strength)
                if rel.target == target:
                    return PathResult(source, target, new_path, new_rels,
                                    round(new_weight, 3), len(new_path) - 1)
                visited.add(rel.target)
                queue.append((rel.target, new_path, new_rels, new_weight))
        return None

    def transitive_closure(self, tile_id: str, max_depth: int = 5) -> set[str]:
        """All tiles reachable from tile_id."""
        reachable = set()
        queue = deque([(tile_id, 0)])
        visited = {tile_id}
        while queue:
            current, depth = queue.popleft()
            if depth >= max_depth:
                continue
            for rel in self._outgoing.get(current, []):
                if rel.target not in visited:
                    visited.add(rel.target)
                    reachable.add(rel.target)
                    queue.append((rel.target, depth + 1))
        return reachable

    def detect_cycles(self) -> list[list[str]]:
        """Find all cycles using DFS."""
        cycles = []
        visited = set()
        path = []
        path_set = set()

        def dfs(node):
            if node in path_set:
                idx = path.index(node)
                cycles.append(path[idx:] + [node])
                return
            if node in visited:
                return
            visited.add(node)
            path.append(node)
            path_set.add(node)
            for rel in self._outgoing.get(node, []):
                dfs(rel.target)
            path.pop()
            path_set.discard(node)

        for tile_id in self._tiles():
            if tile_id not in visited:
                dfs(tile_id)
        return cycles

    def strongly_connected(self) -> list[list[str]]:
        """Find strongly connected components."""
        tiles = list(self._tiles())
        visited = set()
        order = []

        def dfs1(node):
            visited.add(node)
            for rel in self._outgoing.get(node, []):
                if rel.target not in visited:
                    dfs1(rel.target)
            order.append(node)

        for t in tiles:
            if t not in visited:
                dfs1(t)

        reverse_graph = defaultdict(list)
        for rel in self._all:
            reverse_graph[rel.target].append(rel.source)

        visited2 = set()
        components = []

        def dfs2(node, component):
            visited2.add(node)
            component.append(node)
            for neighbor in reverse_graph.get(node, []):
                if neighbor not in visited2:
                    dfs2(neighbor, component)

        for t in reversed(order):
            if t not in visited2:
                component = []
                dfs2(t, component)
                if len(component) > 1:
                    components.append(component)
        return components

    def by_type(self, relation_type: str) -> list[Relation]:
        return [r for r in self._all if r.relation_type.value == relation_type]

    def tiles(self) -> set[str]:
        return self._tiles()

    def _tiles(self) -> set[str]:
        tile_set = set()
        for r in self._all:
            tile_set.add(r.source)
            tile_set.add(r.target)
        return tile_set

    def dependency_order(self) -> list[str]:
        """Topological sort — tiles with no dependencies first."""
        in_degree = defaultdict(int)
        for r in self._all:
            if r.relation_type == RelationType.DEPENDS_ON:
                in_degree[r.source] += 1
        queue = deque([t for t in self._tiles() if in_degree.get(t, 0) == 0])
        order = []
        while queue:
            node = queue.popleft()
            order.append(node)
            for rel in self._outgoing.get(node, []):
                if rel.relation_type == RelationType.DEPENDS_ON:
                    in_degree[rel.target] -= 1
                    if in_degree[rel.target] == 0:
                        queue.append(rel.target)
        return order

    @property
    def stats(self) -> dict:
        types = {}
        for r in self._all:
            types[r.relation_type.value] = types.get(r.relation_type.value, 0) + 1
        return {"relations": len(self._all), "tiles": self._tile_count,
                "types": types, "cycles": len(self.detect_cycles())}
