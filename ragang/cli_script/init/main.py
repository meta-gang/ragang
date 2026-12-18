import shutil
from argparse import Namespace
from pathlib import Path
import os

from ragang.core.utils.ansi_styler import ANSIStyler
from ragang.exceptions.frameworks.cli import TemplateNotFoundException, RagangInitError


def run(args: Namespace):
    """Run ``ragang init``: copy the project template.

    Raises:
        SystemExit: If a project file that the template would replace already exists with other content
            and ``--force`` was not given. Nothing is copied in that case.
    """
    target_path: Path = Path(os.getcwd()) / Path(args.path)
    template_path: Path = Path(__file__).parent.parent.parent / 'templates/init_template'

    print(ANSIStyler.style(f"Initializing RAGANG project in '{target_path}'...",
                           fore_color='light-cyan',
                           font_style='bold'))

    if not template_path.exists():
        raise TemplateNotFoundException()

    # Re-running init in a project must not silently replace the user's manager, settings or modules.
    conflicts = _changed_files(template_path, target_path)
    if conflicts and not getattr(args, 'force', False):
        listed = "\n".join(f"  {name}" for name in conflicts[:20])
        more = f"\n  ... and {len(conflicts) - 20} more" if len(conflicts) > 20 else ""
        raise SystemExit(f"These files already exist and differ from the template, so nothing was copied:\n"
                         f"{listed}{more}\nUse a new directory, or add --force to replace them with the template.")

    try:
        target_path.mkdir(parents=True, exist_ok=True)  # create intermediate dirs too
    except OSError as exc:
        raise SystemExit(f"Could not create the project directory {target_path}: {exc.strerror or exc}") from None

    # copy template to user workspace
    try:
        # Only identical files or, with --force, confirmed replacements are overwritten here.
        shutil.copytree(template_path, target_path, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    except Exception as e:
        raise RagangInitError(e)

    # Keep derived output and local secrets out of git. Preserve user rules
    # when initializing into an existing directory.
    gitignore = target_path / '.gitignore'
    existing_rules = gitignore.read_text(encoding='utf-8').splitlines() if gitignore.exists() else []
    required_rules = ["__pycache__/", ".env", "history/", "datas/queries/generated/"]
    merged_rules = [*existing_rules]
    for rule in required_rules:
        if rule not in merged_rules:
            merged_rules.append(rule)
    gitignore.write_text("\n".join(merged_rules) + "\n", encoding='utf-8')


def _changed_files(template_path: Path, target_path: Path) -> list[str]:
    """Return template-relative paths that exist in the target with different content."""
    changed = []
    if not target_path.is_dir():
        return changed
    for source in sorted(template_path.rglob('*')):
        if not source.is_file() or '__pycache__' in source.parts or source.suffix == '.pyc':
            continue
        relative = source.relative_to(template_path)
        if relative.as_posix() == '.gitignore':
            continue  # merged below, never replaced
        target = target_path / relative
        if target.is_dir() or (target.exists() and target.read_bytes() != source.read_bytes()):
            changed.append(relative.as_posix())
    return changed
