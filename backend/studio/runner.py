"""Runs the training pipeline as its own program, one run at a time."""

import json
import subprocess
import sys
from pathlib import Path
from threading import Lock, Timer

from engine import registry
from engine.pipeline import Run
from engine.settings import Settings

BACKEND = Path(__file__).resolve().parent.parent


class Runner:
    def __init__(self):
        self.version = None
        self._program = None
        self._lock = Lock()

    @property
    def is_busy(self) -> bool:
        return self._program is not None and self._program.poll() is None

    def start(self, settings: Settings, note: str, minutes: int | None = None) -> str:
        """With `minutes`, a run that takes longer is stopped."""
        with self._lock:
            if self.is_busy:
                raise ValueError(f"{self.version} is still running. Stop it or wait")
            version = registry.new_version()
            Run(version, settings, note, by_studio=True)  # Writes the first status, so that the run shows at once.
            log = (registry.VERSIONS / version / "log.txt").open("w", encoding="utf8")
            self._program = subprocess.Popen(
                [sys.executable, "-X", "utf8", "-m", "engine.pipeline", "--job"], cwd=BACKEND,
                stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT, text=True, encoding="utf8")
            log.close()
            # The input stays open on purpose. The pipeline stops by itself when it closes.
            self._program.stdin.write(json.dumps({"version": version, "note": note, "settings": settings.model_dump()}) + "\n")
            self._program.stdin.flush()
            self.version = version
            if minutes:
                timer = Timer(minutes * 60, self._stop_late, (self._program, minutes))
                timer.daemon = True
                timer.start()
            return version

    def _stop_late(self, program, minutes) -> None:
        if program is self._program:
            self.stop(f"Stopped after {minutes} minutes, the time limit")

    def stop(self, problem: str = "") -> None:
        with self._lock:
            if not self.is_busy:
                return
            self._program.stdin.close()
            try:
                self._program.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self._program.kill()
                self._program.wait()
            self._mark(self.version, "stopped", problem)

    def read(self, version: str) -> dict:
        """A run that crashed could not say so itself."""
        if version == self.version and not self.is_busy:
            self._mark(version, "failed", "The run ended without a result. See log.txt in its folder")
        return registry.read(version)

    def close_interrupted(self) -> None:
        """At start-up, nothing started from here can still be running."""
        for version in registry.versions():
            if registry.read(version).get("by_studio"):
                self._mark(version, "stopped")

    @staticmethod
    def _mark(version, status, problem=""):
        """Close a run that still says it is running."""
        info = registry.read(version)
        if info["status"] == "running":
            for step in info["steps"]:
                if step["status"] == "running":
                    step["status"] = status
            registry.write(version, info | {"status": status, "problem": problem})


runner = Runner()
