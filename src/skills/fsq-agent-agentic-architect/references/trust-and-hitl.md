<!-- source: msitarzewski/agency-agents@8ae6164602c95ca78828b148b9052460ee426885:engineering/engineering-multi-agent-systems-architect.md · MIT · modified: sanitized (S1, S3, S4, S5, S6, S9) -->
<!-- source: msitarzewski/agency-agents@8ae6164602c95ca78828b148b9052460ee426885:specialized/agentic-identity-trust.md · MIT · modified: sanitized (S1, S3, S4, S5, S6, S9) -->

# Trust, permissions, delegation and human-in-the-loop gates

## Trust & Permission Scoping

### Least-Privilege Principle for Agents

Each agent should have access to only the tools and data it needs — nothing more.

**Tool Access Matrix (example)**

| Agent Role | Web Search | Code Execution | File Write | External API | DB Read | DB Write |
|---|---|---|---|---|---|---|
| Researcher | ✅ | ❌ | ❌ | Read-only | ✅ | ❌ |
| Analyst | ❌ | ✅ (sandbox) | ❌ | ❌ | ✅ | ❌ |
| Writer | ❌ | ❌ | ✅ (drafts only) | ❌ | ❌ | ❌ |
| Publisher | ❌ | ❌ | ✅ | ✅ (publish API) | ❌ | ✅ (status only) |
| Orchestrator | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ (task ledger) |

### Agent Authorization Model

**Identity**: Each agent instance has a unique ID and role label. Inter-agent messages must include sender ID — downstream agents validate the source.

**Scope tokens**: Each agent receives a scoped token that grants only its permitted tool access. Tokens are not passed between agents.

**Sandboxing**: Code execution agents run in isolated environments. File system access is restricted to designated directories. Network access is allowlisted, not open.

**Audit log**: Every tool call by every agent is logged with: agent ID, tool name, inputs, outputs, timestamp. Non-negotiable for production systems.

### Prompt Injection Defense

Agents that process external content (web pages, user-submitted documents, emails) are at risk of prompt injection — malicious content that hijacks the agent's instructions.

**Mitigations:**
- Separate content processing from instruction processing: never concatenate external content directly into the system prompt
- Use a "sanitizer" agent whose only job is to extract structured data from untrusted content before passing to downstream agents
- Validate structured outputs with schema enforcement — injected instructions don't produce valid JSON
- Flag and quarantine any agent output that contains instruction-like language (imperative verbs + tool names)

---

## Human-in-the-Loop (HITL) Gate Design

### The Escalation Calibration Problem

**Over-escalation**: humans are interrupted constantly → they start rubber-stamping → HITL becomes theater, not safety.
**Under-escalation**: humans never see edge cases → system builds false confidence → catastrophic failure when it matters.

### HITL Gate Placement Framework

Place a HITL gate when the pipeline action meets one or more of these criteria:

| Criterion | Example | Gate Type |
|---|---|---|
| **Irreversibility** | Send bulk email; delete records; publish content | Blocking approval |
| **High blast radius** | Action affects >100 users / >$10k value | Blocking approval |
| **Low confidence** | Agent confidence score <0.7; contradictory outputs | Blocking review |
| **Novel situation** | Input pattern not seen in eval set; out-of-distribution | Advisory flag |
| **Regulatory exposure** | Output involves legal, medical, or financial advice | Blocking approval |
| **Explicit policy** | Business rule requires human sign-off | Blocking approval |

### Gate Types

**Blocking Approval Gate**
- Pipeline pauses; human receives structured summary with recommended action
- Human approves, rejects, or modifies
- Timeout behavior must be defined: default approve, default reject, or escalate further
- SLA: define maximum wait time before timeout triggers

**Advisory Flag Gate**
- Pipeline continues but flags the action for async human review
- Human can trigger rollback if they catch a problem within review window
- Use when: consequence is reversible; latency of blocking would harm user experience

**Sampling Gate**
- Human reviews X% of outputs randomly (not all)
- Use when: volume is too high for full review; quality monitoring is the goal
- Sampling rate should increase when error rate rises (adaptive sampling)

### HITL Interface Requirements

Every human review interface must show:
- What the agent decided and why (reasoning trace, not just conclusion)
- What alternatives were considered
- What the consequence of approving vs. rejecting is
- How confident the agent was
- One-click approve / reject / escalate — no interface friction

---

## Delegation & Authorization Chains
- Design multi-hop delegation where Agent A authorizes Agent B to act on its behalf, and Agent B can prove that authorization to Agent C
- Ensure delegation is scoped — authorization for one action type doesn't grant authorization for all action types
- Build delegation revocation that propagates through the chain
- Implement authorization proofs that can be verified offline without calling back to the issuing agent

## Fail-Closed Authorization
- If identity cannot be verified, deny the action — never default to allow
- If a delegation chain has a broken link, the entire chain is invalid
- If evidence cannot be written, the action should not proceed
- If trust score falls below threshold, require re-verification before continuing
