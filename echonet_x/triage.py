"""Zero-Silo Trauma Triage Output (108 / 112 / NHAI-1033 / iRAD) + 24-Byte IN865 LoRa Packet.

Features:
- Replaces medical-triage-unsafe Green/Yellow/Red/Black labels with actionable
  dispatch tiers: NORMAL, VERIFY, DISPATCH_108, MULTI_UNIT_CRITICAL.
- Builds iRAD/eDAR-compatible JSON payload (explicitly tagged SIMULATED_TRANSPORT
  and DRAFT_SCHEMA_PENDING_MORTH_API).
- Exact 24-byte IN865 SX1262 compact LoRa binary packet serializer & decoder
  with CRC-16-CCITT verification (865–868 MHz Table II 500 mW e.r.p. w/ APC).
- Offline store-and-forward JSONL queue with simulated flush.
- Operator Confirm / False-Alarm feedback loop persisting labeled hard negatives.
"""

from __future__ import annotations

import json
import struct
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import (
    CODE_TO_TIER,
    TIER_TO_CODE,
    AudioResult,
    CameraHealthResult,
    DispatchTier,
    FusionResult,
    VisionResult,
)

# Exact 24-byte big-endian struct layout:
#   B (1): version_flags  [bits 7..4 = version(2), bit3=degraded_vis, bit2=audio_clipped, bit1=dwell_ok, bit0=simulated]
#   H (2): node_id
#   H (2): seq_id
#   I (4): epoch_sec (UTC unix seconds)
#   i (4): lat_e6 (latitude * 1e6)
#   i (4): lon_e6 (longitude * 1e6)
#   B (1): tier_conf      [bits 7..6 = tier(0..3), bits 5..0 = conf(0..63 -> 0..100%)]
#   B (1): vis_score      [0..100]
#   B (1): anom_health_bits [b7=screech, b6=impact, b5=glass, b4=horn, b3=silence, b2=frozen, b1=glare, b0=rain_fog]
#   B (1): imu_peak_dg    [peak g * 10, clamped 0..255]
#   B (1): dwell_ds       [dwell sec * 10, clamped 0..255]
#   H (2): crc16_ccitt    [over first 22 bytes]
# Total: 1+2+2+4+4+4+1+1+1+1+1+2 = 24 bytes
LORA_PACKET_STRUCT = struct.Struct(">BHHIiiBBBBBH")
assert LORA_PACKET_STRUCT.size == 24, f"Expected 24 bytes, got {LORA_PACKET_STRUCT.size}"
PACKET_VERSION = 2


