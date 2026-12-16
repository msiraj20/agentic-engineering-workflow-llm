from __future__ import annotations
import ast, os, shutil, subprocess, sys, time, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from .models import GeneratedFile, GuardrailIssue, TestResult

IGNORE_DIRS={".git",".venv","venv","__pycache__","node_modules",".pytest_cache"}

class Workspace:
    def __init__(self, root: str):
        self.root=Path(root).resolve(); self.root.mkdir(parents=True, exist_ok=True)
    def safe(self, rel: str) -> Path:
        clean=rel.lstrip("/\\"); target=(self.root/clean).resolve()
        if not target.is_relative_to(self.root): raise RuntimeError("Path traversal blocked")
        return target
    def write_files(self, files: list[GeneratedFile]):
        for f in files:
            target=self.safe(f.path); target.parent.mkdir(parents=True, exist_ok=True); target.write_text(f.content, encoding="utf-8")
    def copy_repo(self, source: str) -> list[str]:
        src=Path(source).resolve()
        if not src.is_dir(): raise FileNotFoundError(source)
        copied=[]
        for item in src.rglob("*"):
            if any(part in IGNORE_DIRS for part in item.parts): continue
            if item.is_file():
                rel=item.relative_to(src).as_posix(); dest=self.safe(rel); dest.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(item,dest); copied.append(rel)
        return copied

class RepoInspector:
    def __init__(self, root: str): self.root=Path(root).resolve()
    def inspect(self) -> dict:
        if not self.root.is_dir(): raise FileNotFoundError(str(self.root))
        modules=[]; routes=[]; frameworks=set(); tests=[]
        for p in self.root.rglob("*.py"):
            if any(part in IGNORE_DIRS for part in p.parts): continue
            rel=p.relative_to(self.root).as_posix()
            text=p.read_text(encoding="utf-8",errors="replace")
            if p.name.startswith("test_"): tests.append(rel)
            try:
                tree=ast.parse(text)
                for node in ast.walk(tree):
                    if isinstance(node,(ast.Import,ast.ImportFrom)):
                        names=[a.name for a in node.names] if isinstance(node,ast.Import) else [node.module or ""]
                        for name in names:
                            top=name.split('.')[0]
                            if top in {"fastapi","flask","django","pydantic","pytest","sqlalchemy"}: frameworks.add(top)
                    if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                        for dec in node.decorator_list:
                            if isinstance(dec,ast.Call) and isinstance(dec.func,ast.Attribute) and dec.func.attr in {"get","post","put","delete","patch"}:
                                if dec.args and isinstance(dec.args[0],ast.Constant): routes.append(f"{dec.func.attr.upper()} {dec.args[0].value}")
            except SyntaxError: pass
            modules.append(rel)
        return {"root":str(self.root),"modules":modules,"routes":sorted(set(routes)),"frameworks":sorted(frameworks),"tests":tests}

class Guardrails:
    SECRET=re.compile(r"(?:AIza[0-9A-Za-z_-]{35}|gsk_[0-9A-Za-z]{20,}|sk-[0-9A-Za-z]{20,})")
    def validate(self, files: list[GeneratedFile]):
        syntax_ok=True; security_ok=True; issues=[]
        for f in files:
            if ".." in f.path.split("/") or f.path.startswith("/"): security_ok=False; issues.append(GuardrailIssue(file_path=f.path,rule="path-traversal",severity="error",message="Unsafe path")); continue
            if f.category in {"code", "test"} and Path(f.path).suffix.lower() != ".py":
                syntax_ok=False
                issues.append(GuardrailIssue(file_path=f.path,rule="python-only",severity="error",message="Application and test code must be Python (.py)."))
                continue
            if f.path.endswith(".py"):
                try:
                    tree=ast.parse(f.content,filename=f.path)
                    for node in ast.walk(tree):
                        if isinstance(node,ast.Call):
                            name=node.func.id if isinstance(node.func,ast.Name) else (node.func.attr if isinstance(node.func,ast.Attribute) else "")
                            if name in {"eval","exec","system","popen","compile"}:
                                security_ok=False; issues.append(GuardrailIssue(file_path=f.path,rule="dynamic-execution",severity="error",message=f"Blocked call: {name}"))
                except SyntaxError as exc:
                    syntax_ok=False; issues.append(GuardrailIssue(file_path=f.path,rule="python-syntax",severity="error",message=f"SyntaxError: {exc.msg}"))
            if self.SECRET.search(f.content): security_ok=False; issues.append(GuardrailIssue(file_path=f.path,rule="hardcoded-secret",severity="error",message="Potential API key detected"))
        return syntax_ok,security_ok,issues

class TestRunner:
    def run(self, root: Path, timeout: int=60) -> TestResult:
        tests=list(root.rglob("test_*.py"))+list(root.rglob("*_test.py"))
        if not tests:
            return TestResult(executed=False,passed=False,return_code=1,duration_seconds=0,stdout="",stderr="No test files found")
        env={k:v for k,v in os.environ.items() if k not in {"GEMINI_API_KEY","GROQ_API_KEY","OPENAI_API_KEY","GOOGLE_API_KEY"}}
        env["PYTHONPATH"]=";".join(filter(None,[str(root),env.get("PYTHONPATH")]))
        env["PYTHONDONTWRITEBYTECODE"]="1"
        start=time.perf_counter()
        try:
            proc=subprocess.run([sys.executable,"-m","pytest","-q","--tb=short"],cwd=str(root),env=env,capture_output=True,text=True,timeout=timeout)
            return TestResult(executed=True,passed=proc.returncode==0,return_code=proc.returncode,duration_seconds=round(time.perf_counter()-start,3),stdout=proc.stdout[-6000:],stderr=proc.stderr[-4000:])
        except subprocess.TimeoutExpired:
            return TestResult(executed=True,passed=False,return_code=124,duration_seconds=round(time.perf_counter()-start,3),stdout="",stderr=f"Timed out after {timeout} seconds")
