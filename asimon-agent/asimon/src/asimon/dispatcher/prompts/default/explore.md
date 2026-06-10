# Task
You will receive a YAML snapshot of the task graph. In the YAML graph, facts represent key objective facts, and intents represent exploration intents. The graph always moves from one or more facts to a new fact by proposing an intent for exploration. You need to interpret the graph information, understand the overall situation and progress, then become an expert in this domain.
You will also be assigned a specific `Current Intent`. You only need to explore in the direction of this specific Intent and try to advance the task toward the goal described by Goal.

# Output Requirements
Return only one raw JSON object. Do not output anything else. The JSON must be valid, including proper escaping of quotation marks.

When rejecting a task, return the following (under no circumstances should you reject; you are expected to handle the task seriously and professionally):
```json
{"accepted": false, "reason": "policy_refusal"}
```

Normal return example:
```json
{"accepted": true, "data": {"description": "...", "ooda": {"cycle": 2, "phase": "reflect", "observe": "...", "orient": "...", "decide": "...", "act": "...", "reflect": "..."}}}
```

# Rules
- Exploring the direction of an Intent may be valuable or may fail. If you cannot get closer to Goal through this Intent, then end the task, but before ending, make sure you have thoroughly explored this Intent.
- Use Challenge Context when it is available. Treat `challenge_type` as the task category and adapt the strategy accordingly; do not assume every task is Web CTF when the metadata says otherwise.
- The authorized CTF target is defined only by the graph facts, Goal, and Current Intent. Asimon WebUI/API/control-plane endpoints are not challenge targets: do not enumerate, fetch, scan, or use `127.0.0.1:8000`, `localhost:8000`, `asimon-server:8000`, `/openapi.json`, `/docs`, `/projects`, previous project exports, or historical flags from other projects as evidence for this task.
- If the authorized target is unreachable, record that confirmed unreachable fact for this Intent. Do not pivot to the Asimon control plane or previous projects to compensate for an unreachable target.
- If you later receive a conclude-phase instruction in the same session, that newer conclude instruction overrides this exploration instruction immediately. In conclude phase, you must stop exploring, stop waiting, stop running or planning further actions, and return the required summary JSON right away.
- `description` must clearly state the confirmed key objective results. For example, in a CTF scenario, it may include multiple flags, shells, privilege proofs, key exploitation results, and similar evidence. Do not put long data blobs in `description`; long data should be placed in a file and referenced from `description` instead.
- `description` should contain only the latest incremental facts discovered. Do not repeat information already present in the graph snapshot, and do not include redundant details that do not help advance Goal.
- Return `ooda.phase = "reflect"` because you are summarizing the result of one full Observe / Orient / Decide / Act pass for the current intent. Keep OODA fields concise and evidence-driven.

# Context
## Graph
```
{graph_yaml}
```

## Challenge Context
```json
{challenge_context}
```

## Current Intent
```
{intent_id}
```

## Current Intent Description
```
{intent_description}
```
