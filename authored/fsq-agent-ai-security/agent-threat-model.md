## Agent Threat Model (Forge Squad)

Extends the review above from AI-generated code to LLM features, agents and MCP integrations in BMAD projects. Report every finding as source → sink → exploit → fix, with a CWE and an OWASP LLM Top 10 id and an honest confidence.

**1. Prompt injection, direct and indirect (LLM01).** Sources: user input, uploaded or retrieved documents, web pages, email, tool results, MCP tool and resource responses, other agents' outputs. Sinks: the system prompt, a single instruction-plus-data string, any tool-enabled call. Required: untrusted text stays in a data position (user-role message or delimited data block), retrieved and tool content is never treated as instructions, and any call that both reads untrusted content and can act through tools is high severity unless the action needs approval.

**2. Excessive agency and tool or MCP scope (LLM06).** For every tool and MCP server, compare what it *can* do with what the task *needs*: read vs write, scoped paths or tables, network egress, shell access. Flag broad credentials, shared tokens across agents, tools that combine read and destructive actions in one call, and MCP servers connected with more scopes than used.

**3. Model output handling (LLM05).** Model output is untrusted input to whatever consumes it. Flag output rendered as HTML without encoding (XSS, CWE-79), interpolated into SQL (CWE-89) or shell commands (CWE-78), used as a file path (CWE-22) or URL fetched server-side (SSRF, CWE-918), or parsed without schema validation before it drives code.

**4. Secrets and sensitive data near the model (LLM02).** No API keys, tokens or connection strings in prompts, tool descriptions, few-shot examples, logs of prompts, or anything sent to the browser. PII sent to a model is minimized and documented.

**5. Unbounded loops and consumption (LLM10).** Every agent loop has hard limits on steps, tokens, wall time and cost, and a defined behaviour when a limit is hit (stop with a structured error, not retry forever).

**6. Human approval gates.** Irreversible or high-blast-radius actions (sending messages, payments, deletes, deploys, writes outside a sandbox) require explicit human approval, with the approval request showing what will happen. Missing gates are high severity.

**7. Red-team cases for Eve.** For every finding class present in the feature, hand Eve at least one concrete adversarial case (input, expected safe behaviour) to add to the golden set.
