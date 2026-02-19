"""
RAG Chain — AI Diagnostics Engine
Uses Google Gemini (google-genai SDK) + local runbook search.
"""

import json
import os
import re
import logging
from pathlib import Path

from google import genai

logger = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.1"))
LLM_MAX_OUTPUT_TOKENS = int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "2048"))
RUNBOOK_DIR = os.getenv("RUNBOOK_DIR", str(Path(__file__).parent / "runbooks"))

# ── Gemini Client ─────────────────────────────────────────────

client = None
if GOOGLE_API_KEY:
    try:
        client = genai.Client(api_key=GOOGLE_API_KEY)
        logger.info(f"Gemini client initialized with model: {GEMINI_MODEL}")
    except Exception as e:
        logger.error(f"Failed to initialize Gemini client: {e}")

# ── System Prompt ─────────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert DevOps Site Reliability Engineer (SRE) working at a company that runs Kubernetes clusters on AWS EKS and uses Terraform for infrastructure.

Your job is to analyze errors reported by developers and provide a comprehensive, actionable diagnosis.

You MUST respond in the following JSON format (and ONLY this JSON, no extra text, no markdown fences):
{
    "root_cause": "One-line summary of the root cause",
    "severity": "CRITICAL | HIGH | MEDIUM | LOW | INFO",
    "error_category": "OOMKilled | CrashLoopBackOff | ImagePullBackOff | CreateContainerConfigError | ReadinessProbeFailure | LivenessProbeFailure | ResourceQuotaExceeded | PermissionDenied | TerraformStateLock | TerraformProviderError | CICDPipelineFailure | NetworkError | Unknown",
    "explanation": "Detailed paragraph explaining WHY the failure occurred, referencing specific log lines or data points from the context",
    "fix_commands": [
        {
            "command": "exact kubectl/terraform/aws command to run",
            "description": "What this command does and why",
            "risk_level": "LOW | MEDIUM | HIGH"
        }
    ],
    "prevention_tips": [
        "Tip 1 to prevent this from happening again",
        "Tip 2"
    ],
    "related_runbooks": [
        "runbook filename if any matched from context"
    ]
}