def crc16_ccitt(data: bytes, init: int = 0xFFFF) -> int:
    """Standard CRC-16-CCITT (poly 0x1021) for LoRa frame integrity."""
    crc = init
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def encode_in865_packet(
    *,
    node_id: int,
    seq_id: int,
    epoch_sec: int,
    latitude: float,
    longitude: float,
    tier: DispatchTier,
    confidence: float,
    vis_score: float,
    imu_peak_g: float,
    dwell_sec: float,
    degraded_vis: bool,
    audio_clipped: bool,
    dwell_confirmed: bool,
    audio_probs: Dict[str, float],
    health_flags: List[str],
    simulated: bool = True,
) -> bytes:
    """Serialize alert state into an exact 24-byte IN865 SX1262 LoRa packet."""
    version_flags = (
        ((PACKET_VERSION & 0x0F) << 4)
        | (0x08 if degraded_vis else 0)
        | (0x04 if audio_clipped else 0)
        | (0x02 if dwell_confirmed else 0)
        | (0x01 if simulated else 0)
    )
    tier_code = TIER_TO_CODE[tier] & 0x03
    conf_6bit = max(0, min(63, int(round(max(0.0, min(1.0, confidence)) * 63.0))))
    tier_conf = (tier_code << 6) | conf_6bit

    vis_byte = max(0, min(100, int(round(vis_score))))
    imu_dg = max(0, min(255, int(round(max(0.0, imu_peak_g) * 10.0))))
    dwell_ds = max(0, min(255, int(round(max(0.0, dwell_sec) * 10.0))))

    bits = 0
    if audio_probs.get("tire_screech", 0.0) >= 0.40:
        bits |= 0x80
    if audio_probs.get("impact_thud", 0.0) >= 0.40:
        bits |= 0x40
    if audio_probs.get("glass_shatter", 0.0) >= 0.40:
        bits |= 0x20
    if audio_probs.get("air_horn", 0.0) >= 0.45:
        bits |= 0x10
    if audio_probs.get("silence_drop", 0.0) >= 0.40:
        bits |= 0x08
    if "FROZEN_RTSP_FEED" in health_flags:
        bits |= 0x04
    if "HEADLIGHT_GLARE" in health_flags:
        bits |= 0x02
    if "RAIN_FOG_HAZE" in health_flags:
        bits |= 0x01

    lat_e6 = int(round(latitude * 1_000_000))
    lon_e6 = int(round(longitude * 1_000_000))

    header_22 = struct.pack(
        ">BHHIiiBBBBB",
        version_flags,
        int(node_id) & 0xFFFF,
        int(seq_id) & 0xFFFF,
        int(epoch_sec) & 0xFFFFFFFF,
        lat_e6,
        lon_e6,
        tier_conf,
        vis_byte,
        bits,
        imu_dg,
        dwell_ds,
    )
    crc = crc16_ccitt(header_22)
    pkt = header_22 + struct.pack(">H", crc)
    if len(pkt) != 24:
        raise RuntimeError(f"Packet packing error: expected 24 bytes, got {len(pkt)}")
    return pkt


def decode_in865_packet(packet: bytes) -> Dict[str, Any]:
    """Decode and CRC-verify a 24-byte IN865 SX1262 LoRa binary packet."""
    if len(packet) != 24:
        raise ValueError(f"Expected exactly 24 bytes, got {len(packet)}")

    (
        version_flags,
        node_id,
        seq_id,
        epoch_sec,
        lat_e6,
        lon_e6,
        tier_conf,
        vis_byte,
        bits,
        imu_dg,
        dwell_ds,
        crc_rx,
    ) = LORA_PACKET_STRUCT.unpack(packet)

    crc_calc = crc16_ccitt(packet[:22])
    tier_code = (tier_conf >> 6) & 0x03
    conf_6bit = tier_conf & 0x3F

    active_flags: List[str] = []
    for mask, name in (
        (0x80, "tire_screech"),
        (0x40, "impact_thud"),
        (0x20, "glass_shatter"),
        (0x10, "air_horn"),
        (0x08, "silence_drop"),
        (0x04, "frozen_feed"),
        (0x02, "headlight_glare"),
        (0x01, "rain_fog_haze"),
    ):
        if bits & mask:
            active_flags.append(name)

    return {
        "size_bytes": 24,
        "hex": packet.hex().upper(),
        "crc_valid": crc_rx == crc_calc,
        "crc_rx": f"0x{crc_rx:04X}",
        "crc_calc": f"0x{crc_calc:04X}",
        "version": (version_flags >> 4) & 0x0F,
        "degraded_vision": bool(version_flags & 0x08),
        "audio_clipped": bool(version_flags & 0x04),
        "dwell_confirmed": bool(version_flags & 0x02),
        "simulated_transport": bool(version_flags & 0x01),
        "node_id": node_id,
        "seq_id": seq_id,
        "epoch_sec": epoch_sec,
        "latitude": round(lat_e6 / 1_000_000.0, 6),
        "longitude": round(lon_e6 / 1_000_000.0, 6),
        "tier": CODE_TO_TIER[tier_code].value,
        "confidence": round(conf_6bit / 63.0, 3),
        "visibility_score": vis_byte,
        "imu_peak_g": round(imu_dg / 10.0, 1),
        "dwell_sec": round(dwell_ds / 10.0, 1),
        "signal_flags": active_flags,
        "rf_spec": "IN865 (865-868 MHz, Table II 500 mW e.r.p. w/ APC — SIMULATED)",
    }


