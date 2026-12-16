from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
from .config import GPConfig
from .llm import create_llm
from .models import *
from .agents import RequirementAgent,PlannerAgent,ArchitectAgent,CoderAgent,QADocsAgent,RiskAgent
from .dag import DAGScheduler
from .tools import Workspace,RepoInspector,Guardrails,TestRunner

class Workflow:
    def __init__(self,config:GPConfig):
        self.config=config; self.llm=create_llm(config); self.workspace=Workspace(config.output_dir)
        self.requirements=RequirementAgent(self.llm); self.planner=PlannerAgent(self.llm)
        self.architect=ArchitectAgent(self.llm); self.coder=CoderAgent(self.llm)
        self.qa=QADocsAgent(self.llm); self.risk=RiskAgent(self.llm)
        self.events=[]
    def event(self,stage,status,detail): self.events.append(ExecutionEvent(stage=stage,status=status,detail=detail))
    def gate(self,name,approve_mode):
        if self.config.approve_gates:
            self.event(name,"APPROVED","auto-approved")
            return True
        print(f"\nGate: {name}"); choice=input("Approve? [a]pprove/[q]uit: ").strip().lower()
        if choice=="a": self.event(name,"APPROVED","human-approved"); return True
        self.event(name,"ABORTED","human-aborted"); return False
    def run(self,raw:str):
        codebase=None; repo_context=""
        if self.config.repo_path:
            inspector=RepoInspector(self.config.repo_path); codebase=inspector.inspect()
            copied=Workspace(self.config.output_dir).copy_repo(self.config.repo_path)
            self.event("brownfield","COMPLETED",f"Inspected {len(codebase['modules'])} modules; staged {len(copied)} files")
        req=self.requirements.analyze(raw,codebase); self.event("requirements","COMPLETED",req.title)
        if not self.gate("Gate 1: requirement review",self.config.approve_gates): raise RuntimeError("Aborted at Gate 1")
        plan=self.planner.plan(req); arch=self.architect.design(req)
        risk=self.risk.analyze(req,arch); artifacts=[]
        states=DAGScheduler(self.config.max_workers).execute(plan,lambda task:self._run_task(task,req,arch,artifacts,risk))
        validation=self._validate_and_heal(req,artifacts)
        if not self.gate("Gate 2: validation sign-off",self.config.approve_gates): raise RuntimeError("Aborted at Gate 2")
        self.workspace.write_files(artifacts)
        report={"raw_requirement":raw,"provider":self.llm.provider_name,"model":self.llm.model,"llm_calls":self.llm.call_count,
                "requirement":req.model_dump(),"task_plan":plan.model_dump(),"task_states":states,"architecture":arch.model_dump(),
                "risk_report":risk.model_dump(),"validation":validation.model_dump(),"execution_trace":[e.model_dump() for e in self.events],
                "artifacts":[{"path":f.path,"category":f.category,"purpose":f.purpose} for f in artifacts],"generated_at":datetime.now(timezone.utc).isoformat()}
        (self.workspace.root/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        md=self._render_md(report); (self.workspace.root/"ENGINEERING_SUMMARY.md").write_text(md,encoding="utf-8")
        return report
    def _run_task(self,task,req,arch,artifacts,risk):
        if task.role=="architect": return
        if task.role=="coder": bundle=self.coder.generate(req,arch); artifacts.extend(bundle.files); self.event("coder","COMPLETED",bundle.summary)
        elif task.role=="risk_validator": self.event("risk_validator","COMPLETED",f"{len(risk.risks)} risks identified")
        elif task.role=="qa_docs": bundle=self.qa.generate(req,arch,artifacts); artifacts.extend(bundle.files); self.event("qa_docs","COMPLETED",bundle.summary)
    def _validate_and_heal(self,req,artifacts):
        heal=0
        guard=Guardrails(); runner=TestRunner()
        while True:
            syntax,security,issues=guard.validate(artifacts)
            if syntax and security:
                self.workspace.write_files(artifacts); test=runner.run(self.workspace.root,self.config.test_timeout_seconds)
            else:
                test=TestResult(executed=False,passed=False,return_code=1,duration_seconds=0,stdout="",stderr="Blocked by guardrails")
            report=ValidationReport(syntax_ok=syntax,security_ok=security,issues=issues,test_result=test,heal_attempts=heal)
            if syntax and security and test.passed: return report
            if heal>=self.config.max_heal_attempts: return report
            diagnostics="\n".join(i.message for i in issues)+"\n"+test.stderr
            bundle=self.coder.heal(req,artifacts,diagnostics); heal+=1
            by={f.path:f for f in artifacts}
            for f in bundle.files: by[f.path]=f
            artifacts.clear(); artifacts.extend(by.values())
    def _render_md(self,r):
        req=r["requirement"]
        lines=[f"# Engineering Summary: {req['title']}","",f"**Original Requirement:** {r['raw_requirement']}","", "## Normalized Requirement",f"- Scenario: `{req['scenario']}`",f"- Problem: {req['problem_statement']}","", "## Task Plan"]
        for t in r["task_plan"]["tasks"]:
            state=r["task_states"].get(t["id"],{}).get("status","PENDING"); lines.append(f"- `{t['id']}` {t['title']} — {state}")
        val=r["validation"]; lines += ["", "## Validation",f"- Syntax: {'PASS' if val['syntax_ok'] else 'FAIL'}",f"- Security: {'PASS' if val['security_ok'] else 'FAIL'}",f"- Tests: {'PASS' if val['test_result']['passed'] else 'FAIL'}",f"- Heal attempts: {val['heal_attempts']}","", "## Limitations","- This workflow stages generated artifacts; it does not bypass an OS sandbox or claim requirement correctness beyond executable checks."]
        return "\n".join(lines)
