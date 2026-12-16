import sys, unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from gp_engine.config import GPConfig
from gp_engine.workflow import Workflow

class GPTests(unittest.TestCase):
    def test_gemini_model_default_and_overrides(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(GPConfig.from_env(provider="gemini").model, "gemini-3.5-flash-lite")
            self.assertEqual(GPConfig.from_env(provider="gemini", model="custom-model").model, "custom-model")
        with patch.dict("os.environ", {"GP_MODEL": "env-model"}, clear=True):
            self.assertEqual(GPConfig.from_env(provider="gemini").model, "env-model")

    def test_provider_error_is_not_reported_as_user_abort(self):
        from gp_engine.cli import main
        from gp_engine.llm.base import LLMError
        with patch("gp_engine.cli.Workflow", side_effect=LLMError("model unavailable")):
            self.assertEqual(main(["--requirement", "Example", "--provider", "gemini"]), 1)

    def test_mock_url_workflow(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            cfg=GPConfig(provider="mock",model="mock-deterministic-v1",output_dir=d,approve_gates=True,max_heal_attempts=1)
            report=Workflow(cfg).run("Build a scalable URL shortener service with APIs and analytics")
            self.assertTrue(report["validation"]["syntax_ok"])
            self.assertTrue(report["validation"]["test_result"]["passed"])

    def test_guardrails_reject_traversal(self):
        from gp_engine.tools import Guardrails
        from gp_engine.models import GeneratedFile
        syntax,security,issues=Guardrails().validate([GeneratedFile(path="../escape.py",purpose="bad",category="code",content="x=1")])
        self.assertFalse(security)

    def test_guardrails_reject_non_python_code(self):
        from gp_engine.tools import Guardrails
        from gp_engine.models import GeneratedFile
        files = [GeneratedFile(path="main.go", purpose="application", category="code", content="package main")]
        syntax, security, issues = Guardrails().validate(files)
        self.assertFalse(syntax)
        self.assertIn("python-only", {issue.rule for issue in issues})

    def test_python_agents_include_source_for_qa(self):
        from gp_engine.agents import ArchitectAgent, CoderAgent, QADocsAgent
        from gp_engine.llm.mock import MockClient
        from gp_engine.models import Architecture, ArtifactBundle, GeneratedFile, NormalizedRequirement

        class CaptureClient(MockClient):
            def structured(self, system, prompt, model):
                self.last_system, self.last_prompt = system, prompt
                if model is Architecture:
                    return Architecture(overview="Python service")
                return ArtifactBundle(summary="example")

        client = CaptureClient()
        requirement = NormalizedRequirement(title="Example", scenario="greenfield", problem_statement="Example")
        architecture = Architecture(overview="Python service")
        ArchitectAgent(client).design(requirement)
        self.assertIn("Python", client.last_system)
        CoderAgent(client).generate(requirement, architecture)
        self.assertIn("Python", client.last_system)
        source = GeneratedFile(path="app.py", purpose="app", category="code", content="def greet(): return 'hello'")
        QADocsAgent(client).generate(requirement, architecture, [source])
        self.assertIn(source.content, client.last_prompt)

if __name__=="__main__": unittest.main()
