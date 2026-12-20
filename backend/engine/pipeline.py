"""The training pipeline: from settings to a tested model version.

The steps always run in the same order, and everything they find is saved with the version. A version can go live only
if it passes every check in `judge`.

Run: python -m engine.pipeline --live     (or use the Model Studio)
"""

import argparse
import json
import os
import sys
import threading
import time
from datetime import datetime

from engine import datasets, proof, registry
from engine.registry import Models
from engine.settings import FULL, QUICK, Settings

STEPS = {
    "data": ("Make the datasets", "Generates the people for training, tuning and testing"),
    "checks": ("Check the data", "Looks for errors and compares with published Indian figures"),
    "income_model": ("Train the income model", "Learns to predict next month's income"),
    "loan_model": ("Train the loan model", "Practises loans and learns from how each one ends"),
    "pass_mark": ("Set the pass mark", "Finds how strict the safety test must be"),
    "test": ("Final test", "Tries everything on people it has never seen"),
    "judge": ("Compare and decide", "Checks if this version is good enough to go live"),
}
SMALLEST_FINAL_TEST = 1_000
MOST_WORSE = 0.01  # A new version may collect this much less than the live one, because of chance.


class Run:
    """Keeps run.json up to date, so that the Model Studio can show what is happening."""

    def __init__(self, version: str, settings: Settings, note: str = "", by_studio: bool = False):
        self.version = version
        self.info = {
            "version": version, "status": "running", "note": note, "by_studio": by_studio, "started": _now(), "seconds": 0,
            "settings": settings.model_dump(), "learning": [], "pass_mark": None,
            "steps": [{"id": id, "name": name, "about": about, "status": "waiting", "progress": 0, "seconds": 0, "found": ""}
                      for id, (name, about) in STEPS.items()],
        }
        self._began = time.time()
        self.save()

    def step(self, id: str, work):
        """Do one step. `work` gets a function to report progress from 0 to 1, and returns a sentence to show."""
        step, began = next(item for item in self.info["steps"] if item["id"] == id), time.time()

        def progress(done):
            step.update(progress=round(done, 3), seconds=round(time.time() - began))
            self.save()

        step["status"] = "running"
        progress(0)
        step["found"] = work(progress)
        step["status"] = "done"
        progress(1)
        print(f"{step['name']}: {step['found']} ({step['seconds']} s)", flush=True)

    def finish(self, status: str, problem: str = ""):
        for step in self.info["steps"]:
            if step["status"] == "running":
                step["status"] = status
        self.info.update(status=status, problem=problem)
        self.save()

    def save(self):
        self.info["seconds"] = round(time.time() - self._began)
        registry.write(self.version, self.info)


def run_pipeline(version: str, settings: Settings, note: str = "", by_studio: bool = False) -> dict:
    run = Run(version, settings, note, by_studio)
    try:
        _run_steps(run, settings)
    except Exception as problem:
        run.finish("failed", str(problem) or type(problem).__name__)
        raise
    run.finish("done")
    return run.info


