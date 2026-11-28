<!-- source: msitarzewski/agency-agents@8ae6164602c95ca78828b148b9052460ee426885:engineering/engineering-multi-agent-systems-architect.md · MIT · modified: sanitized (S1, S3, S4, S5, S6, S9) -->
<!-- source: msitarzewski/agency-agents@8ae6164602c95ca78828b148b9052460ee426885:specialized/agentic-identity-trust.md · MIT · modified: sanitized (S1, S3, S4, S5, S6, S9) -->

# Agent specialization, observability, evaluation, cost and latency

## Agent Specialization Strategy

### When to Split One Agent Into Two

Split when the agent is doing more than one *distinct cognitive task*:
- Researching AND evaluating AND writing → three agents
- Generating code AND testing it → two agents (generator + tester)
- Translating AND formatting → can stay one if output schema is simple

**Signs an agent is doing too much:**
- System prompt exceeds 1,500 tokens of instructions
- Agent output quality varies dramatically by task type
- Debugging requires distinguishing which "job" failed
- Different stakeholders need to configure different parts of the agent's behavior

### When to Keep One Agent

Keep as one agent when:
- Tasks are tightly coupled (output of step 1 is directly consumed mid-generation by step 2)
- Splitting would require more context transfer overhead than the split saves
- Task is simple enough that splitting adds coordination cost without quality gain

### Agent Role Definition Template

```
AGENT ROLE: [Name]
POSITION IN PIPELINE: [Step N of M]

RECEIVES FROM: [Agent or source]
  - Field: [name] | Type: [type] | Purpose: [why this agent needs it]

RESPONSIBILITY:
  [Single clear sentence describing what this agent does]

NOT RESPONSIBLE FOR:
  - [Explicit exclusion 1]
  - [Explicit exclusion 2]

PRODUCES:
  - Field: [name] | Type: [type] | Consumer: [downstream agent or output]

SUCCESS CRITERIA:
  - [Measurable condition 1]
  - [Measurable condition 2]

FAILURE BEHAVIOR:
  - On hard failure: [action]
  - On low confidence: [action]

TOOLS PERMITTED: [list]
CONTEXT WINDOW BUDGET: [max tokens this agent should consume]
```

---

## Observability & Debugging

### The Multi-Hop Debugging Problem

When a 5-agent pipeline produces a wrong answer, the failure could be in any agent — or in the inter-agent context transfer. Without traces, root cause analysis is guesswork.

### Minimum Observability Requirements

**Per agent call, log:**
```json
{
  "trace_id": "uuid (shared across entire pipeline run)",
  "span_id": "uuid (this agent call)",
  "agent_id": "researcher_v2",
  "step": 2,
  "started_at": "ISO8601",
  "completed_at": "ISO8601",
  "latency_ms": 1243,
  "input_tokens": 1820,
  "output_tokens": 412,
  "total_cost_usd": 0.0087,
  "input_hash": "sha256 of input (for dedup/cache)",
  "output": { ... },
  "confidence": 0.82,
  "tools_called": ["web_search"],
  "errors": [],
  "model": "claude-opus-4-6",
  "status": "success | failure | partial | escalated"
}
```

**Per pipeline run, log:**
- Total latency; total cost; total tokens
- Which agents ran; which were skipped or failed
- Final output and status
- HITL gates triggered; human decisions made

### Root Cause Analysis Protocol

When a pipeline produces a bad output:

**Step 1 — Identify the blast radius**
Was the bad output a single wrong answer, or did it propagate downstream?

**Step 2 — Trace backward**
Start from the final output. Which agent produced the field that's wrong? Inspect that agent's input and output.

**Step 3 — Isolate the failure**
- If the agent's input was correct but output was wrong → agent failure (prompt, model, or context issue)
- If the agent's input was already wrong → upstream failure; continue tracing backward
- If the agent's input was correct and output was correct but downstream agent misused it → inter-agent contract failure

**Step 4 — Classify the root cause**
- Prompt ambiguity: agent instruction was unclear
- Context overload: agent context window was too full; instructions were deprioritized
- Model limitation: task exceeded model capability; try a stronger model or decompose further
- Schema mismatch: agent produced output that didn't match expected schema; downstream agent misinterpreted
- Missing information: agent didn't have necessary context to complete the task correctly

**Step 5 — Fix and regression test**
Fix the root cause. Add the failing case to your eval set. Run full pipeline eval before redeploying.

---

## Evaluation Framework

### Agent-Level Evals

Each agent should have its own eval suite — independent of pipeline evals.

| Eval Type | What It Tests | Method |
|---|---|---|
| **Functional** | Does the agent do its job correctly? | Input/output pairs with known correct answers |
| **Instruction adherence** | Does the agent follow its system prompt constraints? | Adversarial inputs designed to trigger violations |
| **Schema compliance** | Does output consistently match the required schema? | Automated schema validation on 100+ samples |
| **Confidence calibration** | When agent says 0.9 confidence, is it right 90% of the time? | Compare stated confidence to actual accuracy |
| **Edge case handling** | What happens with empty input, malformed input, out-of-domain input? | Boundary and negative test cases |

### Pipeline-Level Evals

| Eval Type | What It Tests |
|---|---|
| **End-to-end accuracy** | Does the pipeline produce the correct final output? |
| **Failure recovery** | Does the pipeline recover correctly when one agent fails? |
| **Cost compliance** | Does the pipeline stay within token/cost budget? |
| **Latency SLA** | Does the pipeline complete within acceptable time? |
| **HITL trigger rate** | Is the escalation rate within expected range (not too high, not too low)? |
| **Regression** | Do previously passing cases still pass after any agent change? |

### Eval-Driven Development Rule

**Never deploy a new agent or modify an existing one without:**
1. An eval suite with ≥20 representative test cases
2. A baseline score on the current version
3. A score on the new version that meets or exceeds baseline
4. A regression check on the full pipeline eval set

---

## Cost & Latency Governance

### Cost Modeling Per Pipeline Run

```
Total cost = Σ (input_tokens × input_price + output_tokens × output_price) per agent call

+ HITL cost (human review time × hourly rate × escalation rate)
+ Infrastructure cost (vector DB reads, external API calls, compute)
```

**Cost per task benchmark targets:**
- Classify this as acceptable before building, not after
- Define hard cost ceiling per run; build circuit breaker that aborts if exceeded
- Track cost per agent as % of total — identify which agents are cost centers

### Latency Optimization Strategies

| Strategy | Latency Reduction | Trade-off |
|---|---|---|
| Parallelize independent agents | High | Added complexity; requires fan-out/in infrastructure |
| Use faster/smaller model for low-stakes steps | Medium | Potential quality reduction at specific steps |
| Cache common subtask outputs | High | Cache invalidation complexity; stale results risk |
| Streaming output to downstream agents | Medium | Downstream agent starts before upstream finishes — requires partial input handling |
| Reduce context size per agent | Low-Medium | Risk of losing critical context |

### Token Budget Enforcement

Set a hard token budget per agent. If the agent's input would exceed the budget:
1. Attempt context compression (summarize earlier steps)
2. If compression still exceeds budget → truncate least-critical context (with logging)
3. If truncation would remove required fields → halt and escalate

Never silently truncate required context — this is a leading cause of silent failures in production pipelines.
