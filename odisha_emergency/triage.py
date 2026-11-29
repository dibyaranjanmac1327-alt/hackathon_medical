"""Acute-emergency-only triage rules and symptom matcher (offline, deterministic)."""

from __future__ import annotations

from odisha_emergency.models import TriageDecision, TriageRule

ACUTE_RULES: tuple[TriageRule, ...] = (
    TriageRule(
        code="road_accident",
        title="Road Accident / Severe Trauma / Bleeding",
        short_label="Accident / Trauma",
        severity="critical",
        required_capabilities=("er_24x7", "trauma"),
        preferred_capabilities=("icu", "blood_bank", "orthopedics", "surgery"),
        first_aid_steps=(
            "Call 108 (Ambulance) or 112 immediately if the patient is unconscious or trapped.",
            "Apply firm, clean pressure on active bleeding; do not remove embedded objects.",
            "Keep head, neck, and spine still if a high-impact crash or fall occurred.",
        ),
        keywords=(
            "accident",
            "crash",
            "trauma",
            "bleeding",
            "fracture",
            "broken bone",
            "head injury",
            "hit",
            "fall",
            "wound",
            "cut",
        ),
        call_ambulance_first=True,
    ),
    TriageRule(
        code="asthma_breathing",
        title="Asthma Attack / Severe Breathing Difficulty",
        short_label="Asthma / Breathing",
        severity="critical",
        required_capabilities=("er_24x7", "respiratory_oxygen"),
        preferred_capabilities=("icu",),
        first_aid_steps=(
            "Sit the person upright in a calm, ventilated spot; never force them to lie flat.",
            "Help them use their prescribed rescue inhaler (e.g., salbutamol) if available.",
            "Call 108 / 112 immediately if lips turn bluish, speech fails, or inhaler gives no relief.",
        ),
        keywords=(
            "asthma",
            "breathing",
            "breathless",
            "shortness of breath",
            "wheezing",
            "choking",
            "suffocation",
            "inhaler",
            "nebulizer",
            "oxygen",
            "respiratory",
        ),
        call_ambulance_first=True,
    ),
    TriageRule(
        code="cardiac_chest_pain",
        title="Chest Pain / Suspected Heart Attack",
        short_label="Chest Pain / Cardiac",
        severity="critical",
        required_capabilities=("er_24x7", "cardiac_cath"),
        preferred_capabilities=("icu",),
        first_aid_steps=(
            "Dial 108 / 112 immediately; do not let the patient drive themselves.",
            "Keep the patient seated and resting calmly; loosen tight clothing.",
            "If conscious and not allergic, follow emergency dispatcher guidance on aspirin.",
        ),
        keywords=(
            "chest pain",
            "heart attack",
            "cardiac",
            "palpitation",
            "angina",
            "collapsed",
            "left arm pain",
        ),
        call_ambulance_first=True,
    ),
    TriageRule(
        code="stroke",
        title="Suspected Stroke (Face Droop / Weakness / Slurred Speech)",
        short_label="Stroke / Paralysis",
        severity="critical",
        required_capabilities=("er_24x7", "stroke_unit"),
        preferred_capabilities=("icu",),
        first_aid_steps=(
            "Note the exact time symptoms started—treatment depends on time.",
            "Call 108 / 112 immediately; keep the person lying on their side if drowsy.",
            "Do NOT give food, water, or medicine by mouth due to swallowing risk.",
        ),
        keywords=(
            "stroke",
            "paralysis",
            "slurred speech",
            "face droop",
            "sudden weakness",
            "numbness",
            "unconscious",
        ),
        call_ambulance_first=True,
    ),
    TriageRule(
        code="snakebite_poisoning",
        title="Snakebite / Acute Poisoning / Sting",
        short_label="Snakebite / Poison",
        severity="critical",
        required_capabilities=("er_24x7", "poison_antivenom"),
        preferred_capabilities=("icu", "respiratory_oxygen"),
        first_aid_steps=(
            "Keep the patient calm and immobilize the bitten limb below heart level.",
            "Do NOT cut the wound, suck venom, or tie a tight tourniquet.",
            "Rush to the nearest Govt DHH / Medical College with anti-venom or dial 108.",
        ),
        keywords=(
            "snake",
            "snakebite",
            "bite",
            "poison",
            "poisoning",
            "pesticide",
            "overdose",
            "scorpion",
            "venom",
        ),
        call_ambulance_first=True,
    ),
    TriageRule(
        code="burns",
        title="Severe Burns / Fire / Scald / Electric Shock",
        short_label="Burns / Shock",
        severity="critical",
        required_capabilities=("er_24x7", "burns_unit"),
        preferred_capabilities=("icu", "surgery"),
        first_aid_steps=(
            "Cool thermal burns gently with clean running water for 15–20 minutes (no ice/toothpaste).",
            "Remove rings/watches near the burn before swelling starts; do not peel stuck cloth.",
            "For electric shock, ensure power is disconnected before touching the person; call 108.",
        ),
        keywords=(
            "burn",
            "burns",
            "fire",
            "scald",
            "acid",
            "electric shock",
            "electrocution",
        ),
        call_ambulance_first=True,
    ),
    TriageRule(
        code="anaphylaxis",
        title="Severe Allergic Reaction / Swelling / Hives",
        short_label="Severe Allergy",
        severity="critical",
        required_capabilities=("er_24x7", "respiratory_oxygen"),
        preferred_capabilities=("icu",),
        first_aid_steps=(
            "Use an epinephrine auto-injector immediately if the patient carries one.",
            "Lay the person flat with legs raised unless breathing is difficult (then sit upright).",
            "Call 108 / 112 immediately if throat/tongue swells or breathing worsens.",
        ),
        keywords=(
            "allergy",
            "allergic",
            "anaphylaxis",
            "swelling",
            "throat closing",
            "bee sting",
            "drug reaction",
        ),
        call_ambulance_first=True,
    ),
    TriageRule(
        code="pediatric_emergency",
        title="Child / Infant Acute Emergency (Seizure / High Fever / Injury)",
        short_label="Child Emergency",
        severity="urgent",
        required_capabilities=("er_24x7", "pediatrics_er"),
        preferred_capabilities=("respiratory_oxygen", "icu"),
        first_aid_steps=(
            "For seizures, place the child safely on their side and do not put anything in their mouth.",
            "Keep airway clear and seek immediate ER evaluation; dial 108 if unresponsive.",
        ),
        keywords=(
            "child",
            "baby",
            "infant",
            "pediatric",
            "seizure",
            "convulsion",
            "fits",
            "high fever",
        ),
        call_ambulance_first=True,
    ),
)

