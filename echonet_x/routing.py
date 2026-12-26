"""Dijkstra Shortest-Path Ambulance Routing on Random Simulated Road Maps.

Strictly scoped to Theme 3 (Golden-Hour Emergency Dispatch Simulation):
given a crash pole node, computes the shortest travel-time route via
min-heap Dijkstra to the nearest hospital (Trauma Center vs. PHC/CHC),
accounting for road class (NH / SH / rural), weather (clear / night / rain_fog),
and dynamically blocked/flooded road segments.

All maps generated here are SIMULATED_OFFLINE_MAP graphs — NOT live traffic
or verified hospital bed feeds.
"""

from __future__ import annotations

import heapq
import math
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple


WEATHER_SPEED_FACTOR: Dict[str, float] = {
    "clear": 1.0,
    "night": 0.80,
    "rain_fog": 0.58,
}

ROAD_BASE_SPEED_KMH: Dict[str, float] = {
    "NH": 60.0,
    "SH": 44.0,
    "RURAL": 28.0,
}

GOLDEN_HOUR_MIN = 60.0


@dataclass
class RoadNode:
    id: str
    name: str
    x_km: float
    y_km: float
    kind: str  # "crash" | "junction" | "hospital"
    facility_type: Optional[str] = None  # "TRAUMA_CENTER" | "PHC_CHC"
    tier_rank: Optional[int] = None  # 1/2 = trauma-capable, 3/4 = PHC/CHC

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "x_km": round(self.x_km, 2),
            "y_km": round(self.y_km, 2),
            "kind": self.kind,
            "facility_type": self.facility_type,
            "tier_rank": self.tier_rank,
        }


@dataclass
class RoadEdge:
    id: str
    u: str
    v: str
    distance_km: float
    road_class: str  # "NH" | "SH" | "RURAL"
    base_speed_kmh: float
    congestion_factor: float = 1.0  # >1.0 means slower
    blocked: bool = False

    def travel_time_min(self, weather: str = "clear") -> float:
        factor = WEATHER_SPEED_FACTOR.get(weather, 1.0)
        eff_speed = max(8.0, (self.base_speed_kmh * factor) / max(1.0, self.congestion_factor))
        return (self.distance_km / eff_speed) * 60.0

    def to_dict(self, weather: str = "clear") -> Dict[str, Any]:
        return {
            "id": self.id,
            "u": self.u,
            "v": self.v,
            "distance_km": round(self.distance_km, 2),
            "road_class": self.road_class,
            "base_speed_kmh": round(self.base_speed_kmh, 1),
            "congestion_factor": round(self.congestion_factor, 2),
            "blocked": self.blocked,
            "travel_time_min": round(self.travel_time_min(weather), 2),
        }


@dataclass
class RoadMap:
    seed: int
    area_km: float
    crash_node_id: str
    nodes: Dict[str, RoadNode] = field(default_factory=dict)
    edges: List[RoadEdge] = field(default_factory=list)
    adjacency: Dict[str, List[Tuple[str, RoadEdge]]] = field(default_factory=dict)

    def add_edge(self, edge: RoadEdge) -> None:
        self.edges.append(edge)
        self.adjacency.setdefault(edge.u, []).append((edge.v, edge))
        self.adjacency.setdefault(edge.v, []).append((edge.u, edge))

    def to_dict(self, weather: str = "clear") -> Dict[str, Any]:
        return {
            "map_status": "SIMULATED_OFFLINE_MAP",
            "disclaimer": "Synthetic random road network for Golden-Hour ambulance routing simulation only — NOT live GIS/traffic/bed data.",
            "seed": self.seed,
            "area_km": self.area_km,
            "weather": weather,
            "crash_node_id": self.crash_node_id,
            "nodes": [n.to_dict() for n in self.nodes.values()],
            "edges": [e.to_dict(weather) for e in self.edges],
        }


def _euclid_km(a: RoadNode, b: RoadNode) -> float:
    return math.hypot(a.x_km - b.x_km, a.y_km - b.y_km)


