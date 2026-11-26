"""Deterministic, standard-library foundations for optional AAWF tools.

These helpers do not call a model, provider, host application, or MCP runtime.
They return JSON-serializable plans and evidence records for an adapter to use.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from typing import Any


SCHEMA_VERSION = "1.0"
_IDENTIFIER_KEYS = ("task_id", "policy_id", "model_id", "model_settings_id", "rubric_id")
_MATCHED_IDENTIFIER_KEYS = ("task_id", "model_id", "model_settings_id", "rubric_id")
_RESOURCE_UNITS = {
    "tokens": "tokens",
    "latency_ms": "ms",
    "cost_usd": "USD",
    "energy_wh": "Wh",
    "water_ml": "mL",
}
_MAX_ID_LENGTH = 256
_MAX_TEXT_LENGTH = 200_000
_MAX_CHUNKS = 128
_MAX_TOTAL_CHUNK_CHARS = 1_000_000
_MAX_JSON_METADATA_CHARS = 1_000_000
_MAX_CONTEXT_GATE_TOKENS = 100_000
_MAX_METRIC_VALUE = 1_000_000_000_000_000
_MAX_TOKEN_COUNT = 1_000_000_000_000
_MAX_REVIEW_ATTEMPTS = 100

_CAPABILITY_NAMES = (
    "tool_definition_exchange",
    "tool_invocation",
    "approved_document_retrieval",
    "supplied_context_processing",
    "model_parameter_control",
    "automatic_invocation",
    "provider_credentials",
    "provider_request_control",
    "consumer_pre_call_interception",
    "host_usage_events",
    "full_conversation_history",
    "response_suppression",
)
_CAPABILITY_STATUSES = {"supported", "unsupported", "unknown"}


def _is_number(value: Any) -> bool:
    return type(value) in (int, float)


def _validate_resource(value: Any, name: str) -> int | float | None:
    if value is None:
        return None
    if name == "tokens":
        if type(value) is not int:
            raise ValueError("tokens must be a non-negative integer or null")
        if value < 0 or value > _MAX_TOKEN_COUNT:
            raise ValueError("tokens are outside the supported range")
        return value
    if not _is_number(value):
        raise ValueError(f"{name} must be a finite non-negative number or null")
    if value < 0 or value > _MAX_METRIC_VALUE or not math.isfinite(value):
        raise ValueError(f"{name} is outside the supported finite non-negative range")
    return value


def _validate_metrics(value: Any, label: str) -> dict[str, int | float | None]:
    if value is None:
        value = {}
    if not isinstance(value, Mapping):
        raise ValueError(f"{label}.metrics must be an object")
    unknown = set(value) - set(_RESOURCE_UNITS)
    if unknown:
        raise ValueError(f"unknown {label} metric(s): {', '.join(sorted(map(str, unknown)))}")
    return {name: _validate_resource(value.get(name), name) for name in _RESOURCE_UNITS}


def _identifier_value(value: Any, name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string or null")
    if len(value) > _MAX_ID_LENGTH:
        raise ValueError(f"{name} exceeds {_MAX_ID_LENGTH} characters")
    return value if value.strip() else None


def _validate_arm(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} must be an object")
    unknown = set(value) - {"identifiers", "metrics"}
    if unknown:
        raise ValueError(f"unknown {label} field(s): {', '.join(sorted(map(str, unknown)))}")
    raw_ids = value.get("identifiers", {})
    if raw_ids is None:
        raw_ids = {}
    if not isinstance(raw_ids, Mapping):
        raise ValueError(f"{label}.identifiers must be an object")
    unknown_ids = set(raw_ids) - set(_IDENTIFIER_KEYS)
    if unknown_ids:
        raise ValueError(f"unknown {label} identifier(s): {', '.join(sorted(map(str, unknown_ids)))}")
    identifiers = {key: _identifier_value(raw_ids.get(key), key) for key in _IDENTIFIER_KEYS}
    metrics = _validate_metrics(value.get("metrics"), label)
    return {"identifiers": identifiers, "metrics": metrics}


def _compare_identifiers(baseline: Mapping[str, Any], candidate: Mapping[str, Any]) -> dict[str, Any]:
    ids = {
        key: baseline[key] if baseline[key] == candidate[key] else None
        for key in _MATCHED_IDENTIFIER_KEYS
    }
    ids["policy_id"] = {"baseline": baseline["policy_id"], "candidate": candidate["policy_id"]}
    missing = [key for key in _IDENTIFIER_KEYS if baseline[key] is None or candidate[key] is None]
    mismatched = [
        key for key in _MATCHED_IDENTIFIER_KEYS
        if baseline[key] is not None and candidate[key] is not None and baseline[key] != candidate[key]
    ]
    status = "incomparable" if mismatched else "unknown" if missing else "comparable"
    return {
        "status": status,
        "matched": ids,
        "policy_pair": ids["policy_id"],
        "missing": missing,
        "mismatched": mismatched,
        "policy_ids_may_differ_for_the_treatment_comparison": True,
    }


def _validate_assessment(value: Any, label: str) -> dict[str, Any]:
    if value is None:
        value = {}
    if not isinstance(value, Mapping):
        raise ValueError(f"quality.{label} must be an object")
    unknown = set(value) - {"score", "accepted", "source"}
    if unknown:
        raise ValueError(f"unknown quality.{label} field(s): {', '.join(sorted(map(str, unknown)))}")

    score = value.get("score")
    if score is not None:
        if not _is_number(score) or score < 0 or score > 100 or not math.isfinite(score):
            raise ValueError("quality scores must be finite numbers from 0 through 100, or null")
    accepted = value.get("accepted")
    if accepted is not None and type(accepted) is not bool:
        raise ValueError("quality accepted must be true, false, or null")
    source = value.get("source", "unknown")
    if not isinstance(source, str):
        raise ValueError("quality source must be a string")
    source_aliases = {"human": "human_reviewed", "reviewer": "human_reviewed"}
    source = source_aliases.get(source, source)
    if source not in {"human_reviewed", "assistant_reported", "unknown"}:
        raise ValueError("quality source must be human_reviewed, assistant_reported, or unknown")
    return {"score": score, "accepted": accepted, "source": source}


def _quality_direction(assessments: Mapping[str, Mapping[str, Any]], comparable: bool) -> dict[str, Any]:
    base = assessments["baseline"]
    cand = assessments["candidate"]
    source = base["source"]
    sources_match = source == cand["source"] and source != "unknown"
    status = "unknown"
    if comparable and sources_match:
        status = "human_reviewed" if source == "human_reviewed" else "assistant_reported_only"

    score_delta: int | float | None = None
    score_direction = "unknown"
    acceptance_change = "unknown"
    if status != "unknown":
        if base["score"] is not None and cand["score"] is not None:
            score_delta = cand["score"] - base["score"]
            score_direction = "improved" if score_delta > 0 else "regressed" if score_delta < 0 else "unchanged"
        if base["accepted"] is not None and cand["accepted"] is not None:
            acceptance_change = (
                "improved" if not base["accepted"] and cand["accepted"]
                else "regressed" if base["accepted"] and not cand["accepted"]
                else "unchanged"
            )

    observed_directions = [d for d in (score_direction, acceptance_change) if d != "unknown"]
    if status == "unknown" or not observed_directions:
        overall = "unknown"
    elif "improved" in observed_directions and "regressed" in observed_directions:
        overall = "mixed"
    elif "improved" in observed_directions:
        overall = "improved"
    elif "regressed" in observed_directions:
        overall = "regressed"
    else:
        overall = "unchanged"
    return {
        "status": status,
        "score_delta_points": score_delta,
        "score_direction": score_direction,
        "acceptance_change": acceptance_change,
        "direction": overall,
    }


def build_impact_receipt(
    *,
    baseline: Mapping[str, Any],
    candidate: Mapping[str, Any],
    overhead: Mapping[str, Any] | None = None,
    quality: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a matched, evidence-labeled comparison without making causal claims.

    Each arm has ``identifiers`` (task_id, policy_id, model_id,
    model_settings_id, rubric_id) and ``metrics``. Treatment policy IDs are
    retained as a pair and may differ; task, model, settings, and rubric IDs
    must match. Missing measurements or identifiers remain unknown. Explicit
    zero overhead is required before a net resource comparison can be
    calculated for that metric.
    """
    base = _validate_arm(baseline, "baseline")
    cand = _validate_arm(candidate, "candidate")
    extra = _validate_metrics(overhead, "overhead")
    comparability = _compare_identifiers(base["identifiers"], cand["identifiers"])

    if quality is None:
        quality = {}
    if not isinstance(quality, Mapping):
        raise ValueError("quality must be an object")
    unknown_quality = set(quality) - {"baseline", "candidate"}
    if unknown_quality:
        raise ValueError(f"unknown quality field(s): {', '.join(sorted(map(str, unknown_quality)))}")
    assessments = {
        "baseline": _validate_assessment(quality.get("baseline"), "baseline"),
        "candidate": _validate_assessment(quality.get("candidate"), "candidate"),
    }
    quality_comparison = _quality_direction(assessments, comparability["status"] == "comparable")

    resources: dict[str, Any] = {}
    for name, unit in _RESOURCE_UNITS.items():
        b = base["metrics"][name]
        c = cand["metrics"][name]
        h = extra[name]
        complete = comparability["status"] == "comparable" and b is not None and c is not None and h is not None
        net_saving = b - c - h if complete else None
        direction = (
            "lower_use" if net_saving > 0 else "higher_use" if net_saving < 0 else "equal_use"
        ) if net_saving is not None else "unknown"
        resources[name] = {
            "unit": unit,
            "baseline_observed": b,
            "candidate_observed": c,
            "extra_overhead_observed": h,
            "net_saving_after_overhead": net_saving,
            "direction": direction,
            "status": "complete" if complete else comparability["status"] if comparability["status"] != "comparable" else "incomplete_measurements",
        }

    token_direction = resources["tokens"]["direction"]
    q_direction = quality_comparison["direction"]
    interpretation = "not_enough_comparable_evidence"
    if q_direction in {"improved", "regressed"} and token_direction in {"lower_use", "higher_use"}:
        interpretation = f"quality_{q_direction}_with_{token_direction.replace('_use', '')}_token_use"

    return {
        "schema_version": SCHEMA_VERSION,
        "kind": "aawf.impact_receipt",
        "input_provenance": {
            "metrics": "caller_supplied",
            "quality_source": "caller_declared",
            "independently_verified": False,
        },
        "identifiers": comparability["matched"],
        "comparability": comparability,
        "observations": {
            "baseline_metrics": base["metrics"],
            "candidate_metrics": cand["metrics"],
            "extra_overhead_metrics": extra,
            "quality": assessments,
        },
        "resource_comparison": resources,
        "quality_comparison": quality_comparison,
        "paired_interpretation": interpretation,
        "overall_sustainability_verdict": "not_assigned",
        "causal_claim": "not_established_by_paired_observations",
    }


