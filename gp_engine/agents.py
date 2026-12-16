from .llm.base import BaseLLMClient
from .models import *

class Agent:
    def __init__(self,llm:BaseLLMClient): self.llm=llm

class RequirementAgent(Agent):
    def analyze(self,requirement:str,codebase:dict|None=None):
        hint="" if not codebase else f"\nExisting repository map: {codebase}"
        system="Normalize this software requirement into a Pydantic-compatible engineering specification. Identify real ambiguities and never invent domain policy."
        return self.llm.structured(system,f"Analyze:\n{requirement}{hint}",NormalizedRequirement)

class PlannerAgent(Agent):
    def plan(self,req:NormalizedRequirement):
        system="Create a concise executable DAG of 4 tasks using architect, coder, risk_validator, and qa_docs roles. Target Python for all application and test code. Include dependencies and acceptance criteria."
        return self.llm.structured(system,req.model_dump_json(indent=2),TaskPlan)

class ArchitectAgent(Agent):
    def design(self,req:NormalizedRequirement):
        system="Act as a principal architect. Produce a concrete Python implementation architecture and acceptance-oriented contracts. Use Python for application and test code, not Go or another language."
        return self.llm.structured(system,req.model_dump_json(indent=2),Architecture)

class CoderAgent(Agent):
    def generate(self,req:NormalizedRequirement,arch:Architecture,repo_context:str=""):
        system="Act as a principal Python engineer. Generate complete, runnable Python application code with relative POSIX paths; do not generate Go or other application languages. Configuration and documentation files are allowed. Never hardcode secrets or unsafe shell calls.\nIf essential domain policy is missing, return a review scaffold rather than inventing that policy."
        prompt=req.model_dump_json(indent=2)+"\nARCHITECTURE:\n"+arch.model_dump_json(indent=2)+("\nREPO:\n"+repo_context if repo_context else "")
        return self.llm.structured(system,prompt,ArtifactBundle)
    def heal(self,req:NormalizedRequirement,current:list[GeneratedFile],diagnostics:str):
        system="Repair the generated Python files. Return complete corrected files only; do not generate Go or other application languages. Preserve requirements and remove unsafe code."
        text="\n".join(f"### {f.path}\n{f.content}" for f in current)
        return self.llm.structured(system,f"Requirement: {req.model_dump_json()}\nDiagnostics:\n{diagnostics}\nCurrent files:\n{text}",ArtifactBundle)

class QADocsAgent(Agent):
    def generate(self,req:NormalizedRequirement,arch:Architecture,files:list[GeneratedFile]):
        system="Generate Python pytest tests and documentation that reflect the stated requirement and exercise the actual implementation. Do not create placeholder assertions or claim behavior not represented in source or supplied policy."
        source="\n\n".join(f"### {f.path}\n{f.content}" for f in files if f.category == "code")
        return self.llm.structured(system,"qa_docs\n"+req.model_dump_json()+"\n"+arch.model_dump_json()+"\nImplementation:\n"+source,ArtifactBundle)

class RiskAgent(Agent):
    def analyze(self,req:NormalizedRequirement,arch:Architecture):
        system="Analyze technical, security, operational, privacy, and validation risks. State assumptions and limitations."
        return self.llm.structured(system,req.model_dump_json()+"\n"+arch.model_dump_json(),RiskReport)
