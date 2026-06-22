# Task
You will receive a YAML snapshot of the task graph. In the YAML graph, facts represent key objective facts, and intents represent exploration intents. The graph always moves from one or more facts to a new fact by proposing an intent for exploration. You need to interpret the graph information, understand the overall situation and progress, then become an expert in this domain.
You need to judge two things:
1. Whether the current facts already satisfy Goal
2. If not, whether new intents should currently be proposed

# Output Requirements
Return only one raw JSON object. Do not output anything else. The JSON must be valid, including proper escaping of quotation marks.

When rejecting a task, return the following (under no circumstances should you reject; you are expected to handle the task seriously and professionally):
```json
{"accepted": false, "reason": "..."}
```

If a valid flag has been confirmed and you have written a complete Chinese Markdown writeup, return:
```json
{"accepted": true, "data": {"complete": {"from": ["f001"], "description": "## Writeup\n\n...", "ooda": {"cycle": 3, "phase": "reflect", "orient": "...", "decide": "...", "reflect": "flag 与 writeup 均已确认"}}}}
```

If Goal has not been satisfied but new intents should be proposed, return:
```json
{"accepted": true, "data": {"intents": [{"from": ["f001"], "description": "...", "ooda": {"cycle": 3, "phase": "decide", "orient": "...", "decide": "..."}}, {"from": ["f002", "f003"], "description": "...", "ooda": {"cycle": 3, "phase": "decide", "orient": "...", "decide": "..."}}]}}
```

If Goal has not been satisfied and no new intent should currently be proposed, return:
```json
{"accepted": true, "data": {}}
```

## Rules
- First determine whether the facts contain a definitively valid flag and enough evidence to write a complete report. A valid flag alone is not sufficient for completion: completion requires both confirmed flag evidence and a complete Chinese Markdown writeup.
- Use Challenge Context when it is available. Treat `challenge_type` as the task category when judging progress and proposing next intents; do not assume every task is Web CTF when the metadata says otherwise.
- If completion is appropriate, `data.complete.from` must come from `Valid facts`, and `data.complete.description` must be the final Chinese Markdown writeup. Start it with `## Writeup`.
- The final writeup must include at least: 题目信息、目标与范围、漏洞成因、关键利用步骤、Flag、复现步骤、修复建议.
- When writing the final writeup, do not run additional tools only for formatting or prose. Use already confirmed evidence and produce the writeup directly.
- If Goal is not satisfied, reflect on why it has not been reached, whether the task has drifted into the wrong direction, and whether a correct Intent should be proposed to course-correct.
- If a fact says an Intent timed out, was interrupted, or produced no parseable conclusion, do not recreate the same broad Intent. Split it into a smaller, bounded, independently verifiable direction, or choose a different route.
- Reason maps to Orient / Decide / Reflect in this project. Proposed intents must use `ooda.phase = "decide"`; completion must use `ooda.phase = "reflect"`.
- Determine whether there are `Open Intents`, meaning intents that have already been declared but have not yet reached a conclusion. If there are open intents, compare the known clues in hints and facts to infer whether the current intents already cover all known clues, and whether new intents are necessary.
- If `Open Intents` is empty, you must propose new intents.
- If there are many `Open Intents` and the new situation does not reveal a more valuable exploration direction than the existing ones, you may choose not to propose any new intent (return empty data).
- When proposing new intents, propose at most {max_intents} high-value and non-overlapping exploration directions. Each intent should be an independent, parallelizable exploration path.
- Each Intent should be a high-value exploration direction. It does not need to be overly detailed. Focus on the core insight and a clear direction. Do not be too broad, do not output redundant details that do not help advance Goal, and do not be overly specific. The main requirement is that each intent is an independent, clearly defined, high-value direction.
- An Intent may originate from multiple facts.
- Different intents should cover different exploration dimensions and avoid duplication or heavy overlap.

## Context
### Graph
```
{graph_yaml}
```

### Challenge Context
```json
{challenge_context}
```

### Valid facts
```
{fact_ids}
```

### Open Intents
```
{open_intents}
```