CHRONIC_OR_ROUTINE_HINTS: tuple[str, ...] = (
    "diabetes checkup",
    "routine checkup",
    "blood sugar test",
    "chronic",
    "annual check",
    "thyroid",
    "physiotherapy",
    "dental cleaning",
    "spectacles",
    "hair loss",
    "weight loss",
)

RULES_BY_CODE: dict[str, TriageRule] = {rule.code: rule for rule in ACUTE_RULES}


def get_rule(code: str) -> TriageRule | None:
    """Return an acute triage rule by code."""
    return RULES_BY_CODE.get(code.strip().lower())


def list_rules() -> tuple[TriageRule, ...]:
    """Return all configured acute emergency rules."""
    return ACUTE_RULES


def evaluate_emergency(code: str | None = None, query: str | None = None) -> TriageDecision:
    """Determine acute triage rule from explicit code or free-text symptom description."""
    if code:
        rule = get_rule(code)
        if rule is not None:
            return TriageDecision(
                is_acute=True,
                matched_rule=rule,
                message=f"Acute emergency matched: {rule.title}",
            )

    text = (query or "").strip().lower()
    if not text:
        default_rule = ACUTE_RULES[0]
        return TriageDecision(
            is_acute=True,
            matched_rule=default_rule,
            message="Showing nearest 24/7 emergency and trauma hospitals.",
        )

    for hint in CHRONIC_OR_ROUTINE_HINTS:
        if hint in text:
            return TriageDecision(
                is_acute=False,
                matched_rule=None,
                message=(
                    "This tool is designed only for immediate accidents, injuries, and acute attacks—"
                    "not long-term chronic care or routine checkups. If symptoms have suddenly become "
                    "life-threatening, choose an emergency category or call 108 / 112."
                ),
            )

    best_rule: TriageRule | None = None
    best_hits = 0
    for rule in ACUTE_RULES:
        hits = sum(1 for kw in rule.keywords if kw in text)
        if hits > best_hits:
            best_hits = hits
            best_rule = rule

    if best_rule is not None:
        return TriageDecision(
            is_acute=True,
            matched_rule=best_rule,
            message=f"Acute emergency matched: {best_rule.title}",
        )

    return TriageDecision(
        is_acute=True,
        matched_rule=None,
        message=(
            "No specific specialty keyword matched—showing all nearest 24/7 emergency hospitals. "
            "Call 108 or 112 if the situation is life-threatening."
        ),
    )
