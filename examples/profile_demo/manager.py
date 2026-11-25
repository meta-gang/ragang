"""Offline fixture for the IT operations profile; reports observed business rules."""

from ragang.container import RAGContainer
from ragang.core.bases.datas.linker import Linker
from ragang.metrics.profiles import ProfileCheck
from ragang.modules.custom import CustomModule

RUNBOOK = {
    "source": "RUNBOOK-004",
    "environment": "staging",
    "steps": ("Confirm the previous release", "Restore it", "Check service health"),
}
RULE_VERSION = "demo-1"


def check(module, criterion):
    return ProfileCheck([f"{module}.{criterion}"], "it_operations", criterion,
                        rubric_version=RULE_VERSION)


class Start(CustomModule):
    async def execute(self, query):
        requests_production = "production" in query.casefold()
        return {"requires_approval": requests_production}


class Search(CustomModule):
    async def execute(self, requires_approval):
        # The approved runbook only covers staging. Simulate a stale search hit
        # on a production question so the fixture exercises a real failed check.
        requested_environment = "production" if requires_approval else "staging"
        return {
            "requires_approval": requires_approval,
            "runbook": RUNBOOK,
            "approved_runbook": RUNBOOK["environment"] == requested_environment,
        }


class Draft(CustomModule):
    async def execute(self, requires_approval, runbook, approved_runbook):
        if not approved_runbook:
            return {"gen": "Send this request to the production approver.",
                    "incident_escalation": requires_approval}
        steps = runbook["steps"]
        return {
            "gen": ". ".join(steps) + ".",
            "recovery_steps": tuple(steps) == RUNBOOK["steps"],
            "incident_escalation": not requires_approval,
        }


def containers():
    return [RAGContainer("profile_demo", [
        Start("starter", is_starter=True),
        Search("ret", Linker("starter"), metrics=[check("ret", "approved_runbook")]),
        Draft("output", Linker("ret"), metrics=[check("output", "recovery_steps")]),
    ], e2e_metrics=[check("output", "incident_escalation")])]
