from argparse import ArgumentParser
from pathlib import Path
import json
import sys

from .comparison import compare
from .documents import SCENARIOS, read_file, read_scenario, read_stream
from .receipt import verify
from .rebooking.documents import REBOOKING_SCENARIOS, read_rebooking_scenario
from .rebooking.gate import service as gate_service
from .rebooking.workflow import STAGES as REBOOK_STAGES
from .rebooking.workflow import RebookingError, probe as rebook_probe
from .rebooking.workflow import run as run_rebooking
from .workflow import STAGES, WorkflowError, probe, run


def decision(args):
    values = (
        read_stream(sys.stdin)
        if args.input == "-"
        else read_file(Path(args.input))
        if args.input
        else read_scenario(args.case)
    )
    return run(values, stop_at=args.stop_at, summary=args.summary)


def rebook_decision(args):
    values = (
        read_stream(sys.stdin)
        if args.input == "-"
        else read_file(Path(args.input))
        if args.input
        else read_rebooking_scenario(args.case)
    )
    return run_rebooking(values, stop_at=args.stop_at, summary=args.summary)


def gate_decision(args):
    values = (
        read_stream(sys.stdin)
        if args.input == "-"
        else read_file(Path(args.input))
        if args.input
        else read_rebooking_scenario(args.case)
    )
    receipt = read_file(Path(args.receipt)) if args.receipt else values
    payload = {**values, "receipt": receipt}
    return gate_service.execute(payload)


def parser():
    cli = ArgumentParser(prog="ferry_baggage", description="轮渡超规行李问答证据表")
    sub = cli.add_subparsers(dest="command", required=True)
    action = sub.add_parser("check-baggage", help="运行携带大件行李的轮渡换乘追问裁决")
    case = action.add_mutually_exclusive_group()
    case.add_argument("--case", choices=tuple(SCENARIOS), default="regular")
    case.add_argument("--input")
    action.add_argument("--stop-at", choices=STAGES)
    action.add_argument("--summary", action="store_true")
    review = sub.add_parser("inspect")
    review.add_argument("stage", choices=STAGES)
    review.add_argument("--input", type=Path)
    rebook = sub.add_parser("rebook", help="原船停航时出具改乘回单")
    rebook_case = rebook.add_mutually_exclusive_group()
    rebook_case.add_argument(
        "--case", choices=tuple(REBOOKING_SCENARIOS), default="suspended"
    )
    rebook_case.add_argument("--input")
    rebook.add_argument("--stop-at", choices=REBOOK_STAGES)
    rebook.add_argument("--summary", action="store_true")
    gate = sub.add_parser("gate-check", help="闸口按当下通告核验改乘回单")
    gate.add_argument("--case", choices=tuple(REBOOKING_SCENARIOS), default="gate_state")
    gate.add_argument("--input")
    gate.add_argument("--receipt", type=Path, help="已签发的改乘回单决策单")
    check = sub.add_parser("verify")
    check.add_argument("receipt", type=Path)
    check.add_argument("--input", type=Path)
    amend = sub.add_parser("compare")
    amend.add_argument("original", type=Path)
    amend.add_argument("amendment", type=Path)
    return cli


def main(argv=None):
    task = parser().parse_args(argv)
    try:
        match task.command:
            case "check-baggage":
                result = decision(task)
            case "rebook":
                result = rebook_decision(task)
            case "gate-check":
                result = gate_decision(task)
            case "inspect":
                result = probe(
                    task.stage, read_file(task.input) if task.input else None
                )
            case "compare":
                result = compare(read_file(task.original), read_file(task.amendment))
            case "verify":
                result = verify(
                    read_file(task.receipt),
                    read_file(task.input) if task.input else None,
                )
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    except (ValueError, TypeError, KeyError) as exc:
        problem = (
            exc.payload
            if isinstance(exc, (WorkflowError, RebookingError))
            else str(exc)
        )
        print(json.dumps({"error": problem}, ensure_ascii=False), file=sys.stderr)
        return 2
    return int(task.command == "verify" and not result["valid"])


if __name__ == "__main__":
    raise SystemExit(main())
