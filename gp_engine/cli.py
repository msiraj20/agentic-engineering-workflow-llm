from __future__ import annotations
import argparse, re, uuid
from datetime import datetime
from pathlib import Path
from .config import GPConfig
from .llm.base import LLMError
from .workflow import Workflow


def parse_args(argv=None):
    p=argparse.ArgumentParser(description="Dynamic Agentic Software Engineering Workflow")
    p.add_argument("--requirement",required=True,help="Natural-language software requirement")
    p.add_argument("--provider",choices=["mock","gemini","groq","openai_compat","ollama"])
    p.add_argument("--model")
    p.add_argument("--repo")
    p.add_argument("--approve-gates",action="store_true")
    p.add_argument("--output")
    p.add_argument("--run-id")
    return p.parse_args(argv)


def main(argv=None):
    args=parse_args(argv)
    cfg=GPConfig.from_env(provider=args.provider,model=args.model,repo_path=args.repo,approve_gates=args.approve_gates)
    if args.output:
        base=Path(args.output)
    else:
        base=Path(__file__).resolve().parent.parent/"runs"
    run_id=args.run_id or datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8]
    slug=re.sub(r"[^a-z0-9]+","-",args.requirement.lower()).strip("-")[:35] or "requirement"
    cfg.output_dir=str(base / (run_id + "-" + slug))
    try:
        report=Workflow(cfg).run(args.requirement)
        print("\nWORKFLOW COMPLETE")
        print("Output:",cfg.output_dir)
        print("LLM:",report["provider"]+"/"+report["model"])
        print("Test result:",report["validation"]["test_result"]["passed"])
        print("Report:",str(Path(cfg.output_dir)/"ENGINEERING_SUMMARY.md"))
        return 0 if report["validation"]["test_result"]["passed"] else 1
    except LLMError as exc:
        print("LLM ERROR:",exc); return 1
    except RuntimeError as exc:
        print("ABORTED:",exc); return 2
    except Exception as exc:
        print("ERROR:",exc); return 1
