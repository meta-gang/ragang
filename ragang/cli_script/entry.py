import argparse
import os
import sys
from argparse import Namespace

from .show import run as show_run
from .init import run as init_run
from .gen import run as gen_run
from .run import run as run_run
from .compare import run as compare_run
from .observe import run as observe_run
from .history import configure_parser as configure_history
from .judge import configure_parser as configure_judge
from ragang.calibration import configure_parser as configure_calibration
from ragang.exceptions.frameworks.cli import RagangInitError
from ragang.exceptions.user.cli import (InvalidFlowIdException, NoConfigFileException, NoEntryPointException,
                                        NotAllowedQueryFileException)

# Mistakes in arguments, files or settings. They are reported in one line instead of a traceback.
_USAGE_ERRORS = (ValueError, OSError, InvalidFlowIdException, NoConfigFileException, NoEntryPointException,
                 NotAllowedQueryFileException, RagangInitError)

# Top-level modules of the optional extras in pyproject.toml, mapped to the extra that installs them.
_OPTIONAL_MODULES = {"kiwipiepy": "ko", "sudachipy": "multilingual", "sudachidict_core": "multilingual",
                     "icu4py": "multilingual", "pint": "units", "ir_measures": "ir", "ragas": "ragas",
                     "ragchecker": "ragchecker", "refchecker": "ragchecker", "anthropic": "api"}


def missing_extra(exc: ImportError):
    """Return the optional extra that provides the module an import failed on, or ``None``.

    The error itself or the import error it was raised from names the missing module.

    Args:
        exc: The import error raised while running a command.

    Returns:
        The extra name such as ``"ir"``, or ``None`` for a module RAGANG does not offer as an extra.
    """
    while exc is not None:
        if isinstance(exc, ImportError) and exc.name:
            extra = _OPTIONAL_MODULES.get(exc.name.split(".")[0])
            if extra:
                return extra
        exc = exc.__cause__ or exc.__context__
    return None


def main():
    """Parse the command line and run the chosen command."""
    parser = argparse.ArgumentParser(description='RAGANG Framework CLI')
    subparsers = parser.add_subparsers(dest="command", required=True)

    # $ ragang init <path>
    parser_init = subparsers.add_parser("init", help="Initialize a new RAGANG project")
    parser_init.add_argument('path', help="Path to the project directory")
    parser_init.add_argument('--force', action='store_true',
                             help="Replace existing project files that differ from the template")
    parser_init.set_defaults(func=init_run)

    # $ ragang show -Q <query_id>
    parser_show = subparsers.add_parser("show", help="Visualize RAGANG project")
    parser_show.add_argument('-F', '--flow', action='store', type=str, help="flow id to run", dest='flow_id', required=True)
    parser_show.add_argument('--history-only', action='store_true', help="Follow saved results without loading a RAG pipeline")
    parser_show.add_argument('--port', type=int, default=8080, help="Local dashboard port (WebSocket uses the next port)")
    parser_show.set_defaults(func=show_run)

    parser_observe = subparsers.add_parser("observe", help="Evaluate requests already served by an external RAG")
    parser_observe.add_argument("-F", "--flow", dest="flow_id", required=True)
    parser_observe.add_argument("--input", required=True, help="UTF-8 JSONL observation file")
    parser_observe.add_argument("--follow", action="store_true", help="Keep evaluating new records as they arrive")
    parser_observe.add_argument("--metrics", help="Trusted local Python file defining metrics()")
    parser_observe.add_argument("--storage", choices=("auto", "sqlite", "json"), default="auto",
                                help="Use SQLite for new flows and retain existing JSON histories by default")
    parser_observe.set_defaults(func=observe_run)

    configure_calibration(subparsers.add_parser("calibrate", help="Check a local judge against labeled RAG requests"))

    # $ ragang judge check --model <name>
    configure_judge(subparsers.add_parser("judge", help="Check a judge model, compare judges, or correct judge means"))

    # $ ragang run
    parser_run = subparsers.add_parser("run", help="Run RAGANG project at cli ")
    parser_run.add_argument('-F', '--flow', action='store', type=str, help="flow id to run", dest='flow_id')
    parser_run.add_argument('-Q', '--query', action='store', type=str, help="query file path from datas/queries/ to run", dest='query_path', required=True)
    parser_run.add_argument('--no-save', action='store_false', help="don't save the results", dest='save', default=True)
    parser_run.set_defaults(func=run_run)

    # $ ragang compare -F <flow_id> [--baseline <ts> --candidate <ts>]
    parser_compare = subparsers.add_parser("compare", help="Compare two saved evaluation runs")
    parser_compare.add_argument('-F', '--flow', action='store', type=str, help="flow id to compare", dest='flow_id', required=True)
    parser_compare.add_argument('--baseline', action='store', type=str, help="baseline history timestamp")
    parser_compare.add_argument('--candidate', action='store', type=str, help="candidate history timestamp")
    parser_compare.add_argument('--json', action='store_true', help="print structured JSON", dest='json_output')
    parser_compare.set_defaults(func=compare_run)

    # $ ragang history list|delete -F <flow_id>
    configure_history(subparsers.add_parser("history", help="List or delete saved evaluation runs"))

    # $ ragang query-gen
    parser_gen = subparsers.add_parser("query-gen", help="Generate new test queries")
    parser_gen.add_argument('-D', '--doc', action='store', type=str, help="document file path", dest='doc_path', default='./datas/docs/')
    parser_gen.add_argument('-Q', '--query-file', action='store', type=str, help='query file path to save generated queries', dest='query_file', required=True)
    parser_gen.set_defaults(func=gen_run)

    args: Namespace = parser.parse_args()
    run_command(args)


def run_command(args: Namespace):
    """Run the chosen command and turn usage mistakes and Ctrl+C into short messages.

    Set ``RAGANG_DEBUG=1`` to see the full traceback instead.

    Raises:
        SystemExit: With status 1 for a usage mistake and 130 for Ctrl+C.
    """
    if os.environ.get("RAGANG_DEBUG") == "1":
        return args.func(args)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        raise SystemExit(130) from None
    except _USAGE_ERRORS as exc:
        message = str(exc).strip() or type(exc).__name__
        print(f"Error: {message}", file=sys.stderr)
        print("Set RAGANG_DEBUG=1 to see the full traceback.", file=sys.stderr)
        raise SystemExit(1) from None
    except ImportError as exc:
        # Usually a metric in manager.py or a --metrics file that needs an optional extra.
        message = str(exc).strip() or type(exc).__name__
        print(f"Error: {message}", file=sys.stderr)
        extra = missing_extra(exc)
        if extra and f"ragang[{extra}]" not in message:
            print(f'Install it with: pip install "ragang[{extra}]"', file=sys.stderr)
        print("Set RAGANG_DEBUG=1 to see the full traceback.", file=sys.stderr)
        raise SystemExit(1) from None