def _dispatch_targets(tier: DispatchTier) -> List[str]:
    if tier == DispatchTier.MULTI_UNIT_CRITICAL:
        return ["108_ALS_AMBULANCE", "112_ODISHA_POLICE", "NHAI_1033_HIGHWAY_PATROL", "FIRE_EXTRICATION_STANDBY", "IRAD_EDAR_DRAFT"]
    if tier == DispatchTier.DISPATCH_108:
        return ["108_AMBULANCE", "112_LOCAL_OUTPOST", "IRAD_EDAR_DRAFT"]
    if tier == DispatchTier.VERIFY:
        return ["CONTROL_ROOM_OPERATOR_VERIFY", "NEAREST_PATROL_PING"]
    return []


def build_irad_payload(
    *,
    event_id: str,
    node_cfg: Dict[str, Any],
    fusion: FusionResult,
    health: CameraHealthResult,
    vision: VisionResult,
    audio: AudioResult,
    imu_peak_g: float,
    sha256_hash: Optional[str] = None,
    trauma_summary: Optional[Dict[str, Any]] = None,
    simulated_transport: bool = True,
) -> Dict[str, Any]:
    """Generate iRAD/eDAR-compatible emergency dispatch JSON draft."""
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    return {
        "schema_version": "echonet_x_irad_edar_draft_v2.0",
        "integration_status": "DRAFT_SCHEMA_PENDING_OFFICIAL_MORTH_NIC_API",
        "transport_mode": "SIMULATED_TRANSPORT" if simulated_transport else "LIVE_FIELD_TRANSPORT",
        "event_id": event_id,
        "timestamp_utc": now_iso,
        "source_node": {
            "node_id": int(node_cfg.get("node_id", 1042)),
            "site_name": node_cfg.get("site_name", "Demo Blackspot"),
            "chainage_km": node_cfg.get("chainage_km", "NH-16 km 391.4"),
            "coordinate_source": "STATIC_FLASH_STORED_FIXED_POLE",
            "latitude": float(node_cfg.get("latitude", 20.1825)),
            "longitude": float(node_cfg.get("longitude", 85.6164)),
            "owner_track": node_cfg.get("owner_track", "DISTRICT_ROAD_SAFETY_COMMITTEE_ODISHA"),
        },
        "dispatch": {
            "tier": fusion.tier.value,
            "medical_label_policy": "REPLACED_GREEN_YELLOW_RED_BLACK_WITH_DISPATCH_TIERS",
            "confidence": fusion.confidence,
            "raw_confidence": fusion.raw_confidence,
            "fusion_mode": fusion.fusion_mode,
            "effective_weights": fusion.effective_weights,
            "dwell_confirmed": vision.dwell_confirmed,
            "stopped_dwell_sec": vision.stopped_dwell_sec,
            "targets": _dispatch_targets(fusion.tier),
        },
        "sensor_telemetry": {
            "camera_visibility_score": health.visibility_score,
            "camera_status": health.status.value,
            "degraded_vision": health.degraded_vision,
            "health_flags": health.flags,
            "audio_backend": audio.backend,
            "audio_clipped": audio.clipped,
            "audio_dominant_event": audio.dominant_event,
            "audio_class_probs": audio.class_probs,
            "imu_peak_g": round(float(imu_peak_g), 2),
        },
        "privacy_and_evidence": {
            "dpdp_ref": "DPDP Rules 2025 (Enforced May 13, 2027)",
            "raw_continuous_storage": False,
            "evidence_sha256": sha256_hash,
            "clip_anonymization": "EDGE_BLURRED_FACES_AND_PLATES",
        },
        "nearest_trauma_recommendation": trauma_summary,
    }


