from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field

class Ambiguity(BaseModel):
    question: str
    impact: str
    proposed_default: str
    resolved_answer: Optional[str] = None

class NormalizedRequirement(BaseModel):
    title: str
    scenario: Literal["greenfield", "brownfield", "test_docs"]
    problem_statement: str
    functional_requirements: list[str] = Field(default_factory=list)
    non_functional_requirements: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    ambiguities: list[Ambiguity] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)

class TaskNode(BaseModel):
    id: str
    title: str
    description: str
    role: Literal["architect", "coder", "qa_docs", "risk_validator"]
    depends_on: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)

class TaskPlan(BaseModel):
    rationale: str
    tasks: list[TaskNode]

class Architecture(BaseModel):
    overview: str
    components: list[str] = Field(default_factory=list)
    data_flows: list[str] = Field(default_factory=list)
    api_contract: list[str] = Field(default_factory=list)
    data_model: list[str] = Field(default_factory=list)
    technology_choices: list[str] = Field(default_factory=list)
    scalability: str = ""

class GeneratedFile(BaseModel):
    path: str
    purpose: str
    category: Literal["code", "test", "docs", "contract", "config"]
    content: str

class ArtifactBundle(BaseModel):
    summary: str
    files: list[GeneratedFile] = Field(default_factory=list)

class Risk(BaseModel):
    id: str
    severity: Literal["high", "medium", "low"]
    description: str
    mitigation: str

class RiskReport(BaseModel):
    risks: list[Risk] = Field(default_factory=list)
    tradeoffs: list[str] = Field(default_factory=list)
    validation_strategy: list[str] = Field(default_factory=list)
    assumptions_and_limitations: list[str] = Field(default_factory=list)

class GuardrailIssue(BaseModel):
    file_path: str
    rule: str
    severity: Literal["error", "warning"]
    message: str

class TestResult(BaseModel):
    executed: bool
    passed: bool
    return_code: int
    duration_seconds: float
    stdout: str = ""
    stderr: str = ""

class ValidationReport(BaseModel):
    syntax_ok: bool
    security_ok: bool
    issues: list[GuardrailIssue] = Field(default_factory=list)
    test_result: TestResult
    heal_attempts: int = 0

class ExecutionEvent(BaseModel):
    stage: str
    status: str
    detail: str
