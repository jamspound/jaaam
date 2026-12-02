"""A Job = one raw video being edited. All state lives in <job>/plan.json so the
user can close the app, come back, tweak things in Review and re-render."""
from __future__ import annotations

import json
import re
import shutil
import time
from pathlib import Path
from typing import Any

from .paths import JOBS


def _jsonable(o: Any):
    """numpy scalars/arrays (from OpenCV, SigLIP, etc.) -> plain Python for json."""
    if hasattr(o, "item") and callable(o.item):
        try:
            return o.item()
        except (ValueError, TypeError):
            pass
    if hasattr(o, "tolist"):
        return o.tolist()
    if isinstance(o, Path):
        return str(o)
    return str(o)


class Job:
    def __init__(self, folder: Path, *, create: bool = True):
        self.dir = Path(folder)
        if create:
            self.dir.mkdir(parents=True, exist_ok=True)
        self.plan_file = self.dir / "plan.json"
        self.plan: dict[str, Any] = {}
        if self.plan_file.exists():
            self.plan = json.loads(self.plan_file.read_text(encoding="utf-8"))
            if not isinstance(self.plan, dict):
                raise ValueError("invalid project plan")

    @classmethod
    def create(cls, source: "str | Path | list", **extra) -> "Job":
        """One video, or a list of clips (joined in that order when the edit starts)."""
        sources = [str(Path(s).resolve()) for s in source] if isinstance(source, (list, tuple)) else []
        source = Path(sources[0] if sources else source).resolve()
        stem = re.sub(r"[^A-Za-z0-9_-]+", "_", source.stem)[:40] or "video"
        folder = JOBS / f"{stem}_{time.strftime('%Y%m%d_%H%M%S')}"
        job = cls(folder)
        job.plan = {"source": str(source), "created": time.time(), "stage": "new", **extra}
        if len(sources) > 1:
            job.plan["sources"] = sources
        job.save()
        return job

    @classmethod
    def list_recent(cls, n: int = 30) -> list["Job"]:
        try:
            root = JOBS.resolve()
            entries = list(JOBS.iterdir()) if JOBS.is_dir() else []
        except OSError:
            return []
        dirs = []
        for d in entries:
            try:
                resolved = d.resolve()
                plan = d / "plan.json"
                if not d.is_dir() or resolved.parent != root or not plan.is_file() or plan.resolve().parent != resolved:
                    continue
                dirs.append((d, plan.stat().st_mtime))
            except (OSError, RuntimeError):
                # Explorer may remove a project while the list is being refreshed.
                continue
        dirs.sort(key=lambda item: item[1], reverse=True)
        jobs = []
        for d, _ in dirs[:n]:
            try:
                jobs.append(cls(d, create=False))
            except (OSError, ValueError, json.JSONDecodeError):
                # Ignore an incomplete or concurrently deleted project.
                continue
        return jobs

    @classmethod
    def delete_folder(cls, folder: str | Path) -> bool:
        """Delete one project folder, and only when it is a direct child of JOBS."""
        try:
            root = JOBS.resolve()
            target = Path(folder).resolve()
            if target == root or target.parent != root or not target.is_dir():
                return False
            plan = target / "plan.json"
            if not plan.is_file() or plan.resolve().parent != target:
                return False
            shutil.rmtree(target)
            return True
        except (OSError, RuntimeError):
            return False

    @property
    def source(self) -> Path:
        return Path(self.plan["source"])

    @property
    def name(self) -> str:
        return self.dir.name

    def path(self, *parts: str) -> Path:
        p = self.dir.joinpath(*parts)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def save(self) -> None:
        tmp = self.plan_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.plan, indent=2, ensure_ascii=False, default=_jsonable), encoding="utf-8")
        tmp.replace(self.plan_file)

    def load_json(self, name: str, default: Any = None) -> Any:
        p = self.dir / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default

    def save_json(self, name: str, data: Any) -> None:
        self.path(name).write_text(json.dumps(data, indent=2, ensure_ascii=False, default=_jsonable), encoding="utf-8")
