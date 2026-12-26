"""Golden-Hour Nearest Trauma Center vs. PHC Readiness Card.

Uses an offline illustrative JSON seed of Odisha / Khurda district NH-16 & SH
corridor facilities. Computes Haversine distance, road-winding tortuosity ETA
under clear/night/rain_fog conditions, and Golden-Hour remaining window.
Never fabricates live bed/ICU/OT counts!
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import REPO_ROOT


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometers between two WGS84 coordinates."""
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


class TraumaReadinessAdvisor:
    """Ranks offline Odisha/Khurda trauma centers vs. stabilization PHCs/CHCs."""

    def __init__(self, cfg: Optional[Dict[str, Any]] = None) -> None:
        cfg = cfg or {}
        raw_path = cfg.get("facilities_file", "echonet_x/data/odisha_khurda_facilities.json")
        path = Path(raw_path)
        if not path.is_absolute():
            path = REPO_ROOT / path
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        self.metadata: Dict[str, Any] = data.get("metadata", {})
        self.facilities: List[Dict[str, Any]] = data.get("facilities", [])
        self.golden_hour_min = float(cfg.get("golden_hour_min", 60.0))
        self.speeds = {
            "clear": float(cfg.get("speed_kmh_clear", 48.0)),
            "night": float(cfg.get("speed_kmh_night", 38.0)),
            "rain_fog": float(cfg.get("speed_kmh_rain_fog", 28.0)),
        }

    def recommend(
        self,
        latitude: float,
        longitude: float,
        weather_condition: str = "clear",
        critical_trauma: bool = False,
        top_k: int = 4,
    ) -> Dict[str, Any]:
        cond = weather_condition if weather_condition in self.speeds else "clear"
        speed_kmh = max(10.0, self.speeds[cond])

        ranked: List[Dict[str, Any]] = []
        for fac in self.facilities:
            straight_km = haversine_km(latitude, longitude, float(fac["latitude"]), float(fac["longitude"]))
            tortuosity = 1.18 if fac.get("road_class") == "NH" else 1.28
            road_km = straight_km * tortuosity
            eta_min = (road_km / speed_kmh) * 60.0
            remaining_min = self.golden_hour_min - eta_min
            is_trauma = int(fac.get("tier_rank", 4)) <= 2
            ranked.append(
                {
                    "id": fac["id"],
                    "name": fac["name"],
                    "type": fac["type"],
                    "tier_rank": int(fac.get("tier_rank", 4)),
                    "is_trauma_capable": is_trauma,
                    "straight_line_km": round(straight_km, 2),
                    "est_road_km": round(road_km, 2),
                    "est_ambulance_eta_min": round(eta_min, 1),
                    "golden_hour_remaining_min": round(remaining_min, 1),
                    "within_golden_hour": eta_min <= self.golden_hour_min,
                    "capabilities": list(fac.get("capabilities", [])),
                    "live_bed_status": fac.get("live_bed_status", "NOT_CONNECTED_VERIFY_VIA_108"),
                    "contact_channel": fac.get("contact_channel", "108 / 112"),
                }
            )

        ranked_by_eta = sorted(ranked, key=lambda r: r["est_ambulance_eta_min"])
        nearest_any = ranked_by_eta[0] if ranked_by_eta else None
        trauma_only = [r for r in ranked_by_eta if r["is_trauma_capable"]]
        nearest_trauma = trauma_only[0] if trauma_only else nearest_any

        # If critical trauma and a Level-1/2 facility is within ~35 min ETA, prefer direct trauma bypass
        primary = nearest_trauma if (critical_trauma and nearest_trauma and nearest_trauma["est_ambulance_eta_min"] <= 35.0) else nearest_any

        return {
            "verification_status": self.metadata.get("verification_status", "ILLUSTRATIVE_OFFLINE_SEED"),
            "disclaimer": self.metadata.get("disclaimer", "Live bed counts NOT connected."),
            "weather_condition": cond,
            "assumed_ambulance_speed_kmh": speed_kmh,
            "golden_hour_min": self.golden_hour_min,
            "primary_recommendation": primary,
            "nearest_stabilization": nearest_any,
            "nearest_trauma_capable": nearest_trauma,
            "candidates": ranked_by_eta[:top_k],
            "odisha_context_2024": self.metadata.get("state_reference_2024", {}),
        }
