from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from react_agent.app.service import HarnessService
from react_agent.app.settings import AppSettings
from react_agent.genome.loader import GenomeStore
from react_agent.llm.client import LLMClient
from react_agent.memory.observatory import MemoryObservatory
from react_agent.memory.store import MemoryStore
from react_agent.utils import to_plain


def parse_target(value: str) -> tuple[float, float]:
    try:
        x_text, y_text = value.split(",", maxsplit=1)
        return float(x_text), float(y_text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("target must be formatted as x,y, for example 0.32,0.34") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="react-agent", description="Self-evolving dye formulation harness")
    parser.add_argument("--config", default="configs/app.yaml")
    parser.add_argument("--workspace", default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="initialize workspace directories")

    create = sub.add_parser("create-case", help="create a case and request experiment data")
    create.add_argument("--target", required=True, type=parse_target)
    create.add_argument("--dyes", required=True)
    create.add_argument("--knowledge", default=None)
    create.add_argument("--no-plan", action="store_true")

    chat = sub.add_parser("chat", help="create or continue a task from natural language")
    chat.add_argument("--message", default=None)
    chat.add_argument("--message-file", type=Path, default=None)
    chat.add_argument("--communication-id", default=None)

    inbox_init = sub.add_parser("inbox-init", help="create a local communication folder")
    inbox_init.add_argument("--case-id", default=None)
    inbox_init.add_argument("--resume-token", default=None)
    inbox_init.add_argument("--communication-id", default=None)

    inbox_resume = sub.add_parser("inbox-resume", help="resume a task by scanning communication inbox files")
    inbox_resume.add_argument("communication_id")

    show = sub.add_parser("show-case", help="show current blackboard")
    show.add_argument("case_id")

    resume = sub.add_parser("resume-case", help="resume a suspended case using CSV or JSON")
    resume.add_argument("case_or_token")
    resume.add_argument("--data", required=True, type=Path)

    replay = sub.add_parser("replay-case", help="verify event chain and rebuild blackboard")
    replay.add_argument("case_id")

    search = sub.add_parser("search-memory", help="search local long-term memory")
    search.add_argument("query")
    search.add_argument("--top-k", type=int, default=5)

    sub.add_parser("observatory", help="show cross-case metrics and evolution signals")
    sub.add_parser("evolve", help="propose, replay-evaluate and optionally promote a genome mutation")
    sub.add_parser("rollback-genome", help="rollback to the previous promoted genome version")
    sub.add_parser("llm-test", help="validate OpenAI-compatible LLM connectivity without printing secrets")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = AppSettings.load(args.config, workspace=args.workspace)
        service = HarnessService(settings)
        if args.command == "init":
            settings.init_workspace()
            payload = {
                "workspace": str(settings.workspace_root),
                "cases_dir": str(settings.cases_dir),
                "memories_dir": str(settings.memories_dir),
                "genomes_dir": str(settings.genomes_dir),
            }
        elif args.command == "create-case":
            dyes = [item.strip() for item in args.dyes.split(",") if item.strip()]
            case, request = service.create_case(args.target, dyes, args.knowledge, auto_plan=not args.no_plan)
            payload = {"case": to_plain(case), "human_data_request": to_plain(request) if request else None}
        elif args.command == "chat":
            if args.message_file:
                message = args.message_file.read_text(encoding="utf-8")
            elif args.message:
                message = args.message
            else:
                message = sys.stdin.read()
            payload = to_plain(service.create_case_from_text(message, communication_id=args.communication_id))
        elif args.command == "inbox-init":
            record = service.communications.create(args.case_id, args.resume_token, args.communication_id)
            service.communications.update_index(record)
            payload = {
                "communication": to_plain(record),
                "inbox": str(service.communications.root(record.communication_id) / "inbox"),
                "outbox": str(service.communications.root(record.communication_id) / "outbox"),
            }
        elif args.command == "inbox-resume":
            payload = to_plain(service.resume_communication(args.communication_id))
        elif args.command == "show-case":
            payload = to_plain(service.events.blackboard.load(args.case_id))
        elif args.command == "resume-case":
            payload = to_plain(service.resume_case(args.case_or_token, args.data))
        elif args.command == "replay-case":
            verification = service.events.verify_chain(args.case_id)
            board = service.events.replay(args.case_id)
            payload = {"verification": to_plain(verification), "blackboard": to_plain(board)}
        elif args.command == "search-memory":
            payload = [
                {"score": score, "memory": to_plain(record)}
                for record, score in MemoryStore(settings, service.events).search(args.query, top_k=args.top_k)
            ]
        elif args.command == "observatory":
            observatory = MemoryObservatory(settings, service.events)
            payload = observatory.write_dashboard()
        elif args.command == "evolve":
            mutation, score, promoted = service.evolve()
            payload = {"mutation": to_plain(mutation), "replay_score": to_plain(score), "promoted_version": promoted or None}
        elif args.command == "rollback-genome":
            payload = {"rolled_back_to": GenomeStore(settings).rollback()}
        elif args.command == "llm-test":
            client = LLMClient(settings.llm)
            if not client.available:
                payload = {"available": False, "reason": "missing api key/model/base url or llm_mode=offline"}
            else:
                response = client.chat(
                    [
                        {"role": "system", "content": "Return only JSON."},
                        {"role": "user", "content": "{\"task\":\"ping\",\"required\":\"return {\\\"ok\\\": true}\"}"},
                    ],
                    response_json=False,
                    max_tokens=300,
                )
                payload = {
                    "available": True,
                    "model": response.model,
                    "attempts": response.attempts,
                    "latency_seconds": response.latency_seconds,
                    "usage": response.usage,
                    "content": response.content,
                }
        else:
            raise AssertionError(args.command)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"error": str(exc), "type": type(exc).__name__}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
