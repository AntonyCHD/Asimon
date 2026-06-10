from __future__ import annotations

from typing import Any

from asimon.dispatcher.output_parser import extract_json_object

OODA_PHASES = {"observe", "orient", "decide", "act", "reflect"}


def parse_json_output(stdout: str) -> dict[str, Any]:
    return extract_json_object(stdout)


def _unwrap_wrapped_payload(payload: dict[str, Any]) -> tuple[bool | None, dict[str, Any] | None]:
    accepted = payload.get("accepted")
    if accepted is False:
        return False, None
    if accepted is True:
        data = payload.get("data")
        if not isinstance(data, dict):
            raise ValueError("data must be an object")
        return True, data
    return None, None


def _is_dict(value: Any) -> bool:
    return isinstance(value, dict)


def _looks_like_reason_data(payload: dict[str, Any]) -> bool:
    if not isinstance(payload, dict):
        return False
    keys = set(payload)
    if not keys:
        return True
    if keys == {"data"}:
        return isinstance(payload["data"], dict)
    if keys == {"complete"}:
        complete = payload["complete"]
        return isinstance(complete, dict) and "from" in complete and "description" in complete
    if keys == {"intents"}:
        return isinstance(payload["intents"], list)
    if keys == {"intent"}:
        intent = payload["intent"]
        return isinstance(intent, dict) and "from" in intent and "description" in intent
    return False


def _looks_like_bootstrap_execute_data(payload: dict[str, Any]) -> bool:
    if not isinstance(payload, dict):
        return False
    keys = set(payload)
    if keys not in ({"fact"}, {"fact", "complete"}):
        return False
    if not _is_dict(payload.get("fact")):
        return False
    if "complete" in payload and not _is_dict(payload.get("complete")):
        return False
    return True


def _looks_like_bootstrap_conclude_data(payload: dict[str, Any]) -> bool:
    if not isinstance(payload, dict):
        return False
    keys = set(payload)
    if keys not in ({"fact"}, {"fact", "complete"}):
        return False
    return _is_dict(payload.get("fact"))


def _looks_like_explore_data(payload: dict[str, Any]) -> bool:
    return isinstance(payload, dict) and set(payload).issubset({"description", "ooda"}) and "description" in payload