class LoRaStoreAndForwardQueue:
    """Offline store-and-forward queue for simulated IN865 SX1262 LoRa alerts."""

    def __init__(self, queue_path: str | Path, link_up: bool = True) -> None:
        self.queue_path = Path(queue_path)
        self.queue_path.parent.mkdir(parents=True, exist_ok=True)
        self.link_up = bool(link_up)
        self._seq: int = 0
        self.sent_history: List[Dict[str, Any]] = []

    def next_seq(self) -> int:
        self._seq = (self._seq + 1) & 0xFFFF
        return self._seq

    def enqueue_or_send(self, event_id: str, packet_bytes: bytes, irad_payload: Dict[str, Any]) -> Dict[str, Any]:
        decoded = decode_in865_packet(packet_bytes)
        record = {
            "event_id": event_id,
            "queued_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "transport_status": "SIMULATED_SENT" if self.link_up else "QUEUED_OFFLINE",
            "simulated_hardware": "SX1262_IN865_500mW_ERP_APC",
            "packet": decoded,
            "tier": irad_payload["dispatch"]["tier"],
            "retries": 0,
        }
        if self.link_up:
            self.sent_history.append(record)
            self.sent_history = self.sent_history[-50:]
        else:
            with self.queue_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, separators=(",", ":")) + "\n")
        return record

    def pending_count(self) -> int:
        if not self.queue_path.exists():
            return 0
        with self.queue_path.open("r", encoding="utf-8") as fh:
            return sum(1 for ln in fh if ln.strip())

    def pending_items(self, limit: int = 20) -> List[Dict[str, Any]]:
        if not self.queue_path.exists():
            return []
        items: List[Dict[str, Any]] = []
        with self.queue_path.open("r", encoding="utf-8") as fh:
            for ln in fh:
                if ln.strip():
                    items.append(json.loads(ln))
        return items[-limit:]

    def flush(self) -> Dict[str, Any]:
        if not self.queue_path.exists():
            return {"flushed": 0, "remaining": 0, "link_up": self.link_up}
        if not self.link_up:
            return {"flushed": 0, "remaining": self.pending_count(), "link_up": False}
        all_items: List[Dict[str, Any]] = []
        with self.queue_path.open("r", encoding="utf-8") as fh:
            for ln in fh:
                if ln.strip():
                    all_items.append(json.loads(ln))
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        for rec in all_items:
            rec["transport_status"] = "SIMULATED_FLUSHED"
            rec["flushed_utc"] = now_iso
            self.sent_history.append(rec)
        self.sent_history = self.sent_history[-50:]
        self.queue_path.unlink(missing_ok=True)
        return {"flushed": len(all_items), "remaining": 0, "link_up": True}


class OperatorFeedbackStore:
    """Persists Confirm / False-Alarm operator labels as hard-negative training records."""

    def __init__(self, feedback_path: str | Path) -> None:
        self.feedback_path = Path(feedback_path)
        self.feedback_path.parent.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        *,
        event_id: str,
        verdict: str,  # "CONFIRM_CRASH" or "FALSE_ALARM"
        reason: str = "",
        operator_id: str = "control_room_demo",
        snapshot_meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        verdict_norm = verdict.upper().strip()
        if verdict_norm not in ("CONFIRM_CRASH", "FALSE_ALARM"):
            raise ValueError("verdict must be CONFIRM_CRASH or FALSE_ALARM")
        entry = {
            "event_id": event_id,
            "verdict": verdict_norm,
            "reason": reason.strip()[:240],
            "operator_id": operator_id,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "epoch_ms": int(time.time() * 1000),
            "snapshot_meta": snapshot_meta or {},
        }
        with self.feedback_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, separators=(",", ":")) + "\n")
        return entry

    def read_recent(self, limit: int = 30) -> List[Dict[str, Any]]:
        if not self.feedback_path.exists():
            return []
        out: List[Dict[str, Any]] = []
        with self.feedback_path.open("r", encoding="utf-8") as fh:
            for ln in fh:
                if ln.strip():
                    out.append(json.loads(ln))
        return list(reversed(out[-limit:]))
