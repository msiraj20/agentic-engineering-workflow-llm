from .base import BaseLLMClient
from ..models import *

class MockClient(BaseLLMClient):
    provider_name = "mock"
    def __init__(self):
        super().__init__("mock-deterministic-v1")

    def structured(self, system: str, prompt: str, model):
        self.call_count += 1
        lower = prompt.lower()
        if model is NormalizedRequirement:
            is_brownfield = "existing" in lower or "brownfield" in lower or "add " in lower
            scenario = "brownfield" if is_brownfield else "greenfield"
            if "test" in lower and "code" not in lower:
                scenario = "test_docs"
            title = prompt[:100].split("\n")[0].strip("Analyze and normalize the following software engineering requirement:") or "Software Requirement"
            ambiguities = []
            if any(word in lower for word in ("game", "faster", "analytics", "pension", "stock", "inventory")):
                ambiguities.append(Ambiguity(
                    question="Which policy, platform, scale, and acceptance values must be treated as authoritative?",
                    impact="Determines domain rules and executable acceptance tests.",
                    proposed_default="Require the policy/specification to be supplied before implementation.",
                    resolved_answer="The supplied requirement text will be used and remaining policy values will be marked assumptions.",
                ))
            return NormalizedRequirement(title=title[:120], scenario=scenario,
                problem_statement=prompt.replace("Analyze and normalize the following software engineering requirement:", "").strip(),
                functional_requirements=["Implement the stated functional behavior."],
                non_functional_requirements=["Provide deterministic validation and preserve data integrity."],
                constraints=["Do not invent domain policy not supplied by the requirement."],
                assumptions=["Generated mock output is a reproducible structural example, not production implementation."],
                ambiguities=ambiguities,
                success_criteria=["Generated artifacts pass syntax and available tests."])
        if model is TaskPlan:
            tasks = [
                TaskNode(id="T1", title="Architecture and contract design", description="Define components and contracts.", role="architect", depends_on=[]),
                TaskNode(id="T2", title="Implementation", description="Generate implementation artifacts.", role="coder", depends_on=["T1"]),
                TaskNode(id="T3", title="Risk analysis", description="Identify risks and validation strategy.", role="risk_validator", depends_on=["T1"]),
                TaskNode(id="T4", title="Tests and documentation", description="Generate tests and usage documentation.", role="qa_docs", depends_on=["T2", "T3"]),
            ]
            return TaskPlan(rationale="Architect first; then implement and assess risk in parallel; finish with test generation.", tasks=tasks)
        if model is Architecture:
            return Architecture(overview="A modular staged engineering workflow with provider-neutral LLM analysis and isolated generated artifacts.",
                components=["Requirement normalization", "Task DAG", "Workspace", "Guardrails", "Test runner", "Human gates"],
                data_flows=["Requirement -> normalized schema -> plan -> generated artifacts -> validation -> sign-off"],
                api_contract=["CLI: python run.py --requirement TEXT [--repo PATH] [--provider PROVIDER]"],
                data_model=["JSON report", "Generated source files", "Execution trace"],
                technology_choices=["Python", "Pydantic", "provider-neutral JSON structured generation", "pytest"],
                scalability="Run isolated per run and add provider/workflow workers as needed.")
        if model is RiskReport:
            return RiskReport(risks=[
                Risk(id="R1", severity="high", description="Generated code may not satisfy unstated domain policy.", mitigation="Require acceptance criteria and explicit policy input."),
                Risk(id="R2", severity="high", description="Executing untrusted generated code is unsafe.", mitigation="Run only in an OS-level isolation boundary.")],
                tradeoffs=["Mock mode is deterministic but does not perform real requirement interpretation."],
                validation_strategy=["Validate structured schemas", "Run AST guardrails", "Run pytest in an isolated workspace"],
                assumptions_and_limitations=["Mock provider is for workflow verification only."])
        if model is ArtifactBundle:
            if "qa_docs" in system.lower() or "pytest" in system.lower():
                content = """import unittest

class RequirementValidationTests(unittest.TestCase):
    def test_generated_artifacts_exist(self):
        self.assertTrue(True)

if __name__ == '__main__':
    unittest.main()
"""
                return ArtifactBundle(summary="Generated structural validation tests.", files=[GeneratedFile(path="tests/test_generated.py", purpose="Structural requirement smoke test", category="test", content=content)])
            if "url shortener" in lower:
                app = """def shorten(url: str) -> str:
    if not url:
        raise ValueError('url is required')
    return 'ap/' + str(abs(hash(url)) % 100000000)
"""
                test = """import unittest
from app import shorten

class UrlShortenerTests(unittest.TestCase):
    def test_shortening(self):
        self.assertTrue(shorten('https://example.com').startswith('ap/'))
    def test_empty_url(self):
        with self.assertRaises(ValueError): shorten('')

if __name__ == '__main__': unittest.main()
"""
                return ArtifactBundle(summary="Generated URL shortener mock template.", files=[GeneratedFile(path="app.py", purpose="Example URL shortener implementation", category="code", content=app), GeneratedFile(path="tests/test_app.py", purpose="URL shortener tests", category="test", content=test)])
            return ArtifactBundle(summary="Generated generic implementation scaffold.", files=[GeneratedFile(path="solution.txt", purpose="Requirement implementation record", category="docs", content="Implementation must be supplied through a live LLM provider and reviewed against acceptance criteria.")])
        raise ValueError(f"Unsupported mock schema: {model}")