def _check_json_value(value: Any, path: str = "chunk", depth: int = 0, active: set[int] | None = None) -> None:
    if depth > 32:
        raise ValueError(f"{path} exceeds the maximum metadata nesting depth")
    if active is None:
        active = set()
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError(f"{path} contains a non-finite number")
        return
    if isinstance(value, list):
        marker = id(value)
        if marker in active:
            raise ValueError(f"{path} contains a cyclic value")
        active.add(marker)
        try:
            for index, child in enumerate(value):
                _check_json_value(child, f"{path}[{index}]", depth + 1, active)
        finally:
            active.remove(marker)
        return
    if isinstance(value, Mapping):
        marker = id(value)
        if marker in active:
            raise ValueError(f"{path} contains a cyclic value")
        active.add(marker)
        try:
            for key, child in value.items():
                if not isinstance(key, str):
                    raise ValueError(f"{path} object keys must be strings")
                _check_json_value(child, f"{path}.{key}", depth + 1, active)
        finally:
            active.remove(marker)
        return
    raise ValueError(f"{path} contains a value that is not JSON-serializable")


def _json_copy(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _json_copy(child) for key, child in value.items()}
    if isinstance(value, list):
        return [_json_copy(child) for child in value]
    return value


def _explicitly_optional(chunk: Mapping[str, Any]) -> bool:
    # `required: false` is an explicit opt-out of protection used by the
    # repository's context fixtures; absent flags always default to protected.
    if chunk.get("required") is True:
        return False
    if "optional" in chunk:
        return chunk["optional"] is True
    return chunk.get("required") is False


