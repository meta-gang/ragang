"""The supported upstream metrics and the input each calculation actually uses."""

from dataclasses import dataclass
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version


@dataclass(frozen=True)
class MetricSpec:
    """One upstream metric offered in the dashboard.

    Attributes:
        key: ``library.metric`` identifier.
        name: Display name.
        inputs: Sample fields the calculation needs.
        judge: Whether the metric needs an LLM judge.
        direction: ``higher`` or ``lower`` when one is better, otherwise ``None``.
    """
    key: str
    name: str
    inputs: tuple[str, ...]
    judge: bool = True
    direction: str | None = "higher"

    @property
    def stage(self):
        """Part of the pipeline the metric describes."""
        if self.key in {"ragas.context_recall", "ragas.id_precision", "ragas.id_recall",
                        "ragchecker.claim_recall", "ragchecker.context_precision"}:
            return "retriever"
        if self.key in {"ragas.exact_match", "ragas.string_presence", "ragchecker.f1",
                        "ragchecker.precision", "ragchecker.recall"}:
            return "end_to_end"
        return "generator"

    @property
    def library(self):
        """Name of the library that calculates the metric."""
        return self.key.split(".")[0]


METRICS = {spec.key: spec for spec in (
    MetricSpec("ragas.id_recall", "Ragas · ID Context Recall", ("document_ids", "reference_ids"), False),
    MetricSpec("ragas.id_precision", "Ragas · ID Context Precision", ("document_ids", "reference_ids"), False),
    MetricSpec("ragas.exact_match", "Ragas · Exact Match", ("answer", "reference"), False),
    MetricSpec("ragas.string_presence", "Ragas · String Presence", ("answer", "reference"), False),
    MetricSpec("ragas.faithfulness", "Ragas · Faithfulness", ("query", "documents", "answer")),
    MetricSpec("ragas.context_recall", "Ragas · Context Recall", ("query", "documents", "reference")),
    MetricSpec("ragchecker.faithfulness", "RAGChecker · Faithfulness", ("query", "documents", "answer")),
    MetricSpec("ragchecker.precision", "RAGChecker · Claim Precision", ("query", "answer", "reference")),
    MetricSpec("ragchecker.recall", "RAGChecker · Claim Recall in Answer", ("query", "answer", "reference")),
    MetricSpec("ragchecker.f1", "RAGChecker · Claim F1", ("query", "answer", "reference")),
    MetricSpec("ragchecker.claim_recall", "RAGChecker · Claim Recall in Documents", ("query", "documents", "reference")),
    MetricSpec("ragchecker.context_precision", "RAGChecker · Context Precision", ("query", "documents", "reference")),
    MetricSpec("ragchecker.context_utilization", "RAGChecker · Context Utilization", ("query", "documents", "answer", "reference")),
    MetricSpec("ragchecker.hallucination", "RAGChecker · Hallucination", ("query", "documents", "answer", "reference"), direction="lower"),
    MetricSpec("ragchecker.self_knowledge", "RAGChecker · Self-knowledge", ("query", "documents", "answer", "reference"), direction=None),
    MetricSpec("ragchecker.noise_sensitivity_in_relevant", "RAGChecker · Noise in Relevant Documents",
               ("query", "documents", "answer", "reference"), direction="lower"),
    MetricSpec("ragchecker.noise_sensitivity_in_irrelevant", "RAGChecker · Noise in Irrelevant Documents",
               ("query", "documents", "answer", "reference"), direction="lower"),
)}


@lru_cache(maxsize=12)
def package_version(name):
    """Return the installed version of a package, or ``None``."""
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def dependencies_installed(extra):
    """Return whether every package of an optional extra is installed.

    Args:
        extra: Name of the extra, such as ``"ragchecker"``.

    Returns:
        ``True`` when all of its libraries can be imported by version lookup.
    """
    option = next((o for o in INSTALL_OPTIONS if o["extra"] == extra), None)
    names = option["libraries"] if option else (extra,)
    return all(package_version(name) is not None for name in names)


def catalog():
    """Return the JSON-ready catalog with the installation status of each metric."""
    return [dict(key=m.key, name=m.name, inputs=m.inputs, judge=m.judge,
                 library=m.library, installed=dependencies_installed(m.library), extra=m.library) for m in METRICS.values()]


# Download sizes measured with `pip download` on Linux x86_64, Python 3.13 (2026-12-13), beyond the
# 0.18 GB that `pip install ragang` already downloads. Installed size on disk is larger.
INSTALL_OPTIONS = (
    dict(extra="ko", libraries=("kiwipiepy",), download_gb=0.10,
         note="Kiwi morphological analysis of Korean for the lexical metrics."),
    dict(extra="multilingual", libraries=("kiwipiepy", "SudachiPy", "SudachiDict-core", "icu4py"), download_gb=0.19,
         note="The ko extra plus word segmentation of Japanese, Chinese, Thai, Lao, Khmer and Burmese."),
    dict(extra="ragas", libraries=("ragas",), download_gb=0.11,
         note="Ragas metrics. Ragas usage analytics are turned off by RAGANG."),
    dict(extra="ragchecker", libraries=("ragchecker", "refchecker"), download_gb=3.2,
         note="RAGChecker metrics. About 3.0 GB of this is PyTorch with NVIDIA CUDA libraries."),
    dict(extra="api", libraries=("anthropic",), download_gb=0.01,
         note="Official Anthropic SDK for Claude judges. OpenAI and Gemini judges need no extra package."),
)


def install_options():
    """Return the optional extras with their install command, size and status."""
    return [dict(extra=o["extra"], command=f'pip install "ragang[{o["extra"]}]"', download_gb=o["download_gb"],
                 installed=all(package_version(name) is not None for name in o["libraries"]), note=o["note"])
            for o in INSTALL_OPTIONS]
