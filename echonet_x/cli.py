"""CLI Runner for EchoNet-X v2."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import uvicorn

from .config import load_config
from .inputs import iter_synthetic, iter_video_source
from .pipeline import EchoNetXPipeline
from .privacy import HashChainedAuditLog
from .synthetic import SCENARIOS


def _cmd_web(args: argparse.Namespace) -> int:
    print(f"[EchoNet-X v2] Starting Live Dashboard at http://{args.host}:{args.port}")
    uvicorn.run("echonet_x.web.app:app", host=args.host, port=args.port, reload=False)
    return 0


def _cmd_replay(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    pipe = EchoNetXPipeline(cfg=cfg, persist_artifacts=not args.no_persist)
    if args.scenario:
        stream = iter_synthetic(
            args.scenario,
            width=int(cfg["video"]["width"]),
            height=int(cfg["video"]["height"]),
            fps=int(cfg["video"]["fps"]),
            sample_rate=int(cfg["audio"]["sample_rate"]),
            seed=args.seed,
        )
    elif args.video:
        stream = iter_video_source(
            args.video,
            wav_path=args.audio,
            width=int(cfg["video"]["width"]),
            height=int(cfg["video"]["height"]),
            target_fps=int(cfg["video"]["fps"]),
            sample_rate=int(cfg["audio"]["sample_rate"]),
            max_frames=args.max_frames,
        )
    elif args.webcam is not None:
        stream = iter_video_source(
            args.webcam,
            width=int(cfg["video"]["width"]),
            height=int(cfg["video"]["height"]),
            target_fps=int(cfg["video"]["fps"]),
            sample_rate=int(cfg["audio"]["sample_rate"]),
            max_frames=args.max_frames or 60,
        )
    elif args.rtsp:
        stream = iter_video_source(
            args.rtsp,
            width=int(cfg["video"]["width"]),
            height=int(cfg["video"]["height"]),
            target_fps=int(cfg["video"]["fps"]),
            sample_rate=int(cfg["audio"]["sample_rate"]),
            max_frames=args.max_frames or 60,
        )
    else:
        print("Provide one of: --scenario, --video, --webcam, or --rtsp", file=sys.stderr)
        return 2

    peak_conf = 0.0
    peak_tier = "NORMAL"
    tier_rank = {"NORMAL": 0, "VERIFY": 1, "DISPATCH_108": 2, "MULTI_UNIT_CRITICAL": 3}
    alerts = 0
    for inp in stream:
        out = pipe.process_step(inp)
        if out.fusion.confidence > peak_conf:
            peak_conf = out.fusion.confidence
        if tier_rank[out.fusion.tier.value] > tier_rank[peak_tier]:
            peak_tier = out.fusion.tier.value
        if out.alert_emitted:
            alerts += 1
            print(
                f"  ALERT [{out.event_id}] t={out.frame_meta['timestamp_sec']:.1f}s "
                f"tier={out.fusion.tier.value} conf={out.fusion.confidence:.2f} "
                f"mode={out.fusion.fusion_mode} vis={out.camera_health.visibility_score:.0f}%"
            )
    art = pipe.flush_pending_event() or pipe._last_artifact
    summary = {
        "source": args.scenario or args.video or args.rtsp or f"webcam:{args.webcam}",
        "peak_tier": peak_tier,
        "peak_confidence": round(peak_conf, 3),
        "alerts_emitted": alerts,
        "evidence_sha256": art.sha256_hash if art else None,
        "evidence_path": art.evidence_path if art else None,
        "raw_disk_writes": pipe.privacy.raw_disk_writes,
    }
    print(json.dumps(summary, indent=2))
    return 0


def _cmd_verify_audit(args: argparse.Namespace) -> int:
    log = HashChainedAuditLog(Path(args.audit_log))
    res = log.verify_chain()
    print(json.dumps(res, indent=2))
    return 0 if res["valid"] else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EchoNet-X v2 — Theme 3 Road Safety PoC")
    parser.add_argument("--config", default=None, help="Path to YAML config file")
    sub = parser.add_subparsers(dest="command", required=True)

    p_web = sub.add_parser("web", help="Launch live FastAPI web dashboard")
    p_web.add_argument("--host", default="127.0.0.1")
    p_web.add_argument("--port", type=int, default=8000)
    p_web.set_defaults(func=_cmd_web)

    p_rep = sub.add_parser("replay", help="Run pipeline on synthetic scenario, MP4+WAV, webcam, or RTSP")
    p_rep.add_argument("--scenario", choices=list(SCENARIOS.keys()), default=None)
    p_rep.add_argument("--video", default=None)
    p_rep.add_argument("--audio", default=None)
    p_rep.add_argument("--webcam", type=int, default=None)
    p_rep.add_argument("--rtsp", default=None)
    p_rep.add_argument("--seed", type=int, default=42)
    p_rep.add_argument("--max-frames", type=int, default=None)
    p_rep.add_argument("--no-persist", action="store_true")
    p_rep.set_defaults(func=_cmd_replay)

    p_aud = sub.add_parser("verify-audit", help="Verify DPDP Rule 6 SHA-256 hash-chained audit log")
    p_aud.add_argument("--audit-log", default="runtime/audit_log.jsonl")
    p_aud.set_defaults(func=_cmd_verify_audit)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