def _id_is_referenced(main_prompt: str, chunk_id: str) -> bool:
    # Token boundaries avoid treating an ordinary letter inside a word as a
    # source reference. IDs with punctuation are conservatively matched literally.
    if re.fullmatch(r"[\w-]+", chunk_id, flags=re.UNICODE):
        return re.search(rf"(?<![\w-]){re.escape(chunk_id)}(?![\w-])", main_prompt, flags=re.UNICODE) is not None
    return chunk_id in main_prompt


def _estimate_tokens(text: str) -> int:
    # Local byte-count heuristic only. It is not a provider tokenizer measurement.
    byte_count = len(text.encode("utf-8"))
    return (byte_count + 3) // 4


def _duplicate_signature(chunk: Mapping[str, Any]) -> str:
    # Different provenance or source metadata can carry distinct meaning even
    # when the visible text matches. Ignore only identity and eligibility flags.
    comparable_fields = {
        key: value for key, value in chunk.items()
        if key not in {"id", "optional", "required"}
    }
    return json.dumps(comparable_fields, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def validate_context_exclusions(value: Any, identifiers: set[str]) -> set[str]:
    """Validate caller declarations; they do not establish semantic irrelevance."""
    if value is None:
        return set()
    if type(value) is not list or len(value) > _MAX_CHUNKS:
        raise ValueError("exclude_ids must be a bounded list")
    if any(type(item) is not str or not item.strip() or len(item) > _MAX_ID_LENGTH for item in value):
        raise ValueError("Invalid exclusion identifier")
    if len(set(value)) != len(value) or not set(value).issubset(identifiers):
        raise ValueError("Exclusions must identify unique existing chunks")
    return set(value)


def reduce_optional_context(
    main_prompt: str,
    chunks: Sequence[Mapping[str, Any]],
    *,
    minimum_optional_tokens: int = 64,
    exclude_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Remove optional exact duplicates or declared exclusions, without storage."""
    if not isinstance(main_prompt, str):
        raise ValueError("main_prompt must be a string")
    if len(main_prompt) > _MAX_TEXT_LENGTH:
        raise ValueError(f"main_prompt exceeds {_MAX_TEXT_LENGTH} characters")
    if not isinstance(chunks, Sequence) or isinstance(chunks, (str, bytes)):
        raise ValueError("chunks must be a sequence of chunk objects")
    if len(chunks) > _MAX_CHUNKS:
        raise ValueError(f"chunks may contain at most {_MAX_CHUNKS} items")
    if type(minimum_optional_tokens) is not int or not 0 <= minimum_optional_tokens <= _MAX_CONTEXT_GATE_TOKENS:
        raise ValueError(f"minimum_optional_tokens must be an integer from 0 through {_MAX_CONTEXT_GATE_TOKENS}")

    originals: list[dict[str, Any]] = []
    identifiers: set[str] = set()
    total_chars = 0
    total_metadata_chars = 0
    for index, raw in enumerate(chunks):
        if not isinstance(raw, Mapping):
            raise ValueError(f"chunks[{index}] must be an object")
        _check_json_value(raw, f"chunks[{index}]")
        if "id" not in raw or not isinstance(raw["id"], str) or not raw["id"].strip():
            raise ValueError(f"chunks[{index}].id must be a non-empty string")
        chunk_id = raw["id"]
        if len(chunk_id) > _MAX_ID_LENGTH:
            raise ValueError(f"chunks[{index}].id exceeds {_MAX_ID_LENGTH} characters")
        if chunk_id in identifiers:
            raise ValueError(f"chunk IDs must be unique: {chunk_id}")
        identifiers.add(chunk_id)
        if not isinstance(raw.get("text"), str):
            raise ValueError(f"chunks[{index}].text must be a string")
        if len(raw["text"]) > _MAX_TEXT_LENGTH:
            raise ValueError(f"chunks[{index}].text exceeds {_MAX_TEXT_LENGTH} characters")
        for flag in ("optional", "required"):
            if flag in raw and type(raw[flag]) is not bool:
                raise ValueError(f"chunks[{index}].{flag} must be a boolean")
        total_chars += len(raw["text"])
        if total_chars > _MAX_TOTAL_CHUNK_CHARS:
            raise ValueError(f"chunk text exceeds {_MAX_TOTAL_CHUNK_CHARS} total characters")
        json_ready = _json_copy(raw)
        encoded = json.dumps(json_ready, ensure_ascii=False, allow_nan=False)
        if len(encoded) > _MAX_JSON_METADATA_CHARS:
            raise ValueError(f"chunks[{index}] JSON representation is too large")
        total_metadata_chars += len(encoded)
        if total_metadata_chars > _MAX_JSON_METADATA_CHARS:
            raise ValueError(f"chunk JSON representations exceed {_MAX_JSON_METADATA_CHARS} total characters")
        originals.append(json_ready)

    exclusions = validate_context_exclusions(exclude_ids, identifiers)
    return _reduce_validated_optional_context(main_prompt, originals,
        minimum_optional_tokens=minimum_optional_tokens,
        exclusions=exclusions if exclude_ids is not None else None)


def _reduce_validated_optional_context(
    main_prompt: str,
    originals: list[dict[str, Any]],
    *,
    minimum_optional_tokens: int = 64,
    exclusions: set[str] | None = None,
) -> dict[str, Any]:
    """Internal reduction after a trusted request boundary validates once.

    The caller owns detached JSON-compatible chunk copies and has validated
    prompt/chunk types, flags, identifiers, depth and size limits, the token
    gate, and exclusions against those identifiers. None means exclusions were
    not requested; an empty set preserves an explicit empty declaration. Never
    expose this helper or a validation bypass as a client tool/schema option.
    """
    exclusions_requested = exclusions is not None
    exclusions = exclusions or set()
    optional_token_estimate = sum(_estimate_tokens(c["text"]) for c in originals if _explicitly_optional(c))
    input_token_estimate = _estimate_tokens(main_prompt) + sum(_estimate_tokens(c["text"]) for c in originals)
    has_optional = any(_explicitly_optional(c) for c in originals)
    gate_open = has_optional and optional_token_estimate >= minimum_optional_tokens
    gate_reason = (
        "no_explicit_optional_chunks" if not has_optional
        else "minimum_optional_token_gate_met" if gate_open
        else "below_minimum_optional_token_gate"
    )

    kept: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    # Index each exact, metadata-bearing signature once per request. A protected
    # occurrence is always retained, even when it follows an optional copy.
    # Prefer it as the alias target so input ordering does not waste context.
    signatures = [_duplicate_signature(chunk) for chunk in originals] if gate_open else []
    keepers: dict[str, dict[str, Any]] = {}
    protected_ids = {
        chunk["id"] for chunk in originals
        if not _explicitly_optional(chunk) or _id_is_referenced(main_prompt, chunk["id"])
    } if gate_open else set()
    removable_exclusions = exclusions - protected_ids if gate_open else set()
    for chunk, signature in zip(originals, signatures):
        if chunk["id"] in removable_exclusions:
            continue
        prior = keepers.get(signature)
        if prior is None or (prior["id"] not in protected_ids and chunk["id"] in protected_ids):
            keepers[signature] = chunk
    for index, chunk in enumerate(originals):
        chunk_id = chunk["id"]
        eligible = _explicitly_optional(chunk)
        reason = "essential_chunk_preserved" if chunk.get("required") is True else "optional_reduction_not_enabled"
        alias_of: str | None = None
        if eligible and not gate_open:
            reason = gate_reason
        elif eligible and _id_is_referenced(main_prompt, chunk_id):
            reason = "main_prompt_id_reference_preserved"
        elif chunk_id in removable_exclusions:
            reason = "declared_optional_exclusion_removed"
            excluded.append({"chunk_id": chunk_id, "reason": reason,
                "text_sha256": hashlib.sha256(chunk["text"].encode("utf-8")).hexdigest(),
                "metadata": {key: copy.deepcopy(value) for key, value in chunk.items() if key not in {"id", "text"}},
                "estimated_tokens": _estimate_tokens(chunk["text"])})
        elif eligible:
            duplicate = keepers[signatures[index]]
            if duplicate["id"] != chunk_id:
                alias_of = duplicate["id"]
                provenance = chunk.get("provenance")
                metadata = {
                    key: copy.deepcopy(value)
                    for key, value in chunk.items()
                    if key not in {"id", "text"}
                }
                removed.append({
                    "chunk_id": chunk_id,
                    "alias_of": alias_of,
                    "provenance": copy.deepcopy(provenance),
                    "metadata": metadata,
                    "reason": "exact_duplicate_optional_removed",
                    "estimated_tokens": _estimate_tokens(chunk["text"]),
                })
                reason = "exact_duplicate_optional_removed"
            else:
                reason = "unique_optional_preserved"

        if reason not in {"exact_duplicate_optional_removed", "declared_optional_exclusion_removed"}:
            kept.append(chunk)
        decision = {"chunk_id": chunk_id, "optional": eligible, "reason": reason}
        if alias_of is not None:
            decision["alias_of"] = alias_of
        decisions.append(decision)

    removed_token_estimate = sum(item["estimated_tokens"] for item in removed + excluded)
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": "aawf.optional_context_reduction",
        "status": "reduced" if removed or excluded else "unchanged",
        "main_prompt": main_prompt,
        "chunks": kept,
        "removed_aliases": removed,
        **({"removed_exclusions": excluded,
            "retained_exclusion_ids": [chunk["id"] for chunk in kept if chunk["id"] in exclusions]}
           if exclusions_requested else {}),
        "decisions": decisions,
        "evidence": {
            "method": "exact_duplicates_and_declared_optional_exclusions" if exclusions else "exact_text_duplicate_check",
            "token_estimate": {
                "method": "utf8_bytes_ceil_div_4_heuristic",
                "measured_by_provider_tokenizer": False,
                "estimated_input_tokens": input_token_estimate,
                "estimated_optional_tokens": optional_token_estimate,
                "estimated_removed_tokens": removed_token_estimate,
            },
            "gate": {"minimum_optional_tokens": minimum_optional_tokens, "reason": gate_reason},
            "raw_input_persisted": False,
        },
    }


def _validate_bool(value: Any, name: str) -> bool:
    if type(value) is not bool:
        raise ValueError(f"{name} must be a boolean")
    return value


def plan_review(
    task: str,
    complexity: str,
    requested: bool,
    student_mode: bool = False,
    *,
    account_type: str = "personal",
    tutor_mode: bool = False,
    attempt_count: int | None = None,
    full_answer_requested: bool = False,
    gave_up: bool = False,
) -> dict[str, Any]:
    """Compatibility plan for ordinary checks, not roles or teaching.

    Legacy profile/hint arguments remain validated for older adapters, but do
    not alter the answer or add stages, inference, or task-text processing.
    Prefer the Skill's own planning; this helper is never a mandatory call.
    """
    if not isinstance(task, str) or len(task) > 10_000:
        raise ValueError("task must be a string of at most 10000 characters")
    if not isinstance(complexity, str) or complexity not in {"simple", "moderate", "complex", "large"}:
        raise ValueError("complexity must be simple, moderate, complex, or large")
    requested = _validate_bool(requested, "requested")
    if not isinstance(account_type, str) or account_type not in {"personal", "student"}:
        raise ValueError("account_type must be personal or student")
    for name, value in (("student_mode", student_mode), ("tutor_mode", tutor_mode),
                        ("full_answer_requested", full_answer_requested), ("gave_up", gave_up)):
        _validate_bool(value, name)
    if attempt_count is not None and (type(attempt_count) is not int or not 0 <= attempt_count <= _MAX_REVIEW_ATTEMPTS):
        raise ValueError(f"attempt_count must be null or an integer from 0 through {_MAX_REVIEW_ATTEMPTS}")
    enabled = requested and complexity in {"complex", "large"}
    reason = ("review_not_requested" if not requested else
              "task_not_explicitly_large_or_complex" if not enabled else
              "explicit_complexity_and_review_request")
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": "aawf.review_plan",
        "review": {
            "enabled": enabled, "reason": reason,
            "execution": "ordinary_checks_in_current_host" if enabled else "disabled",
            "checks": ["Check the result against requirements, evidence and affected behavior."] if enabled else [],
            "roles": [], "independent_agents": False, "inference_executed": False,
        },
        # Disabled legacy fields preserve reader compatibility, never guidance.
        "tutor": {"enabled": False, "available": False, "stage": "retired",
                  "instruction": None, "reason": "retired"},
    }


def capability_card(adapter_capabilities: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Report explicit adapter capability declarations; omitted values stay unknown."""
    if adapter_capabilities is None:
        adapter_capabilities = {}
    if not isinstance(adapter_capabilities, Mapping):
        raise ValueError("adapter_capabilities must be an object")
    unknown = set(adapter_capabilities) - set(_CAPABILITY_NAMES)
    if unknown:
        raise ValueError(f"unknown capability name(s): {', '.join(sorted(map(str, unknown)))}")
    statuses = {name: "unknown" for name in _CAPABILITY_NAMES}
    sources = {name: "not_supplied" for name in _CAPABILITY_NAMES}
    for name, status in adapter_capabilities.items():
        if not isinstance(status, str) or status not in _CAPABILITY_STATUSES:
            raise ValueError(f"{name} must be supported, unsupported, or unknown")
        statuses[name] = status
        sources[name] = "adapter_explicit_declaration"
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": "aawf.capability_card",
        "capabilities": statuses,
        "basis": sources,
        "ping_is_sufficient_evidence": False,
    }


_METRIC_SCHEMA_PROPERTIES = {
    "tokens": {"type": ["integer", "null"], "minimum": 0, "maximum": _MAX_TOKEN_COUNT},
    "latency_ms": {"type": ["number", "null"], "minimum": 0, "maximum": _MAX_METRIC_VALUE},
    "cost_usd": {"type": ["number", "null"], "minimum": 0, "maximum": _MAX_METRIC_VALUE},
    "energy_wh": {"type": ["number", "null"], "minimum": 0, "maximum": _MAX_METRIC_VALUE},
    "water_ml": {"type": ["number", "null"], "minimum": 0, "maximum": _MAX_METRIC_VALUE},
}
_IDENTIFIER_SCHEMA_PROPERTIES = {name: {"type": ["string", "null"], "maxLength": _MAX_ID_LENGTH} for name in _IDENTIFIER_KEYS}
_ARM_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "identifiers": {"type": "object", "properties": _IDENTIFIER_SCHEMA_PROPERTIES, "additionalProperties": False},
        "metrics": {"type": "object", "properties": _METRIC_SCHEMA_PROPERTIES, "additionalProperties": False},
    },
    "additionalProperties": False,
}

