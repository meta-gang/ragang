"""Optional business checks for RAG flows. Each check consumes a declared boolean input."""

from copy import deepcopy
from importlib.resources import files
from pathlib import Path
import json
import re

from ragang.core.bases.abstracts.base_metric import BaseMetric
from ragang.core.bases.datas.performance import Performance

_CATALOG = json.loads(
    files("ragang.metrics").joinpath("profile_data", "catalog.json").read_text(encoding="utf-8")
)


_STAGES = {"retriever", "generator", "end_to_end"}
_DEFAULT_CUSTOM_CATALOG = "evaluation_profiles.json"


def _identifier(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,62}", value) is not None


def _bilingual(value: object) -> bool:
    return isinstance(value, dict) and all(
        isinstance(value.get(locale), str) and 0 < len(value[locale].strip()) <= 180
        for locale in ("en", "ko")
    )


def _custom_profiles(path: Path, existing_ids: set[str]) -> list[dict]:
    with path.open(encoding="utf-8") as source:
        contents = source.read(256_001)
    if len(contents) > 256_000:
        raise ValueError("Evaluation profiles exceed the size limit.")
    catalog = json.loads(contents)
    profiles = catalog.get("profiles") if isinstance(catalog, dict) else None
    if not isinstance(profiles, list) or len(profiles) > 100:
        raise ValueError("Evaluation profiles must be a list with at most 100 entries.")
    result = []
    for profile in profiles:
        if not isinstance(profile, dict):
            raise ValueError("Each evaluation profile must be an object.")
        profile_id = profile.get("id")
        version = profile.get("version")
        if (not _identifier(profile_id) or profile_id in existing_ids
                or not isinstance(version, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", version)
                or not _bilingual(profile.get("name"))):
            raise ValueError("Use a unique profile ID, a version, and English and Korean names.")
        criteria = profile.get("criteria")
        if not isinstance(criteria, list) or not 1 <= len(criteria) <= 60:
            raise ValueError("An evaluation profile must have 1 to 60 checks.")
        criteria_ids = set()
        clean_criteria = []
        for item in criteria:
            if not isinstance(item, dict):
                raise ValueError("Each profile check must be an object.")
            criterion_id = item.get("id")
            stage = item.get("stage")
            if (not _identifier(criterion_id) or criterion_id in criteria_ids
                    or not isinstance(stage, str) or stage not in _STAGES
                    or type(item.get("critical")) is not bool or not _bilingual(item.get("label"))):
                raise ValueError("Use a unique check ID, a supported stage, a critical flag, and bilingual labels.")
            criteria_ids.add(criterion_id)
            clean_criteria.append({
                "id": criterion_id, "stage": stage, "critical": item["critical"],
                "label": {locale: item["label"][locale].strip() for locale in ("en", "ko")},
            })
        existing_ids.add(profile_id)
        result.append({
            "id": profile_id, "version": version,
            "name": {locale: profile["name"][locale].strip() for locale in ("en", "ko")},
            "criteria": clean_criteria,
        })
    return result


def profile_catalog(project_root: Path | str | None = None) -> dict:
    """Load the built-in catalog and optional project-specific definitions."""
    catalog = deepcopy(_CATALOG)
    if project_root is not None:
        # A plain string path from a metrics file works as well.
        path = Path(project_root) / _DEFAULT_CUSTOM_CATALOG
        if path.is_file():
            catalog["profiles"].extend(
                _custom_profiles(path, {profile["id"] for profile in catalog["profiles"]})
            )
    return catalog


def profile_catalog_json(project_root: Path | None = None) -> str:
    """Return the profile catalog as compact JSON for the dashboard."""
    return json.dumps(profile_catalog(project_root), ensure_ascii=False, separators=(",", ":"))


class ProfileCheck(BaseMetric):
    """Record a business rule result supplied by a module or an approved grader.

    Bind one reference such as `review.approved_runbook`. The producer owns the rule
    and must return a bool, or omit the observation when it cannot make a judgment.
    """

    metric_version = "1"

    def __init__(self, param_src: list[str], profile_id: str, criterion_id: str,
                 *, rubric_version: str, project_root: Path | str | None = None):
        super().__init__(param_src)
        if len(self.param_refs) != 1:
            raise ValueError("ProfileCheck takes exactly one module output reference.")
        if not isinstance(rubric_version, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,60}", rubric_version):
            raise ValueError("A rubric_version identifies the business rule.")
        catalog = profile_catalog(project_root) if project_root is not None else _CATALOG
        profile = next((item for item in catalog["profiles"] if item["id"] == profile_id), None)
        criterion = next(
            (item for item in (profile["criteria"] if profile else []) if item["id"] == criterion_id), None
        )
        if criterion is None:
            raise ValueError("Unknown evaluation profile or criterion.")
        self.profile_id = profile_id
        self.criterion_id = criterion_id
        self.rubric_version = rubric_version.strip()
        self.evaluation_stage = criterion["stage"]
        self.critical = criterion["critical"]
        self.profile_version = profile.get("version", catalog["version"])
        self._labels = dict(criterion["label"])

    def result_scope(self) -> dict:
        return {
            "profile_id": self.profile_id,
            "criterion_id": self.criterion_id,
            "profile_version": self.profile_version,
            "rubric_version": self.rubric_version,
            "evaluation_stage": self.evaluation_stage,
            "profile_label_en": self._labels["en"],
            "profile_label_ko": self._labels["ko"],
        }

    def evaluate(self, observed: bool) -> Performance:
        if type(observed) is not bool:
            return Performance(metric=self.criterion_id, unit="binary", _eval=False,
                               scope=self.result_scope(),
                               failure={"type": "insufficient_input", "message": "This check needs a true or false result."})
        return Performance(metric=self.criterion_id, unit="binary", score=int(observed), direction="higher",
                           scope=self.result_scope())
