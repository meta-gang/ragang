"""Cache RAGChecker's claim extraction and entailment decisions within one request."""

from ragchecker import RAGChecker, RAGResults
from ragchecker.container import RAGResult, RetrievedDoc
from ragchecker.metrics import METRIC_REQUIREMENTS
from refchecker.base import RCClaim
from refchecker.extractor.llm_extractor import LLMExtractor

from ragang.metrics.builtin._validation import parse_judge_json
from ragang.toolkits.scoring import invalid_output, missing, text_present


_LABELS = ("Entailment", "Neutral", "Contradiction")
_SCHEMA = {"type": "object", "properties": {"label": {"type": "string", "enum": list(_LABELS)}},
           "required": ["label"], "additionalProperties": False}


_PARTS = ("subject", "predicate", "object")
_CLAIM_SCHEMA = {
    "type": "object", "required": ["claims"], "additionalProperties": False,
    "properties": {"claims": {"type": "array", "items": {
        "type": "object", "required": list(_PARTS), "additionalProperties": False,
        "properties": {part: {"type": "string"} for part in _PARTS},
    }}},
}


class StructuredExtractor(LLMExtractor):
    """Keep RefChecker prompts and extraction flow, parsing model output only as JSON."""

    def parse_claims(self, response, *args, **kwargs):
        """Parse claims from a JSON answer.

        Args:
            response: Judge answer.
            *args: Ignored arguments of the RefChecker interface.
            **kwargs: Ignored arguments of the RefChecker interface.

        Returns:
            The distinct claims as triplets.

        Raises:
            MeasurementError: If the answer is malformed or holds no claim.
        """
        try:
            data = parse_judge_json(response)
            if not isinstance(data, dict) or set(data) != {"claims"} or not isinstance(data["claims"], list):
                raise invalid_output()
            claims = []
            for item in data["claims"]:
                if not isinstance(item, dict) or set(item) != set(_PARTS) or not all(text_present(item[p]) for p in _PARTS):
                    raise invalid_output()
                claim = tuple(item[p] for p in _PARTS)
                if claim not in claims:
                    claims.append(claim)
        except (TypeError, ValueError, KeyError):
            raise invalid_output() from None
        if not claims:
            raise missing("The text contains no verifiable claim.", "no_claims")
        return [RCClaim("triplet", list(claim), None) for claim in claims]


class CheckerSession:
    """RAGChecker state of one sample, shared by all of its metrics.

    Claims and entailment labels are requested once and reused. A failed step fails every metric
    that depends on it without asking the judge again.
    """
    def __init__(self, sample, judge):
        self.judge = judge
        self.failures = {}
        self.row = RAGResult(query_id=sample.get("request_id", "sample"),
                             query=sample.get("standalone_query") or sample["query"],
                             gt_answer=sample.get("reference"), response=sample.get("answer"),
                             retrieved_context=[RetrievedDoc(d.get("source_id"), d["text"]) for d in sample.get("documents") or []])
        self.batch = RAGResults([self.row])
        self.checker = RAGChecker(extractor_name="local", checker_name="local", joint_check=True, joint_check_num=1,
                                  custom_llm_api_func=self.extract)
        self.checker.extractor = StructuredExtractor(model="local")

    def extract(self, prompts):
        """Return the raw claim extraction answer for each prompt."""
        answers = []
        for prompt in prompts:
            response = self.judge.request_json(
                "Extract only claims in the final answer in the task below. Ignore examples as sources of claims. "
                "Preserve names, numbers, units and the language of the answer. Return the subject, predicate and "
                "object of each claim in the required JSON schema.", prompt, _CLAIM_SCHEMA)
            if not text_present(response.get("text")):
                raise invalid_output()
            answers.append(response["text"])
        return answers

    def labels(self, prompts):
        """Return the entailment label for each prompt."""
        answers = []
        for prompt in prompts:
            response = self.judge.request_json("Classify the single claim in the supplied task. Return the decision in the JSON label field.", prompt, _SCHEMA)
            try:
                label = parse_judge_json(response.get("text"))["label"]
            except (ValueError, TypeError, KeyError):
                raise invalid_output() from None
            if label not in _LABELS:
                raise invalid_output()
            answers.append(label)
        return answers

    def score(self, name):
        """Calculate one RAGChecker metric.

        Args:
            name: Metric name without the library prefix.

        Returns:
            The score and its evidence.

        Raises:
            MeasurementError: If the judge output is unusable or the metric has no denominator.
        """
        for req in METRIC_REQUIREMENTS[name]:
            if getattr(self.row, req) is not None:
                continue
            side = "response" if req.endswith("2response") else "gt_answer"
            if side in self.failures:
                raise self.failures[side]
            if req in self.failures:
                raise self.failures[req]
            try:
                self.checker.custom_llm_api_func = self.extract
                self.checker.extract_claims([self.row], extract_type=side)
            except Exception as exc:
                self.failures[side] = exc
                raise
            try:
                self.checker.custom_llm_api_func = self.labels
                self.checker.check_claims(self.batch, check_type=req)
            except Exception as exc:
                self.failures[req] = exc
                raise
        if name == "context_utilization" and not any("Entailment" in labels for labels in self.row.retrieved2answer):
            raise missing("No reference claim was found in the retrieved documents, so utilization has no denominator.", "no_recalled_claims")
        self.checker.evaluate(self.batch, metrics=[name])
        evidence = []
        if name == "faithfulness":
            for claim, labels in zip(self.row.response_claims, self.row.retrieved2response, strict=True):
                indices = [index for index, label in enumerate(labels) if label == "Entailment"]
                evidence.append(dict(claim=" · ".join(claim), grounded=bool(indices), source_document_indices=indices,
                                     source_attribution_verified=False))
        return self.row.metrics[name], evidence