def _validate_completion_writeup(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("complete.description is required")
    text = value.strip()
    if not text.startswith("## Writeup"):
        raise ValueError("complete.description must be a Chinese Markdown writeup starting with ## Writeup")
    if "flag" not in text.lower():
        raise ValueError("complete.description must include the confirmed flag")
    return text


def _validate_ooda_metadata(payload: dict[str, Any], *, default_phase: str) -> dict[str, Any]:
    ooda = payload.get("ooda")
    if ooda is None:
        return {"ooda_phase": default_phase, "ooda_cycle": None}
    if not isinstance(ooda, dict):
        raise ValueError("ooda must be an object")
    phase = ooda.get("phase") or default_phase
    if phase not in OODA_PHASES:
        raise ValueError("ooda.phase must be observe, orient, decide, act, or reflect")
    cycle = ooda.get("cycle")
    if cycle is not None:
        if not isinstance(cycle, int) or cycle < 1:
            raise ValueError("ooda.cycle must be a positive integer")
    for key in ("observe", "orient", "decide", "act", "reflect"):
        value = ooda.get(key)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError(f"ooda.{key} must be a non-empty string when provided")
    return {"ooda_phase": phase, "ooda_cycle": cycle}


def validate_reason_payload(
    payload: dict[str, Any], open_intents_empty: bool, max_intents: int,
) -> tuple[str, dict[str, Any] | list[dict[str, Any]] | None]:
    accepted, data = _unwrap_wrapped_payload(payload)
    if accepted is False:
        return "rejected", None
    if accepted is None:
        if not _looks_like_reason_data(payload):
            raise ValueError("accepted must be true or false")
        data = payload.get("data") if set(payload) == {"data"} else payload
    if not isinstance(data, dict):
        raise ValueError("accepted must be true or false")
    complete = data.get("complete")
    intents = data.get("intents")
    # backward compat: accept singular "intent" key from LLMs
    if intents is None:
        singular = data.get("intent")
        if isinstance(singular, dict):
            intents = [singular]
    if complete is not None:
        if intents is not None:
            raise ValueError("complete and intents cannot coexist")
        if not isinstance(complete, dict) or "from" not in complete or "description" not in complete:
            raise ValueError("invalid complete payload")
        complete["description"] = _validate_completion_writeup(complete.get("description"))
        complete.update(_validate_ooda_metadata(complete, default_phase="reflect"))
        return "complete", complete
    if intents is not None:
        if not isinstance(intents, list):
            raise ValueError("intents must be an array")
        for i, intent in enumerate(intents):
            if not isinstance(intent, dict) or "from" not in intent or "description" not in intent:
                raise ValueError(f"invalid intent at index {i}")
            intent.update(_validate_ooda_metadata(intent, default_phase="decide"))
        if not intents and open_intents_empty:
            raise ValueError("intents must not be empty when open_intents is empty")
        intents = intents[:max_intents]
        if not intents:
            return "noop", None
        return "intents", intents
    if open_intents_empty:
        raise ValueError("intents is required when open_intents is empty")
    return "noop", None


def validate_bootstrap_execute_payload(payload: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    accepted, data = _unwrap_wrapped_payload(payload)
    if accepted is False:
        return "rejected", None
    if accepted is None:
        if not _looks_like_bootstrap_execute_data(payload):
            raise ValueError("accepted must be true or false")
        data = payload
    if not isinstance(data, dict):
        raise ValueError("accepted must be true or false")

    fact = data.get("fact")
    if not isinstance(fact, dict):
        raise ValueError("fact is required")
    fact_description = fact.get("description")
    if not isinstance(fact_description, str) or not fact_description.strip():
        raise ValueError("fact.description is required")

    result = {"fact_description": fact_description.strip()}
    result.update(_validate_ooda_metadata(fact, default_phase="reflect"))
    complete = data.get("complete")
    if complete is None:
        return "fact", result
    if not isinstance(complete, dict):
        raise ValueError("complete must be an object")
    result["complete_description"] = _validate_completion_writeup(complete.get("description"))
    result["complete_ooda_phase"] = _validate_ooda_metadata(complete, default_phase="reflect")["ooda_phase"]
    result["complete_ooda_cycle"] = _validate_ooda_metadata(complete, default_phase="reflect")["ooda_cycle"]
    return "complete", result


def validate_bootstrap_conclude_payload(payload: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    accepted, data = _unwrap_wrapped_payload(payload)
    if accepted is False:
        return "rejected", None
    if accepted is None:
        if not _looks_like_bootstrap_conclude_data(payload):
            raise ValueError("accepted must be true or false")
        data = payload
    if not isinstance(data, dict):
        raise ValueError("accepted must be true or false")
    extra_keys = set(data) - {"fact", "complete"}
    if extra_keys:
        raise ValueError("unexpected keys in conclude payload")
    fact = data.get("fact")
    if not isinstance(fact, dict):
        raise ValueError("fact is required")
    fact_description = fact.get("description")
    if not isinstance(fact_description, str) or not fact_description.strip():
        raise ValueError("fact.description is required")
    data = {"description": fact_description.strip()}
    data.update(_validate_ooda_metadata(fact, default_phase="reflect"))
    return "fact", data


def validate_explore_payload(payload: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    accepted, data = _unwrap_wrapped_payload(payload)
    if accepted is False:
        return "rejected", None
    if accepted is None:
        if not _looks_like_explore_data(payload):
            raise ValueError("accepted must be true or false")
        data = payload
    if not isinstance(data, dict):
        raise ValueError("accepted must be true or false")
    description = data.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("description is required")
    result = {"description": description.strip()}
    result.update(_validate_ooda_metadata(data, default_phase="reflect"))
    return "fact", result
