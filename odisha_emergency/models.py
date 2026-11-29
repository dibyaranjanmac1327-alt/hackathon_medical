"""Data models for the Odisha offline emergency hospital finder."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Hospital:
    """Represents a hospital record stored in the local offline SQLite DB."""

    id: int
    name: str
    district: str
    city: str
    address: str
    lat: float
    lon: float
    emergency_phone: str
    ambulance_phone: str
    hospital_type: str  # "govt_medical_college", "dhh", "private_tertiary", "sdh"
    is_24x7: bool
    capabilities: tuple[str, ...]
    data_source: str
    verified_note: str = ""


@dataclass(frozen=True)
class TriageRule:
    """Maps an acute emergency event to required and preferred hospital capabilities."""

    code: str
    title: str
    short_label: str
    severity: str  # "critical", "urgent"
    required_capabilities: tuple[str, ...]
    preferred_capabilities: tuple[str, ...]
    first_aid_steps: tuple[str, ...]
    keywords: tuple[str, ...]
    call_ambulance_first: bool = True


@dataclass(frozen=True)
class TriageDecision:
    """Result of evaluating a selected emergency code or free-text symptom."""

    is_acute: bool
    matched_rule: TriageRule | None
    message: str


@dataclass(frozen=True)
class HospitalMatch:
    """A ranked hospital result with offline Haversine distance and capability match info."""

    hospital: Hospital
    distance_km: float
    matched_capabilities: tuple[str, ...]
    missing_required: tuple[str, ...]
    score: float
    is_exact_match: bool


@dataclass(frozen=True)
class OdishaLocation:
    """Pre-cached Odisha city/town/hub coordinates for offline selection without GPS."""

    name: str
    district: str
    lat: float
    lon: float
    aliases: tuple[str, ...] = field(default_factory=tuple)
