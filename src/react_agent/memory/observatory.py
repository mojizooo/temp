from __future__ import annotations

from react_agent.app.settings import AppSettings
from react_agent.blackboard.store import EventStore
from react_agent.schemas import EventType, EvolutionSignal
from react_agent.utils import to_plain, write_json


class MemoryObservatory:
    def __init__(self, settings: AppSettings, events: EventStore):
        self.settings = settings
        self.events = events

    def case_ids(self) -> list[str]:
        if not self.settings.cases_dir.exists():
            return []
        return [path.name for path in self.settings.cases_dir.iterdir() if path.is_dir() and (path / "events.jsonl").exists()]

    def metrics(self) -> dict[str, float]:
        total_cases = 0
        finalized = 0
        submissions = 0
        schema_errors = 0
        sandbox_runs = 0
        sandbox_failures = 0
        formula_errors: list[float] = []
        critic_total = 0
        critic_blocking = 0
        user_rounds: list[int] = []
        for case_id in self.case_ids():
            total_cases += 1
            board = self.events.replay(case_id)
            finalized += 1 if board.case.status.value == "finalized" else 0
            user_rounds.append(int(board.metrics.get("user_submission_rounds", 0)))
            for event in self.events.list_events(case_id):
                if event.type == EventType.USER_DATA_RECEIVED:
                    submissions += 1
                    if not event.payload.get("accepted", False):
                        schema_errors += 1
                elif event.type == EventType.SANDBOX_RUN_COMPLETED:
                    sandbox_runs += 1
                    if event.payload.get("status") != "ok":
                        sandbox_failures += 1
                elif event.type == EventType.FORMULA_RECOMMENDED:
                    best = event.payload.get("error_metrics", {}).get("best_error")
                    if best is not None:
                        formula_errors.append(float(best))
                elif event.type == EventType.CRITIQUE_ADDED:
                    critic_total += 1
                    if event.payload.get("critique", {}).get("blocking", False):
                        critic_blocking += 1
        return {
            "case_success_rate": finalized / total_cases if total_cases else 0.0,
            "avg_user_rounds": sum(user_rounds) / len(user_rounds) if user_rounds else 0.0,
            "schema_error_rate": schema_errors / submissions if submissions else 0.0,
            "sandbox_failure_rate": sandbox_failures / sandbox_runs if sandbox_runs else 0.0,
            "avg_formula_error": sum(formula_errors) / len(formula_errors) if formula_errors else 0.0,
            "critic_blocking_rate": critic_blocking / critic_total if critic_total else 0.0,
            "total_cases": float(total_cases),
        }

    def evolution_signals(self) -> list[EvolutionSignal]:
        metrics = self.metrics()
        signals: list[EvolutionSignal] = []
        if metrics["avg_user_rounds"] > 1.5:
            signals.append(
                EvolutionSignal.create(
                    "avg_user_rounds",
                    "Make the experiment request and CSV template more explicit.",
                    "medium",
                    metrics,
                )
            )
        if metrics["schema_error_rate"] > 0.0:
            signals.append(
                EvolutionSignal.create(
                    "schema_error_rate",
                    "Promote a stricter data schema prompt and required-column checklist.",
                    "high",
                    metrics,
                )
            )
        if metrics["sandbox_failure_rate"] > 0.0:
            signals.append(
                EvolutionSignal.create(
                    "sandbox_failure_rate",
                    "Prefer the stable parser script template and lower script complexity.",
                    "medium",
                    metrics,
                )
            )
        if metrics["avg_formula_error"] > 0.08:
            signals.append(
                EvolutionSignal.create(
                    "avg_formula_error",
                    "Reduce experiment wavelength step and increase optimizer top_k for better search.",
                    "medium",
                    metrics,
                )
            )
        if not signals:
            signals.append(EvolutionSignal.create("healthy_baseline", "Keep current genome; collect more cases.", "low", metrics))
        return signals

    def write_dashboard(self) -> dict:
        payload = {
            "metrics": self.metrics(),
            "signals": [to_plain(signal) for signal in self.evolution_signals()],
            "case_ids": self.case_ids(),
        }
        if self.settings.evolution_report_dir:
            write_json(self.settings.evolution_report_dir / "memory_observatory_dashboard.json", payload)
        return payload
