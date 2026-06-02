"""A from-scratch implementation of Drain (He et al., "Drain: An Online Log Parsing Approach
with Fixed Depth Tree", ICWS 2017).

A log line is routed through a fixed-depth tree — first by its token count, then by its leading
tokens — to a small set of candidate clusters. At the leaf, the most similar cluster (by
token-position overlap above a threshold) absorbs the line, generalising any differing
positions to a wildcard. If nothing matches, a new cluster is born. Every step is O(depth),
with no scan of the full corpus.
"""

from __future__ import annotations

from dataclasses import dataclass, field

WILDCARD = "<*>"


@dataclass
class LogCluster:
    cluster_id: int
    tokens: list[str]
    size: int = 1

    @property
    def template(self) -> str:
        return " ".join(self.tokens)


@dataclass
class _Node:
    children: dict[str, _Node] = field(default_factory=dict)
    clusters: list[LogCluster] = field(default_factory=list)


class Drain:
    def __init__(self, depth: int = 4, sim_threshold: float = 0.4, max_children: int = 100) -> None:
        # `depth` counts the prefix-token layers used to route; keep at least one.
        self.max_depth = max(2, depth)
        self.sim_threshold = sim_threshold
        self.max_children = max_children
        self._by_length: dict[int, _Node] = {}
        self._clusters: dict[int, LogCluster] = {}
        self._next_id = 0

    @property
    def clusters(self) -> list[LogCluster]:
        return list(self._clusters.values())

    def add(self, content: str) -> tuple[LogCluster, bool]:
        tokens = content.split()
        leaf = self._descend(tokens)
        match = self._best_match(leaf.clusters, tokens)

        if match is None:
            cluster = LogCluster(self._next_id, list(tokens))
            self._next_id += 1
            leaf.clusters.append(cluster)
            self._clusters[cluster.cluster_id] = cluster
            return cluster, True

        match.tokens = [t if t == u else WILDCARD for t, u in zip(match.tokens, tokens, strict=True)]
        match.size += 1
        return match, False

    def _descend(self, tokens: list[str]) -> _Node:
        node = self._by_length.get(len(tokens))
        if node is None:
            node = _Node()
            self._by_length[len(tokens)] = node

        for depth, token in enumerate(tokens):
            if depth >= self.max_depth - 1:
                break
            key = "*" if self._is_variable(token) else token
            child = node.children.get(key)
            if child is None:
                if len(node.children) >= self.max_children:
                    key = "*"
                child = node.children.get(key)
                if child is None:
                    child = _Node()
                    node.children[key] = child
            node = child
        return node

    def _best_match(self, clusters: list[LogCluster], tokens: list[str]) -> LogCluster | None:
        best: LogCluster | None = None
        best_sim = -1.0
        for cluster in clusters:
            if len(cluster.tokens) != len(tokens):
                continue
            sim = self._similarity(cluster.tokens, tokens)
            if sim > best_sim:
                best_sim, best = sim, cluster
        if best is not None and best_sim >= self.sim_threshold:
            return best
        return None

    @staticmethod
    def _similarity(template: list[str], tokens: list[str]) -> float:
        if not template:
            return 1.0
        matches = sum(1 for t, u in zip(template, tokens, strict=True) if t == u or t == WILDCARD)
        return matches / len(template)

    @staticmethod
    def _is_variable(token: str) -> bool:
        return token == WILDCARD or token.startswith("<") or any(ch.isdigit() for ch in token)
