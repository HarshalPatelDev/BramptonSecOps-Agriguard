from dataclasses import dataclass
from typing import Any


PRIORITIES = (
    (90, "Act now"),
    (75, "Next up"),
    (52, "Plan a fix"),
    (35, "Keep an eye on it"),
    (0, "Good to know"),
)


@dataclass(frozen=True)
class RuleResult:
    rule_key: str
    subject_key: str
    asset_id: Any | None
    connection_id: Any | None
    title: str
    rationale: str
    recommendation: str
    score: int
    priority: str
    framework_mappings: dict[str, list[str]]


FRAMEWORKS = {
    "asset_owner_not_recorded": {
        "cis_controls_v8": ["17.1"],
        "nist_csf_2_0": ["GV.RR-02"],
        "iec_62443": ["SR 2.1"],
    },
    "internet_exposed_critical_asset": {
        "cis_controls_v8": ["12.2", "13.10"],
        "nist_csf_2_0": ["PR.IR-01", "DE.CM-01"],
        "iec_62443": ["SR 5.1", "SR 5.2"],
    },
    "internet_access_without_mfa": {
        "cis_controls_v8": ["6.3", "6.5"],
        "nist_csf_2_0": ["PR.AA-03"],
        "iec_62443": ["SR 1.1", "SR 1.3"],
    },
    "critical_asset_backup_not_tested": {
        "cis_controls_v8": ["11.2", "11.5"],
        "nist_csf_2_0": ["PR.DS-11", "RC.RP-03"],
        "iec_62443": ["SR 7.3"],
    },
    "important_activity_not_logged": {
        "cis_controls_v8": ["8.2", "8.5"],
        "nist_csf_2_0": ["DE.CM-03", "PR.PS-04"],
        "iec_62443": ["SR 6.1"],
    },
    "critical_asset_access_not_reviewed": {
        "cis_controls_v8": ["5.1", "6.1"],
        "nist_csf_2_0": ["PR.AA-05"],
        "iec_62443": ["SR 2.1"],
    },
    "critical_asset_admin_accounts_not_separated": {
        "cis_controls_v8": ["5.4", "6.8"],
        "nist_csf_2_0": ["PR.AA-05"],
        "iec_62443": ["SR 1.1", "SR 2.1"],
    },
    "third_party_remote_access_controls": {
        "cis_controls_v8": ["6.8", "12.7"],
        "nist_csf_2_0": ["PR.AA-05", "PR.IR-01"],
        "iec_62443": ["SR 1.1", "SR 2.6"],
    },
}


def _value(subject: Any, key: str, default: Any = None) -> Any:
    if isinstance(subject, dict):
        return subject.get(key, default)
    return getattr(subject, key, default)


def _priority(score: int) -> str:
    return next(label for threshold, label in PRIORITIES if score >= threshold)


def _score(base: int, criticality: int, exposed: bool = False) -> int:
    return min(100, base + (criticality - 1) * 4 + (8 if exposed else 0))


def _result(
    rule_key: str,
    subject_key: str,
    asset_id: Any | None,
    connection_id: Any | None,
    title: str,
    rationale: str,
    recommendation: str,
    score: int,
) -> RuleResult:
    return RuleResult(
        rule_key=rule_key,
        subject_key=subject_key,
        asset_id=asset_id,
        connection_id=connection_id,
        title=title,
        rationale=rationale,
        recommendation=recommendation,
        score=score,
        priority=_priority(score),
        framework_mappings=FRAMEWORKS[rule_key],
    )


