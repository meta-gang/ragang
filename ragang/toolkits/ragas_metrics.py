"""Delegate scoring and prompts to Ragas. Route structured generation to the configured judge."""

from collections import Counter

from ragas import _analytics
from ragas.llms.base import InstructorBaseRagasLLM

from ragang.metrics.builtin._validation import parse_judge_json
from ragang.toolkits.scoring import answer_text, invalid_output, text_present


# Ragas caches its opt-out check; clear it in case Ragas was imported before RAGANG set it.
_analytics.do_not_track.cache_clear()


class StructuredJudge(InstructorBaseRagasLLM):
    """Ragas LLM that answers through the configured judge and collects its verdicts as evidence."""
    def __init__(self, client):
        self.client = client
        self.statements = []
        self.evidence = []

    def generate(self, prompt, response_model):
        """Ask the judge for one structured answer.

        Args:
            prompt: Prompt written by Ragas.
            response_model: Pydantic model of the expected answer.

        Returns:
            The validated answer.

        Raises:
            MeasurementError: If the answer is incomplete or changes the extracted statements.
        """
        response = self.client.request_json(
            "Follow the evaluation task and return the required JSON. Keep statement wording when assigning verdicts.",
            prompt, response_model.model_json_schema())
        text = answer_text(response)
        try:
            result = response_model.model_validate(parse_judge_json(text), strict=True)
            items = getattr(result, "classifications", None)
            if items is None:
                items = result.statements
            if not items:
                raise invalid_output()
            if isinstance(items[0], str):
                if not all(map(text_present, items)):
                    raise invalid_output()
                self.statements = items
                return result
            if self.statements and Counter(s.strip() for s in self.statements) != Counter(i.statement.strip() for i in items):
                raise invalid_output()
            for item in items:
                vote = getattr(item, "verdict", getattr(item, "attributed", None))
                if vote not in (0, 1) or not text_present(item.statement) or not text_present(item.reason):
                    raise invalid_output()
                self.evidence.append(dict(claim=item.statement, reason=item.reason, grounded=bool(vote), source_attribution_verified=False))
            return result
        except (ValueError, TypeError, AttributeError, KeyError):
            raise invalid_output() from None

    async def agenerate(self, prompt, response_model):
        """Asynchronous entry point required by Ragas. Calls ``generate``."""
        return self.generate(prompt, response_model)


async def score(key, row, client):
    """Calculate one Ragas metric.

    Args:
        key: Metric name without the library prefix.
        row: Validated sample.
        client: Judge, or ``None`` for metrics that need none.

    Returns:
        The score and its evidence.
    """
    if key in {"id_recall", "id_precision"}:
        from ragas import SingleTurnSample
        from ragas.metrics import IDBasedContextPrecision, IDBasedContextRecall
        metric = IDBasedContextRecall() if key == "id_recall" else IDBasedContextPrecision()
        retrieved = [d["source_id"] for d in row["documents"]]
        expected = row["reference_ids"]
        sample = SingleTurnSample(retrieved_context_ids=retrieved, reference_context_ids=expected)
        value = await metric.single_turn_ascore(sample)
        hits = len(set(retrieved) & set(expected))
        return value, [dict(reason=f"{hits} matching IDs · {len(set(retrieved))} retrieved · {len(set(expected))} expected.")]
    if key in {"exact_match", "string_presence"}:
        from ragas.metrics.collections import ExactMatch, StringPresence
        metric = ExactMatch() if key == "exact_match" else StringPresence()
        result = await metric.ascore(response=row["answer"], reference=row["reference"])
        return result.value, []
    from ragas.metrics.collections import ContextRecall, Faithfulness
    llm = StructuredJudge(client)
    args = dict(user_input=row.get("standalone_query") or row["query"],
                retrieved_contexts=[d["text"] for d in row["documents"]])
    if key == "context_recall":
        result = await ContextRecall(llm=llm).ascore(reference=row["reference"], **args)
    else:
        result = await Faithfulness(llm=llm).ascore(response=row["answer"], **args)
    return result.value, llm.evidence
