"""The model versions on this computer, and which one is live.

Each version is one folder: the two trained models, and what is known about them as JSON. The portal asks for the live
version every time, so a new one is used at once, without a restart.
"""

import json
import os
import shutil
import time
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import joblib

VERSIONS = Path(__file__).parent / "data" / "versions"
LIVE_FILE = VERSIONS / "live.txt"


@dataclass(frozen=True, eq=False)
class Models:
    version: str
    forecaster: object  # IncomeForecaster
    maker: dict  # Writes each worker's own network
    pass_mark: float  # Share of possible futures in which a loan must be repaid


def live_version() -> str:
    return _retry(lambda: LIVE_FILE.read_text().strip())


def live_models() -> Models:
    return load_models(live_version())


@lru_cache(maxsize=3)
def load_models(version: str) -> Models:
    return Models(version, _load(version, "forecaster"), _load(version, "maker"), read(version)["pass_mark"])


def go_live(version: str, approved_by: str, reason: str) -> None:
    """Passing the checks is not enough. A person signs off, and the version keeps who, why and when."""
    load_models(version)  # Fails here if a file is broken, before the portal is changed.
    write(version, read(version) | {"approval": {
        "by": approved_by, "reason": reason, "at": datetime.now().astimezone().isoformat(timespec="seconds")}})
    _write(LIVE_FILE, version)


def versions() -> list[str]:
    """Newest first."""
    return sorted((path.parent.name for path in VERSIONS.glob("v*/run.json")), key=lambda name: int(name[1:]), reverse=True)


def new_version() -> str:
    VERSIONS.mkdir(parents=True, exist_ok=True)
    number = 1 + max((int(path.name[1:]) for path in VERSIONS.glob("v*") if path.is_dir()), default=0)
    (VERSIONS / f"v{number}").mkdir()
    return f"v{number}"


def delete(version: str) -> None:
    if LIVE_FILE.exists() and version == live_version():
        raise ValueError("The live version cannot be deleted")
    try:
        _retry(lambda: shutil.rmtree(VERSIONS / version), tries=150)
    except PermissionError as error:
        raise ValueError("Another program is using this version. Try again in a moment") from error


def read(version: str, name: str = "run") -> dict:
    """`name` is run (settings, progress, results), data (about the datasets) or test (the full test results)."""
    return json.loads(_retry(lambda: (VERSIONS / version / f"{name}.json").read_text(encoding="utf8")))


def changed_at(version: str) -> float:
    """When its run last reported something. After a run, this is when it ended."""
    return (VERSIONS / version / "run.json").stat().st_mtime


def write(version: str, content: dict, name: str = "run") -> None:
    _write(VERSIONS / version / f"{name}.json", json.dumps(content, ensure_ascii=False))


def save_model(version: str, name: str, model) -> None:
    joblib.dump(model, VERSIONS / version / f"{name}.joblib", compress=3)


def _load(version, name):
    return joblib.load(VERSIONS / version / f"{name}.joblib")


def _write(path, text):
    """Replace the file in one move, so that a reader never sees half of it."""
    draft = path.with_suffix(".new")
    draft.write_text(text, encoding="utf8")
    _retry(lambda: os.replace(draft, path))


def _retry(action, tries=20):
    """Windows refuses to replace or open a file while another program is using it."""
    for left in reversed(range(tries)):
        try:
            return action()
        except PermissionError:
            if not left:
                raise
            time.sleep(0.02)
