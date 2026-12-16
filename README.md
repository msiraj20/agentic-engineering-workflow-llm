# GP — Dynamic Agentic Software Engineering Workflow

## Purpose
GP turns a natural-language software requirement into staged engineering artifacts using an LLM-backed or offline mock workflow.

It targets Python for generated application and test code. Live providers generate implementation and tests dynamically; acceptance criteria, policy, and human sign-off remain required. A passing test run does not prove that generated code meets the requirements.

## Setup
```powershell
cd C:\GP
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run with the offline mock provider
```powershell
python run.py --requirement "Build a URL shortener" --provider mock --approve-gates
```

## Run with Gemini free-tier API
```powershell
$env:GEMINI_API_KEY="your-key"
python run.py --requirement "Build a scalable URL pension service for employee retirement pension" --provider gemini --approve-gates
```

Get a Gemini key from Google AI Studio. Do not commit the key. The default model is `gemini-3.5-flash-lite`; use `--model MODEL_ID` to select another model available to your account. Check current free-tier availability, quotas, and data terms before sending private requirements or repository code.

## Run with Groq or another OpenAI-compatible endpoint
```powershell
$env:GROQ_API_KEY="your-key"
python run.py --requirement "Build a TikTok-style game" --provider groq --approve-gates
```

Local Ollama-compatible endpoint:
```powershell
python run.py --requirement "Build an inventory alert service" --provider ollama --approve-gates
```

## Brownfield repository
```powershell
python run.py --requirement "Add overdue task filtering" --repo C:\path\to\repo --provider mock --approve-gates
```

The repository is copied into the run output; GP does not modify the source repository.

## Tests
```powershell
python -B -m unittest discover -s tests -v
python -B -m pytest -q
```

## Safety model
- Unique run folders prevent overwrite.
- Pydantic validates provider JSON responses.
- AST guardrails block path traversal, dynamic execution calls, and likely API-key literals.
- Test execution strips provider credentials and enforces a timeout.
- Generated tests run with your user account's permissions, not inside an OS/container sandbox. Do not run live-generated code on a machine with sensitive data or credentials; use a properly isolated environment.
- Human Gate 1 reviews normalized requirements; Gate 2 reviews validation.
