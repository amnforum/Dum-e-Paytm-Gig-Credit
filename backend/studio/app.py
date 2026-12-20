"""The Model Studio API: datasets, training runs, model versions and trying a model.

It runs apart from the portal, because training is heavy and must never slow down the portal. Both use the model
versions in `engine/data/versions`. Only admins of the portal may use it.

Run: python backend/studio        API documentation: http://localhost:8001/docs
"""

import json
import os
from contextlib import asynccontextmanager
from urllib.error import URLError
from urllib.request import Request as PortalRequest
from urllib.request import urlopen

from fastapi import APIRouter, Body, Depends, FastAPI, HTTPException, Path, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from engine import registry
from engine.datasets import DATASETS
from engine.settings import FULL, QUICK, Settings
from studio import playground
from studio.runner import runner

PORTAL = os.getenv("PORTAL_URL", "http://127.0.0.1:8000")
PORTAL_PAGES = [f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (8000, 5173)]
LARGEST_FILE = 10_000_000


def only_admin(request: Request) -> str:
    """Ask the portal who is signed in, and return their name. The browser sends the same cookie to both, as they share one host name."""
    question = PortalRequest(f"{PORTAL}/api/session", headers={"Cookie": request.headers.get("cookie", "")})
    try:
        with urlopen(question, timeout=10) as answer:
            user = json.load(answer)["user"]
    except (URLError, TimeoutError) as error:
        raise HTTPException(503, "Start the portal first. The Model Studio uses its sign-in.") from error
    if not user or not user["is_admin"]:
        raise HTTPException(403, "Sign in to the portal as an admin")
    return user["name"]


def known_version(version: str = Path(pattern=r"^v\d{1,6}$")) -> str:
    if version not in registry.versions():
        raise HTTPException(404, "This version does not exist")
    return version


def trained_version(version: str = Depends(known_version)) -> str:
    if registry.read(version)["status"] != "done":
        raise HTTPException(409, "This version has not finished its training")
    return version


@asynccontextmanager
async def lifespan(_):
    runner.close_interrupted()
    yield
    runner.stop()


app = FastAPI(title="Paytm Gig Credit, Model Studio", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=PORTAL_PAGES, allow_credentials=True,
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
routes = APIRouter(dependencies=[Depends(only_admin)])


@app.exception_handler(ValueError)
def explain_problem(_, problem: ValueError):
    return JSONResponse({"detail": str(problem)}, status_code=400)


class NewRun(BaseModel):
    settings: Settings = FULL
    note: str = Field("", max_length=120)


class Approval(BaseModel):
    reason: str = Field(min_length=5, max_length=200, description="Why this version may be used for real loans")


class Trial(BaseModel):
    """One test person, and what to change about them."""

    work_type: int = Field(0, ge=0, le=3)
    number: int = Field(1, ge=1, le=playground.PEOPLE_PER_TYPE)
    amount: int = Field(10_000, ge=3_000, le=75_000)
    income_change: float = Field(0, ge=-0.8, le=1, description="0.1 means 10% more income than in the dataset")
    living_cost_change: float = Field(0, ge=-0.5, le=1)
    history_days: int = Field(180, ge=45, le=180)


@routes.get("/settings")
def settings():
    """The form for a new run: every setting with its meaning, its limits and two ready-made choices."""
    return {"form": Settings.model_json_schema(), "full": FULL, "quick": QUICK}


@routes.get("/versions")
def all_versions():
    return {"live": registry.live_version() if registry.LIVE_FILE.exists() else None,
            "versions": [runner.read(version) for version in registry.versions()]}


@routes.post("/versions", status_code=201)
def start_run(new: NewRun):
    return registry.read(runner.start(new.settings, new.note))


@routes.get("/versions/{version}")
def one_version(version: str = Depends(known_version)):
    return runner.read(version)


@routes.delete("/versions/{version}", status_code=204)
def delete_version(version: str = Depends(known_version)):
    if registry.read(version)["status"] == "running":
        raise HTTPException(409, "Stop this run first")
    registry.delete(version)


@routes.post("/versions/{version}/stop")
def stop_run(version: str = Depends(known_version)):
    if runner.version != version:
        raise HTTPException(409, "This run was not started from the Model Studio, or it has ended")
    runner.stop()
    return registry.read(version)


@routes.post("/versions/{version}/live")
def put_live(approval: Approval, version: str = Depends(trained_version), admin: str = Depends(only_admin)):
    """The portal uses this version from its next request. Loans that are already running keep their own AI."""
    if not registry.read(version)["can_go_live"]:
        raise HTTPException(409, "This version did not pass every check")
    registry.go_live(version, admin, approval.reason)
    return {"live": version}


@routes.get("/versions/{version}/test")
def test_results(version: str = Depends(trained_version)):
    return registry.read(version, "test")


@routes.get("/versions/{version}/data")
def data_of_version(version: str = Depends(known_version)):
    try:
        return registry.read(version, "data")
    except FileNotFoundError as error:
        raise HTTPException(404, "The datasets of this version are not ready yet") from error


@routes.get("/versions/{version}/data/{dataset}.csv")
def download_dataset(dataset: str, version: str = Depends(known_version)):
    """Made again from its settings, so the file is exactly what the models saw. One row for each person."""
    if dataset not in DATASETS:
        raise HTTPException(404, "This dataset does not exist")
    rows = playground.as_csv(DATASETS[dataset], Settings(**registry.read(version)["settings"]))
    return StreamingResponse(rows, media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="{version}_{dataset}.csv"'})


@routes.post("/versions/{version}/try")
def try_version(trial: Trial, version: str = Depends(trained_version)):
    return playground.try_person(registry.load_models(version), **trial.model_dump())


@routes.post("/versions/{version}/check-file")
def check_file(file: bytes = Body(media_type="text/csv"), version: str = Depends(trained_version)):
    """Test the income model on your own data. The file is read in memory and not saved."""
    if len(file) > LARGEST_FILE:
        raise HTTPException(413, "The file is larger than 10 MB")
    return playground.check_file(registry.load_models(version), file)


app.include_router(routes)
