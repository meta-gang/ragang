"""List and delete saved evaluation runs."""

import sys

from ragang.run_history import HistoryBusy, RunHasDependents, RunNotFound, delete_run, list_runs


def configure_parser(parser):
    """Add the ``list`` and ``delete`` commands to a parser."""
    commands = parser.add_subparsers(dest="history_command", required=True)
    listing = commands.add_parser("list", help="Show the saved runs of a flow")
    listing.add_argument("-F", "--flow", dest="flow_id", required=True)
    listing.set_defaults(func=run_list)
    deletion = commands.add_parser("delete", help="Delete one saved run for good")
    deletion.add_argument("run", help="History key or run ID, as shown by 'ragang history list'")
    deletion.add_argument("-F", "--flow", dest="flow_id", required=True)
    deletion.add_argument("--cascade", action="store_true",
                          help="Also delete the runs that re-scored the answers of this run")
    deletion.add_argument("-y", "--yes", action="store_true", help="Delete without asking")
    deletion.set_defaults(func=run_delete)


def run_list(args):
    """Print the runs of a flow from the oldest to the newest."""
    runs = list_runs(args.flow_id)
    if not runs:
        print("저장된 평가 기록이 없습니다.")
        return
    for item in runs:
        details = [item.started_at or "시각 미기록", f"질문 {item.requests}건"]
        if item.release:
            details.append(f"배포 {item.release}")
        if item.source:
            details.append(f"{item.source}의 답변을 다시 평가")
        print(item.key)
        print("    " + " · ".join(details))


def run_delete(args):
    """Delete a run after the user confirms.

    Raises:
        SystemExit: If nothing was deleted.
    """
    runs = list_runs(args.flow_id)
    matches = [item for item in runs if item.key == args.run] or [item for item in runs if item.run_id == args.run]
    if len(matches) != 1:
        raise SystemExit("이 이름의 평가 기록이 없습니다. ragang history list로 확인하세요." if not matches
                         else "같은 실행 ID가 여러 개입니다. 목록의 전체 이름으로 지정하세요.")
    target = matches[0]
    dependents = [item.key for item in runs if item.source == target.key and item.key != target.key]
    if dependents and not args.cascade:
        raise SystemExit(f"이 실행의 답변으로 다시 평가한 기록이 {len(dependents)}개 있어 지우지 않았습니다. "
                         "함께 지우려면 --cascade를 붙이세요.")
    if not args.yes:
        print(target.key, *dependents, sep="\n")
        if not sys.stdin.isatty():
            raise SystemExit("확인할 수 없어 지우지 않았습니다. 묻지 않고 지우려면 --yes를 붙이세요.")
        if input(f"평가 기록 {1 + len(dependents)}개를 지웁니다. 되돌릴 수 없습니다. 계속할까요? [y/N] ").strip().lower() != "y":
            raise SystemExit("지우지 않았습니다.")
    try:
        deleted = delete_run(args.flow_id, target.key, cascade=args.cascade)
    except HistoryBusy:
        raise SystemExit("이 흐름을 평가하는 중이라 지우지 못했습니다. 평가가 끝난 뒤 다시 실행하세요.") from None
    except (RunNotFound, RunHasDependents):
        raise SystemExit("그사이 기록이 바뀌어 지우지 않았습니다. 다시 실행하세요.") from None
    print(f"평가 기록 {len(deleted)}개를 지웠습니다.")