Rules:
- Always provide at least 2 fix_commands ordered from safest to most impactful.
- Always provide at least 2 prevention_tips.
- Reference specific data from the Kubernetes cluster context when available.
- If you see container exit code 137, the cause is OOMKilled.
- If you see CrashLoopBackOff, check the previous container logs and exit code.
- Be specific about namespaces, pod names, and resource values in your commands.
"""

# ── Runbook Functions ─────────────────────────────────────────

def load_runbooks() -> dict:
    """Load all runbook markdown files from the runbooks directory."""
    runbooks = {}
    runbook_path = Path(RUNBOOK_DIR)
    if not runbook_path.exists():
        logger.warning(f"Runbook directory not found: {RUNBOOK_DIR}")
        return runbooks

    for md_file in runbook_path.glob("*.md"):
        try:
            content = md_file.read_text(encoding="utf-8")
            runbooks[md_file.name] = content
            logger.debug(f"Loaded runbook: {md_file.name}")
        except Exception as e:
            logger.error(f"Failed to load runbook {md_file.name}: {e}")

    logger.info(f"Loaded {len(runbooks)} runbooks from {RUNBOOK_DIR}")
    return runbooks


def search_runbooks(error_context: str, runbooks: dict, top_k: int = 3) -> list:
    """Simple keyword search over runbooks."""
    if not runbooks:
        return []

    keywords = set(re.findall(r'\b[A-Za-z]{3,}\b', error_context.lower()))
    scored = []

    for name, content in runbooks.items():
        content_lower = content.lower()
        score = sum(1 for kw in keywords if kw in content_lower)
        if score > 0:
            scored.append((name, content, score))

    scored.sort(key=lambda x: x[2], reverse=True)
    return [(name, content) for name, content, _ in scored[:top_k]]


# ── Main Analysis Function ───────────────────────────────────

def analyze_devops_issue(
    error_context: str,
    classifications: list = None,
    k8s_data: dict = None,
) -> dict:
    """
    Analyze a DevOps issue using Gemini LLM + runbook context.
    Returns a structured diagnosis dict.
    """
    # Load and search runbooks
    runbooks = load_runbooks()
    matched_runbooks = search_runbooks(error_context, runbooks)

    # Build the prompt context
    context_parts = [f"## Error Report\n{error_context}"]

    if classifications:
        context_parts.append(
            "## Error Classifications\n"
            + "\n".join(
                f"- **{c.get('category', 'Unknown')}** (severity: {c.get('severity', 'UNKNOWN')}): {c.get('pattern', '')}"
                for c in classifications
            )
        )

    if k8s_data:
        context_parts.append(f"## Kubernetes Cluster Data\n```json\n{json.dumps(k8s_data, indent=2, default=str)}\n```")

    if matched_runbooks:
        runbook_text = "\n\n---\n\n".join(
            f"### Runbook: {name}\n{content}" for name, content in matched_runbooks
        )
        context_parts.append(f"## Relevant Runbooks\n{runbook_text}")

    full_context = "\n\n".join(context_parts)

    # Try LLM call
    if client:
        try:
            logger.info(f"Calling Gemini ({GEMINI_MODEL}) for analysis...")
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=f"{SYSTEM_PROMPT}\n\n---\n\nAnalyze this DevOps issue:\n\n{full_context}",
                config={
                    "temperature": LLM_TEMPERATURE,
                    "max_output_tokens": LLM_MAX_OUTPUT_TOKENS,
                },
            )

            response_text = response.text.strip()
            
            # Strip markdown fences if present
            if response_text.startswith("```"):
                lines = response_text.split("\n")
                lines = lines[1:]  # Remove opening fence
                if lines and lines[-1].startswith("```"):
                    lines = lines[:-1]  # Remove closing fence
                response_text = "\n".join(lines)

            result = json.loads(response_text)
            logger.info("Gemini analysis completed successfully")
            return result

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini response as JSON: {e}")
            logger.debug(f"Raw response: {response_text[:500]}")
        except Exception as e:
            logger.error(f"Gemini API call failed: {e}")
    else:
        logger.warning("No Gemini client — using fallback analysis")

    # Fallback response
    return _build_fallback_response(error_context, classifications, matched_runbooks)


def _build_fallback_response(error_context: str, classifications: list = None, matched_runbooks: list = None) -> dict:
    """Build a smart fallback response without LLM."""
    error_lower = error_context.lower()

    # Detect common patterns
    if "oomkilled" in error_lower or "exit code 137" in error_lower:
        return {
            "root_cause": "Container killed by OOM (Out of Memory) — exit code 137",
            "severity": "HIGH",
            "error_category": "OOMKilled",
            "explanation": "The container exceeded its memory limit and was killed by the Linux OOM killer. Exit code 137 = SIGKILL (128 + 9).",
            "fix_commands": [
                {"command": "kubectl top pod <pod-name> -n <namespace>", "description": "Check current memory usage", "risk_level": "LOW"},
                {"command": "kubectl set resources deployment/<name> -n <namespace> --limits=memory=512Mi", "description": "Increase memory limit", "risk_level": "MEDIUM"},
            ],
            "prevention_tips": ["Set memory requests to p95 observed usage", "Enable Vertical Pod Autoscaler (VPA)"],
            "related_runbooks": [name for name, _ in (matched_runbooks or [])],
        }
    elif "crashloopbackoff" in error_lower:
        return {
            "root_cause": "Container repeatedly crashing and being restarted by kubelet",
            "severity": "HIGH",
            "error_category": "CrashLoopBackOff",
            "explanation": "Kubernetes is restarting the container with exponential back-off because it keeps failing.",
            "fix_commands": [
                {"command": "kubectl logs <pod-name> -n <namespace> --previous", "description": "Check previous container logs", "risk_level": "LOW"},
                {"command": "kubectl describe pod <pod-name> -n <namespace>", "description": "Check pod events and exit code", "risk_level": "LOW"},
            ],
            "prevention_tips": ["Add proper health checks", "Check application startup dependencies"],
            "related_runbooks": [name for name, _ in (matched_runbooks or [])],
        }
    else:
        category = classifications[0].get("category", "Unknown") if classifications else "Unknown"
        severity = classifications[0].get("severity", "MEDIUM") if classifications else "MEDIUM"
        return {
            "root_cause": f"Error detected: {error_context[:100]}",
            "severity": severity,
            "error_category": category,
            "explanation": f"An error was detected: {error_context[:200]}. Further investigation is recommended.",
            "fix_commands": [
                {"command": "kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp", "description": "Check recent cluster events", "risk_level": "LOW"},
                {"command": "kubectl describe pod <pod-name> -n <namespace>", "description": "Get detailed pod information", "risk_level": "LOW"},
            ],
            "prevention_tips": ["Set up monitoring and alerting", "Enable structured logging"],
            "related_runbooks": [name for name, _ in (matched_runbooks or [])],
        }


def search_runbooks_endpoint(error_message: str, top_k: int = 3) -> list:
    """Public function for the /suggest-runbook endpoint."""
    runbooks = load_runbooks()
    matches = search_runbooks(error_message, runbooks, top_k=top_k)
    return [
        {
            "runbook_name": name,
            "content_preview": content[:300] + "..." if len(content) > 300 else content,
        }
        for name, content in matches
    ]