def generate_random_road_map(
    seed: int = 42,
    num_junctions: int = 16,
    num_hospitals: int = 4,
    area_km: float = 16.0,
    blocked_edges: int = 1,
) -> RoadMap:
    """Create a connected random rural highway + district road network."""
    rng = random.Random(int(seed))
    num_junctions = max(6, min(40, int(num_junctions)))
    num_hospitals = max(2, min(8, int(num_hospitals)))
    area_km = max(6.0, float(area_km))

    rmap = RoadMap(seed=int(seed), area_km=area_km, crash_node_id="CRASH_0")

    # Place crash node roughly near left/center-left so routes traverse the map nicely
    rmap.nodes["CRASH_0"] = RoadNode(
        id="CRASH_0",
        name="Crash Site (Blackspot Pole)",
        x_km=rng.uniform(0.10 * area_km, 0.28 * area_km),
        y_km=rng.uniform(0.28 * area_km, 0.72 * area_km),
        kind="crash",
    )

    # Spread hospitals across the map with reasonable separation from crash site
    hospital_names = [
        ("AIIMS-Style Trauma Center", "TRAUMA_CENTER", 1),
        ("District Hospital (Trauma L2)", "TRAUMA_CENTER", 2),
        ("Block CHC (Stabilization)", "PHC_CHC", 3),
        ("Rural PHC (First Aid)", "PHC_CHC", 4),
        ("SH Corridor Trauma Unit", "TRAUMA_CENTER", 2),
        ("Panchayat PHC East", "PHC_CHC", 4),
        ("Township CHC North", "PHC_CHC", 3),
        ("Highway Emergency Clinic", "PHC_CHC", 3),
    ]
    placed_pts: List[Tuple[float, float]] = [(rmap.nodes["CRASH_0"].x_km, rmap.nodes["CRASH_0"].y_km)]

    def pick_spaced_point(min_dist: float, x_min: float = 0.08, x_max: float = 0.94) -> Tuple[float, float]:
        for _ in range(120):
            x = rng.uniform(x_min * area_km, x_max * area_km)
            y = rng.uniform(0.08 * area_km, 0.92 * area_km)
            if all(math.hypot(x - px, y - py) >= min_dist for px, py in placed_pts):
                return x, y
        return rng.uniform(x_min * area_km, x_max * area_km), rng.uniform(0.08 * area_km, 0.92 * area_km)

    for idx in range(num_hospitals):
        name, ftype, tier = hospital_names[idx % len(hospital_names)]
        # Keep Trauma Centers slightly farther on average to illustrate bypass vs. PHC trade-off
        xmin = 0.45 if ftype == "TRAUMA_CENTER" else 0.28
        hx, hy = pick_spaced_point(area_km * 0.16, x_min=xmin, x_max=0.93)
        placed_pts.append((hx, hy))
        hid = f"HOSP_{idx + 1}"
        rmap.nodes[hid] = RoadNode(
            id=hid,
            name=name,
            x_km=hx,
            y_km=hy,
            kind="hospital",
            facility_type=ftype,
            tier_rank=tier,
        )

    for idx in range(num_junctions):
        jx, jy = pick_spaced_point(area_km * 0.11, x_min=0.07, x_max=0.93)
        placed_pts.append((jx, jy))
        jid = f"J_{idx + 1}"
        rmap.nodes[jid] = RoadNode(
            id=jid,
            name=f"Junction {idx + 1}",
            x_km=jx,
            y_km=jy,
            kind="junction",
        )

    # Guarantee connectivity via Prim's minimum spanning tree first
    node_ids = list(rmap.nodes.keys())
    in_tree: Set[str] = {node_ids[0]}
    remaining: Set[str] = set(node_ids[1:])
    added_pairs: Set[Tuple[str, str]] = set()
    edge_counter = 1

    def make_edge(u: str, v: str, is_backbone: bool = False) -> RoadEdge:
        nonlocal edge_counter
        straight = _euclid_km(rmap.nodes[u], rmap.nodes[v])
        tortuosity = rng.uniform(1.06, 1.28)
        dist = max(0.35, straight * tortuosity)
        if is_backbone:
            rclass = rng.choices(["NH", "SH", "RURAL"], weights=[0.35, 0.45, 0.20])[0]
        else:
            rclass = rng.choices(["NH", "SH", "RURAL"], weights=[0.18, 0.42, 0.40])[0]
        cong = round(rng.uniform(1.0, 1.45), 2) if rng.random() < 0.30 else 1.0
        eid = f"E_{edge_counter}"
        edge_counter += 1
        return RoadEdge(
            id=eid,
            u=u,
            v=v,
            distance_km=dist,
            road_class=rclass,
            base_speed_kmh=ROAD_BASE_SPEED_KMH[rclass],
            congestion_factor=cong,
            blocked=False,
        )

    while remaining:
        best_pair: Optional[Tuple[str, str]] = None
        best_d = float("inf")
        for u in in_tree:
            for v in remaining:
                d = _euclid_km(rmap.nodes[u], rmap.nodes[v])
                if d < best_d:
                    best_d = d
                    best_pair = (u, v)
        assert best_pair is not None
        u, v = best_pair
        pair = (min(u, v), max(u, v))
        added_pairs.add(pair)
        rmap.add_edge(make_edge(u, v, is_backbone=True))
        in_tree.add(v)
        remaining.remove(v)

    # Add realistic alternate loops (2-3 nearest neighbors per node)
    for u in node_ids:
        neighbors = sorted(
            (v for v in node_ids if v != u),
            key=lambda v: _euclid_km(rmap.nodes[u], rmap.nodes[v]),
        )[:3]
        for v in neighbors:
            pair = (min(u, v), max(u, v))
            if pair in added_pairs:
                continue
            if rng.random() < 0.65:
                added_pairs.add(pair)
                rmap.add_edge(make_edge(u, v, is_backbone=False))

    # Optionally mark 1-2 non-critical loop edges blocked (e.g., flooded rural culvert)
    if blocked_edges > 0 and len(rmap.edges) > len(node_ids):
        candidates = [e for e in rmap.edges if rmap.nodes[e.u].kind != "crash" and rmap.nodes[e.v].kind != "crash"]
        rng.shuffle(candidates)
        marked = 0
        for edge in candidates:
            if marked >= blocked_edges:
                break
            edge.blocked = True
            # Ensure crash node still reaches at least one hospital
            check = dijkstra_shortest_path(rmap, rmap.crash_node_id, weather="clear")
            if check["primary_route"] is None:
                edge.blocked = False
            else:
                marked += 1

    return rmap