def _run_steps(run: Run, settings: Settings) -> None:
    people, about, made = {}, {}, {}

    def make_data(progress):
        for number, item in enumerate(datasets.DATASETS.values(), 1):
            people[item.id] = item.make(settings)
            about[item.id] = datasets.describe(item, people[item.id], settings)
            progress(number / len(datasets.DATASETS))
        return f"{sum(item['people'] for item in about.values()):,} people in {len(about)} datasets"

    def check_data(progress):
        result = datasets.check(people, settings)
        registry.write(run.version, {"datasets": list(about.values()), **result}, "data")
        run.info["data_checks"] = result["checks"]
        failed = [item["name"] for item in result["checks"] if not item["passed"]]
        if any(not item["passed"] and item["id"] != "published" for item in result["checks"]):
            raise ValueError(f"The data is not usable: {', '.join(failed)}")
        return "All checks passed" if not failed else "The data is clean, but far from the published figures"

    def train_income(progress):
        from engine.forecast import IncomeForecaster
        made["forecaster"] = IncomeForecaster().fit(
            people["income_training"].income, people["income_margin"].income, settings.income_model)
        registry.save_model(run.version, "forecaster", made["forecaster"])
        held = proof.check_forecast(made["forecaster"], people["pass_mark"])["low_estimate_held"]
        return f"Income stays above the low estimate in {held:.0%} of months (goal: 90%)"

    def train_loan(progress):
        from engine.train import train_maker  # Loads JAX, which only this step needs.

        def report(step, cost):
            run.info["learning"].append({"step": step, "cost": round(cost, 4)})
            progress(step / settings.loan_model.steps)

        made["maker"] = train_maker(made["forecaster"], people["practice_loans"], settings.loan_model, report)
        registry.save_model(run.version, "maker", made["maker"])
        learning = run.info["learning"]
        return f"Training cost went from {learning[0]['cost']:.2f} to {learning[-1]['cost']:.2f}"

    def set_pass_mark(progress):
        untuned = Models(run.version, made["forecaster"], made["maker"], proof.PASS_MARKS[0])
        mark, run.info["pass_marks"] = proof.choose_pass_mark(untuned, people["pass_mark"], progress)
        run.info["pass_mark"] = mark
        made["models"] = Models(run.version, made["forecaster"], made["maker"], mark)
        return f"A loan must be repaid in {mark:.1%} of the possible futures"

    def test(progress):
        result = proof.run_test(made["models"], people["final_test"], people["new_users"], progress)
        registry.write(run.version, result, "test")
        made["test"] = result
        limits, collected = result["limits"]["safe_limit"], result["repayment"]["neural_loan"]["collected_on_time"]
        run.info["results"] = {
            "safe_repaid": limits["repaid"], "given_credit": limits["given_credit"], "average_loan": limits["average_loan"],
            "collected_on_time": collected, "fixed_emi": result["repayment"]["fixed_emi"]["collected_on_time"],
            "extra_short_days": result["repayment"]["neural_loan"]["extra_short_days"],
            "low_estimate_held": result["forecast"]["low_estimate_held"], "forecast_error": result["forecast"]["error_rupees"],
        }
        return f"{limits['repaid']:.1%} of safe loans repaid, {collected:.1%} collected on time"

    def decide(progress):
        run.info["checks"] = judge(run.info, settings, people["final_test"])
        failed = sum(not item["passed"] for item in run.info["checks"])
        run.info["can_go_live"] = not failed
        return "Ready to go live" if not failed else f"Not ready: {failed} of {len(run.info['checks'])} checks failed"

    for id, work in zip(STEPS, (make_data, check_data, train_income, train_loan, set_pass_mark, test, decide)):
        run.step(id, work)


def judge(info: dict, settings: Settings, test_people) -> list[dict]:
    """What a version needs before real workers may get loans from it."""
    results = info["results"]
    checks = [
        ("Safe loans are repaid", f"{results['safe_repaid']:.1%}, needs {proof.REPAID_GOAL:.0%}",
         results["safe_repaid"] >= proof.REPAID_GOAL),
        ("Collects more than a fixed EMI", f"{results['collected_on_time']:.1%} against {results['fixed_emi']:.1%}",
         results["collected_on_time"] > results["fixed_emi"]),
        ("The low income estimate can be trusted", f"Held {results['low_estimate_held']:.1%}, needs 88%",
         results["low_estimate_held"] >= 0.88),
        ("The data matches published figures", "Within 25% of each one", all(item["passed"] for item in info["data_checks"])),
        ("Tested on enough people", f"{settings.data.test_people:,}, needs {SMALLEST_FINAL_TEST:,}",
         settings.data.test_people >= SMALLEST_FINAL_TEST),
    ]
    if registry.LIVE_FILE.exists():
        live = registry.live_models()
        before = proof.compare_repayment(live, test_people).summary()["neural_loan"]["collected_on_time"]
        info["compared_with"] = {"version": live.version, "collected_on_time": before}
        checks.append((f"Not worse than {live.version}, now live",
                       f"{results['collected_on_time']:.1%} against {before:.1%} on the same people",
                       results["collected_on_time"] >= before - MOST_WORSE))
    return [{"name": name, "note": note, "passed": bool(passed)} for name, note, passed in checks]


def _stop_with_parent() -> None:
    """The Model Studio holds our input open. When it closes it, or stops itself, this run must stop too."""
    ours = os.dup(0)  # The programs we start must not share this input. On Windows they would freeze.
    with open(os.devnull) as nothing:
        os.dup2(nothing.fileno(), 0)

    def wait():
        os.read(ours, 1)
        os._exit(1)
    threading.Thread(target=wait, daemon=True).start()


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train and test a new model version")
    parser.add_argument("--quick", action="store_true", help="A small run of a few minutes. It cannot go live")
    parser.add_argument("--live", action="store_true", help="Go live if every check passes")
    parser.add_argument("--job", action="store_true", help="Read the job as JSON from the Model Studio")
    options = parser.parse_args()
    if options.job:
        job = json.loads(sys.stdin.readline())
        _stop_with_parent()
        result = run_pipeline(job["version"], Settings(**job["settings"]), job["note"], by_studio=True)
    else:
        result = run_pipeline(registry.new_version(), QUICK if options.quick else FULL, "Started from the command line")
    print(json.dumps(result["checks"], indent=2, ensure_ascii=False))
    if options.live and result["can_go_live"]:
        registry.go_live(result["version"], "Command line", "Started with --live")
        print(f"{result['version']} is live")
