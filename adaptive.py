"""Deterministic chat latency policy; no classifier inference or external services."""
from dataclasses import dataclass
import re

MODES = ("auto", "fast", "balanced", "deep", "legacy")

@dataclass(frozen=True)
class Policy:
    name: str
    tokens: int
    deadline: int
    review: bool

def choose(prompt, mode="auto", *, strict=False, files=False, history=False):
    if mode not in MODES:
        raise ValueError("Invalid speed mode.")
    if mode == "legacy":
        return Policy("legacy", 768, 600, True)
    complex_task = bool(re.search(
        r"\b(analy[sz]e|compare|derive|prove|debug|design|implement|evaluate|"
        r"calculate|solve|inventory|medical|legal|financial|diagnos\w*|dosage|invest\w*|"
        r"step.by.step|comprehensive|detailed|in detail|research|explain why|verify|review|code|"
        r"equation|algorithm|security|architecture|forecast|probability|medicine|health|tax|contract|law|safety|symptom\w*|prescription|compare|essay|report|long)\b|"
        r"حلل|حلّل|قارن|احسب|برهن|استنتج|بالتفصيل|صمم|تشخيص|علاج|دواء|استثمار|راجع|تحقق|خطوة بخطوة|بحث|برمج|حل المسألة|قانون|أعراض|جرعة|صحة|تقرير",
        prompt, re.I)) or bool(re.search(r"\d\s*[-+*/^×÷=]\s*\d", prompt))
    # Explicit numerical/structured requests and document grounding stay conservative.
    if strict or complex_task or len(prompt) > 450:
        name = "deep"
    elif files or history:
        name = "balanced"
    elif mode == "auto":
        # Only short, clear, everyday definitions and explicit short writing tasks
        # receive fast mode automatically. Unknown intents remain balanced.
        simple = re.search(r"^(what (?:is|are)\b|define\b|hello\b|hi\b|"
                           r"write (?:a|one) short\b|ما (?:هو|هي)\b|يعني ايه\b|عرف\b|اكتب جملة قصيرة)", prompt.strip(), re.I)
        name = "fast" if simple and len(prompt) <= 140 else "balanced"
    else:
        name = mode
    if mode == "deep":
        name = "deep"
    elif mode == "balanced" and name == "fast":
        name = "balanced"
    return {"fast": Policy("fast", 192, 30, False),
            "balanced": Policy("balanced", 448, 60, False),
            "deep": Policy("deep", 1152, 120, True)}[name]