def dijkstra_shortest_path(
    rmap: RoadMap,
    start_id: str,
    target_id: Optional[str] = None,
    weather: str = "clear",
    blocked_edge_ids: Optional[Sequence[str]] = None,
    prefer_trauma: bool = False,
) -> Dict[str, Any]:
    """Run min-heap Dijkstra from `start_id` using weather-adjusted travel time (min)."""
    if start_id not in rmap.nodes:
        raise ValueError(f"Unknown start node: {start_id}")
    if target_id is not None and target_id not in rmap.nodes:
        raise ValueError(f"Unknown target node: {target_id}")

    cond = weather if weather in WEATHER_SPEED_FACTOR else "clear"
    blocked_set = set(blocked_edge_ids or ())

    dist_min: Dict[str, float] = {start_id: 0.0}
    dist_km: Dict[str, float] = {start_id: 0.0}
    prev_node: Dict[str, Optional[str]] = {start_id: None}
    prev_edge: Dict[str, Optional[str]] = {start_id: None}
    visited: Set[str] = set()
    explored_order: List[str] = []

    pq: List[Tuple[float, str]] = [(0.0, start_id)]

    while pq:
        cur_t, u = heapq.heappop(pq)
        if u in visited:
            continue
        visited.add(u)
        explored_order.append(u)

        if target_id is not None and u == target_id:
            break

        for v, edge in rmap.adjacency.get(u, []):
            if edge.blocked or edge.id in blocked_set or v in visited:
                continue
            cand_t = cur_t + edge.travel_time_min(cond)
            if cand_t < dist_min.get(v, float("inf")):
                dist_min[v] = cand_t
                dist_km[v] = dist_km[u] + edge.distance_km
                prev_node[v] = u
                prev_edge[v] = edge.id
                heapq.heappush(pq, (cand_t, v))

    def reconstruct(dest_id: str) -> Optional[Dict[str, Any]]:
        if dest_id not in dist_min:
            return None
        path_nodes: List[str] = []
        path_edges: List[str] = []
        cur: Optional[str] = dest_id
        while cur is not None:
            path_nodes.append(cur)
            pe = prev_edge.get(cur)
            if pe is not None:
                path_edges.append(pe)
            cur = prev_node.get(cur)
        path_nodes.reverse()
        path_edges.reverse()
        eta = dist_min[dest_id]
        node = rmap.nodes[dest_id]
        return {
            "hospital_id": dest_id,
            "hospital_name": node.name,
            "facility_type": node.facility_type,
            "tier_rank": node.tier_rank,
            "eta_min": round(eta, 2),
            "distance_km": round(dist_km[dest_id], 2),
            "golden_hour_remaining_min": round(GOLDEN_HOUR_MIN - eta, 2),
            "within_golden_hour": eta <= GOLDEN_HOUR_MIN,
            "path_nodes": path_nodes,
            "path_edges": path_edges,
        }

    # Build routes to all hospitals
    hospital_routes: List[Dict[str, Any]] = []
    for n in rmap.nodes.values():
        if n.kind == "hospital":
            r = reconstruct(n.id)
            if r is not None:
                hospital_routes.append(r)
    hospital_routes.sort(key=lambda r: r["eta_min"])

    if target_id is not None:
        primary = reconstruct(target_id)
    elif prefer_trauma:
        trauma_routes = [r for r in hospital_routes if r.get("facility_type") == "TRAUMA_CENTER"]
        primary = trauma_routes[0] if trauma_routes else (hospital_routes[0] if hospital_routes else None)
    else:
        primary = hospital_routes[0] if hospital_routes else None

    return {
        "algorithm": "Dijkstra (min-heap, travel-time weighted)",
        "weather": cond,
        "weather_speed_factor": WEATHER_SPEED_FACTOR[cond],
        "start_node_id": start_id,
        "prefer_trauma": prefer_trauma,
        "nodes_explored": len(explored_order),
        "explored_order": explored_order,
        "primary_route": primary,
        "hospital_routes": hospital_routes,
    }


def simulate_random_hospital_route(
    seed: int = 42,
    num_junctions: int = 16,
    num_hospitals: int = 4,
    area_km: float = 16.0,
    weather: str = "clear",
    prefer_trauma: bool = False,
    blocked_edge_ids: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """One-call helper returning both the generated road map and Dijkstra result."""
    rmap = generate_random_road_map(
        seed=seed,
        num_junctions=num_junctions,
        num_hospitals=num_hospitals,
        area_km=area_km,
    )
    routing = dijkstra_shortest_path(
        rmap,
        start_id=rmap.crash_node_id,
        weather=weather,
        prefer_trauma=prefer_trauma,
        blocked_edge_ids=blocked_edge_ids,
    )
    return {
        "map": rmap.to_dict(weather=weather),
        "routing": routing,
    }
