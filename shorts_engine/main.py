from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys

from .catalog import scan_assets
from .history import read_json, record, write_json
from .planner import DEFAULT_BATCH, ShortPlan, plan_batch
from .renderer import render_plan


def _serialize(plans: list[ShortPlan]) -> list[dict]:
    return [plan.to_row() for plan in plans]


def _names(folder: Path, suffixes: set[str]) -> list[str]:
    return sorted(p.name for p in folder.iterdir() if p.is_file() and p.suffix.lower() in suffixes) if folder.is_dir() else []


def main() -> int:
    # Titles carry Devanagari, and a cp1252 console turns a post-upload print into an
    # exception that reports an upload that already succeeded as a failure.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="Generate and optionally upload daily vertical Shorts")
    parser.add_argument("--project-root", type=Path, default=Path("."))
    parser.add_argument("--count", type=int, default=DEFAULT_BATCH)
    parser.add_argument("--date", type=lambda value: date.fromisoformat(value), default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--engine", choices=["v4", "legacy"], default="v4", help="v4 = unique-per-Short engine (in progress); legacy = old template renderer")
    parser.add_argument("--privacy-status", choices=["private", "unlisted", "public"], default="public")
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--keep-temporary-files", action="store_true")
    parser.add_argument("--max-upload", type=int, default=None, help="Max shorts to upload this run (slot-based scheduling)")
    args = parser.parse_args()
    if args.engine == "v4":
        # v4 is built milestone by milestone. Until it passes its QA gates we must not
        # fall back to the legacy template: publishing it is the repetition being removed.
        print("engine v4 is not built yet (milestone S1+); nothing rendered or uploaded. Use --engine legacy for the old renderer.", file=sys.stderr)
        return 2
    root = args.project_root.resolve()
    history_dir = root / ".shorts_work"
    plan_history = history_dir / "plan_history.json"
    upload_history = history_dir / "upload_history.json"
    run_date = args.date or date.today()
    batch_path = history_dir / f"daily_batch_{run_date.isoformat()}.json"
    output_dir = root / "shorts_outputs" / run_date.isoformat()
    output_dir.mkdir(parents=True, exist_ok=True)
    assets = scan_assets(root)
    asset_by_key = {asset.key: asset for asset in assets}
    backgrounds = _names(root / "assets" / "backrounds", {".png", ".jpg", ".jpeg", ".webp"})
    music = _names(root / "assets" / "back_musics", {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"})
    state = read_json(batch_path, {})
    plans: list[ShortPlan] = []
    if state.get("date") == run_date.isoformat() and state.get("plans"):
        try:
            for row in state["plans"]:
                plans.append(ShortPlan.from_row(row, asset_by_key))
        except (KeyError, TypeError, ValueError):
            plans = []
    if plans and len(plans) < args.count:
        # A saved batch smaller than the requested count would otherwise cap the day forever.
        signatures = {plan.signature for plan in plans}
        for extra in plan_batch(assets, plan_history, count=args.count, on_date=run_date, seed=args.seed, backgrounds=backgrounds, music=music):
            if len(plans) >= args.count:
                break
            if extra.signature not in signatures:
                plans.append(extra)
                signatures.add(extra.signature)
        state["plans"] = _serialize(plans)
        write_json(batch_path, state)
    if not plans:
        plans = plan_batch(assets, plan_history, count=args.count, on_date=run_date, seed=args.seed, backgrounds=backgrounds, music=music)
        state = {
            "date": run_date.isoformat(),
            "plans": _serialize(plans),
            "status": {},
        }
        write_json(batch_path, state)
    if args.dry_run:
        print(json.dumps([plan.manifest() for plan in plans], indent=2))
        return 0
    uploaded_data = read_json(upload_history, {"shorts": []})
    uploaded_signatures = {item.get("signature") for item in uploaded_data.get("shorts", []) if item.get("status") == "uploaded"}
    failures: list[str] = []
    uploads_this_run = 0
    for index, plan in enumerate(plans, start=1):
        if plan.signature in uploaded_signatures or state.get("status", {}).get(plan.signature, {}).get("status") == "uploaded":
            print(f"[{index}/{len(plans)}] already uploaded: {plan.title}")
            continue
        if args.upload and args.max_upload is not None and uploads_this_run >= args.max_upload:
            print(f"[slot limit: {args.max_upload} uploads done this run]")
            break
        output = output_dir / f"short-{index:02d}.mp4"
        try:
            manifest = render_plan(root, plan, output, keep_temporary=args.keep_temporary_files)
            thumbnail = Path(manifest["thumbnail"]) if manifest.get("thumbnail") else None
            receipt = {"signature": plan.signature, "date": run_date.isoformat(), "title": plan.title, "file": str(output), "status": "rendered"}
            if args.upload:
                from .youtube import upload
                receipt["youtube_video_id"] = upload(output, plan.title, plan.description, args.privacy_status, thumbnail=thumbnail, tags=plan.tags)
                receipt["status"] = "uploaded"
                record(plan_history, {"signature": plan.signature, "date": run_date.isoformat(), "title": plan.title, "theme": plan.theme, "title_pattern": plan.title_pattern})
                uploaded_signatures.add(plan.signature)
                uploads_this_run += 1
            state.setdefault("status", {})[plan.signature] = {"status": receipt["status"], "youtube_video_id": receipt.get("youtube_video_id"), "file": str(output)}
            write_json(batch_path, state)
            record(upload_history, receipt)
            print(f"[{index}/{len(plans)}] {receipt['status']}: {plan.title}")
        except Exception as exc:
            failures.append(f"{plan.title}: {exc}")
            print(f"[{index}/{len(plans)}] FAILED: {plan.title}: {exc}", file=sys.stderr)
    write_json(history_dir / "last_batch.json", {"date": run_date.isoformat(), "count": len(plans), "failures": failures})
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