def evaluate_risks(assets: list[Any], connections: list[Any]) -> list[RuleResult]:
    results = []
    by_id = {_value(asset, "id"): asset for asset in assets}

    for asset in assets:
        asset_id = _value(asset, "id")
        name = _value(asset, "name", "This asset")
        criticality = int(_value(asset, "criticality", 3))
        exposed = bool(_value(asset, "internet_exposed", False))
        is_critical = criticality >= 4

        if not str(_value(asset, "owner", "") or "").strip():
            results.append(_result(
                "asset_owner_not_recorded", str(asset_id), asset_id, None,
                "A person or team is not recorded as this asset's owner",
                f"No accountable owner is recorded for {name}, so reviews and recovery decisions may be missed.",
                "Assign a business or technical owner and record who approves access, reviews important settings, and contacts the supplier.",
                _score(22, criticality),
            ))

        if exposed and is_critical:
            results.append(_result(
                "internet_exposed_critical_asset", str(asset_id), asset_id, None,
                "An important business system is reachable from the internet",
                f"{name} is both internet-exposed and highly important to the business.",
                "Confirm that public access is necessary, restrict it to required services and people, keep the system updated, and review access logs.",
                _score(70, criticality, True),
            ))

        if exposed and _value(asset, "mfa_enabled") is not True:
            results.append(_result(
                "internet_access_without_mfa", str(asset_id), asset_id, None,
                "Online access does not have confirmed multi-factor authentication",
                f"{name} is internet-exposed and multi-factor authentication is not confirmed for its accounts.",
                "Confirm named accounts and require multi-factor authentication for remote and administrator access. Review recovery methods and remove unused accounts.",
                _score(62, criticality, True),
            ))

        if is_critical and _value(asset, "backups_tested") is not True:
            results.append(_result(
                "critical_asset_backup_not_tested", str(asset_id), asset_id, None,
                "Recovery for an important system is not confirmed",
                f"{name} has business criticality {criticality}/5, but a successful backup and recovery test is not recorded.",
                "Identify the data and settings needed to resume work, keep a protected backup, and document a safe restore test with the system owner.",
                _score(54, criticality),
            ))

        if is_critical and _value(asset, "logging_enabled") is not True:
            results.append(_result(
                "important_activity_not_logged", str(asset_id), asset_id, None,
                "Important system activity is not confirmed as recorded",
                f"Sign-ins or configuration changes on {name} may be difficult to review after an unexpected event.",
                "Confirm that important sign-ins, configuration changes, and vendor sessions are recorded. Restrict log deletion and assign someone to review them.",
                _score(42, criticality),
            ))

        if is_critical and _value(asset, "access_reviewed") is not True:
            results.append(_result(
                "critical_asset_access_not_reviewed", str(asset_id), asset_id, None,
                "Access to an important system needs review",
                f"Current access for {name} has not been confirmed against each person's role.",
                "Review named user and administrator accounts with the owner, remove access that is no longer needed, and record the next review date.",
                _score(44, criticality),
            ))

        if is_critical and _value(asset, "admin_accounts_separated") is not True:
            results.append(_result(
                "critical_asset_admin_accounts_not_separated", str(asset_id), asset_id, None,
                "Administrator access is not confirmed as separate from everyday use",
                f"People using {name} may also use privileged access for routine work.",
                "Confirm who needs administrator access and use separate named accounts for administrative tasks. Protect those accounts with multi-factor authentication.",
                _score(38, criticality),
            ))

    for connection in connections:
        target_id = _value(connection, "target_asset_id")
        if not _value(connection, "remote_access", False):
            continue
        target = by_id.get(target_id)
        criticality = int(_value(target, "criticality", 3)) if target else 3
        name = _value(target, "name", "the connected asset") if target else "the connected asset"
        always_on = bool(_value(connection, "always_on", False))
        approved = _value(connection, "approved")
        mfa_enabled = _value(connection, "mfa_enabled")

        if always_on or approved is not True or mfa_enabled is not True:
            missing = []
            if always_on:
                missing.append("the connection is always on")
            if approved is not True:
                missing.append("approval and session ownership are not confirmed")
            if mfa_enabled is not True:
                missing.append("multi-factor authentication is not confirmed")
            results.append(_result(
                "third_party_remote_access_controls", str(_value(connection, "id")), target_id,
                _value(connection, "id"),
                "Third-party remote access needs tighter controls",
                f"Remote access to {name} is configured and {', '.join(missing)}.",
                "Use named accounts, multi-factor authentication, owner approval, and time-limited sessions. Disable access when support is not scheduled and review recorded sessions.",
                _score(70 + (6 if always_on else 0), criticality),
            ))

    return sorted(results, key=lambda finding: (-finding.score, finding.title, finding.subject_key))