TOOL_DEFINITIONS = [
    {
        "name": "aawf.build_impact_receipt",
        "description": "Build a JSON evidence receipt from explicitly matched observations; unknowns stay unknown and no causal or overall sustainability verdict is inferred.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "baseline": _ARM_INPUT_SCHEMA,
                "candidate": _ARM_INPUT_SCHEMA,
                "overhead": {"type": "object", "properties": _METRIC_SCHEMA_PROPERTIES, "additionalProperties": False},
                "quality": {
                    "type": "object",
                    "properties": {
                        arm: {
                            "type": "object",
                            "properties": {
                                "score": {"type": ["number", "null"], "minimum": 0, "maximum": 100},
                                "accepted": {"type": ["boolean", "null"]},
                                "source": {"enum": ["human_reviewed", "assistant_reported", "unknown"]},
                            },
                            "additionalProperties": False,
                        }
                        for arm in ("baseline", "candidate")
                    },
                    "additionalProperties": False,
                },
            },
            "required": ["baseline", "candidate"],
            "additionalProperties": False,
        },
    },
    {
        "name": "aawf.reduce_optional_context",
        "description": "Preserve protected context; remove optional exact duplicates or declared exclude_ids after the deterministic size gate. Caller declarations do not verify irrelevance or net savings.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "main_prompt": {"type": "string", "maxLength": _MAX_TEXT_LENGTH},
                "chunks": {
                    "type": "array",
                    "maxItems": _MAX_CHUNKS,
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string", "minLength": 1, "maxLength": _MAX_ID_LENGTH},
                            "text": {"type": "string", "maxLength": _MAX_TEXT_LENGTH},
                            "optional": {"type": "boolean"},
                            "required": {"type": "boolean"},
                            "provenance": {},
                        },
                        "required": ["id", "text"],
                    },
                },
                "minimum_optional_tokens": {"type": "integer", "minimum": 0, "maximum": _MAX_CONTEXT_GATE_TOKENS},
                "exclude_ids": {"type": "array", "maxItems": _MAX_CHUNKS, "uniqueItems": True, "items": {"type": "string", "minLength": 1, "maxLength": _MAX_ID_LENGTH}},
            },
            "required": ["main_prompt", "chunks"],
            "additionalProperties": False,
        },
    },
    {
        "name": "aawf.plan_review",
        "description": "Compatibility helper for requested ordinary checks in the current host. Prefer Skill planning; no roles, teaching stages or inference. Legacy hint fields have no effect.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "maxLength": 10_000},
                "complexity": {"enum": ["simple", "moderate", "complex", "large"]},
                "requested": {"type": "boolean"},
                "student_mode": {"type": "boolean"},
                "tutor_mode": {"type": "boolean"},
                "attempt_count": {"type": ["integer", "null"], "minimum": 0, "maximum": _MAX_REVIEW_ATTEMPTS},
                "full_answer_requested": {"type": "boolean"},
                "gave_up": {"type": "boolean"},
            },
            "required": ["task", "complexity", "requested"],
            "additionalProperties": False,
        },
    },
    {
        "name": "aawf.capability_card",
        "description": "Build a conservative card from explicit adapter declarations; all omitted host and consumer capabilities remain unknown, and a ping alone proves no behavior.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "adapter_capabilities": {
                    "type": "object",
                    "properties": {name: {"enum": ["supported", "unsupported", "unknown"]} for name in _CAPABILITY_NAMES},
                    "additionalProperties": False,
                }
            },
            "additionalProperties": False,
        },
    },
]


def tool_definitions() -> list[dict[str, Any]]:
    """Return a copy of compact MCP-style definitions, not an MCP runtime."""
    return copy.deepcopy(TOOL_DEFINITIONS)
