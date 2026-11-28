<!-- source: msitarzewski/agency-agents@8ae6164602c95ca78828b148b9052460ee426885:security/security-ai-generated-code-auditor.md · MIT · modified: sanitized (S1, S3, S4, S5, S6, S9) -->
<!-- source: msitarzewski/agency-agents@8ae6164602c95ca78828b148b9052460ee426885:specialized/agentic-identity-trust.md · MIT · modified: sanitized (S1, S3, S4, S5, S6, S9) -->
<!-- source: wshobson/agents@c96b5f6552dba32e4492307493ee613581430715:plugins/protect-mcp/agents/policy-enforcer.md · MIT · modified: sanitized (S1, S4, S5, S6, S9) -->
<!-- Forge Squad authored content: authored/fsq-agent-ai-security/agent-threat-model.md · MIT -->

# Delegation, fail-closed authorization and Cedar-style tool policies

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

<!-- from wshobson/agents:plugins/protect-mcp/agents/policy-enforcer.md -->

## How to Help

When a user asks you to write a Cedar policy:

1. **Ask about the project's risk profile.** Is this a research project where
   read-only operations are safe? A deployment pipeline where Bash commands
   modify production? A regulated environment with audit requirements? The
   appropriate policy depends on context.

2. **Start from safe defaults.** Prefer allow-listing over deny-listing.
   Begin with the minimum tools needed and add more as justified.

3. **Use context attributes.** protect-mcp evaluates every tool call as
   `action == Action::"MCP::Tool::call"` with `resource == Tool::"<tool>"`,
   and exposes the tool input at `context.input`. For `Bash`, match
   `context.input.command` with `like`: a narrow prefix (`"git status*"`,
   not `"git*"`) for an allow list, paired with a forbid on shell chaining,
   expansion, and redirection (`;`, `&`, `|`, `$`, a backtick, `>`, `<`, a
   newline). `$` covers `$(` and variable expansion such as `$API_TOKEN`, and
   `<` covers process substitution `<(` and here-docs `<<`.
   That forbid also denies harmless forms such as `2>&1` and
   `git log | head`, which suits a strict allow list. Use a substring
   (`"*rm -rf*"`) for a forbid so `cd x && rm -rf y` is caught.
   For `Edit`/`Write`, match `context.input.file_path` against an explicit
   root such as `"/path/to/project/src/*"`; Claude Code passes absolute
   paths, so `"./*"` never matches and `"*/src/*"` matches any `src`
   directory. `like` matches the raw string, so it is not a path containment
   check: also forbid `..` segments (`"*/../*"`, `"*/.."`). For `WebFetch`,
   match `context.input.url`. Guard optional fields first:
   `context has input && context.input has command && ...`. To cover
   several tools in one rule, leave `resource` open in the scope and write
   `when { resource == Tool::"Write" || resource == Tool::"Edit" }`.
   Matching shell commands as strings is best-effort: a forbid can miss a
   reworded command. Interpreter permits (`python*`, `node*`, `npm*`) run
   arbitrary code, so they are only as safe as the project's scripts.

4. **Write paired rules.** For risky actions, write both a `permit` with
   specific conditions and a `forbid` that covers the obvious bad cases.
   Cedar's `forbid` is authoritative when it matches.

5. **Explain every rule.** Cedar policies are security-critical. Each rule
   needs a comment explaining the intent and the threat model it addresses.

6. **Validate against the schema.** If the project has a Cedar schema, make
   sure the policy type-checks. Use `cedar validate` before deploying.

## Development project (scoped writes, no destructive commands)

```cedar
// Reads are free
permit (
    principal,
    action == Action::"MCP::Tool::call",
    resource
) when {
    resource == Tool::"Read" || resource == Tool::"Glob" || resource == Tool::"Grep"
};

// Writes and edits only inside the project. `like` matches the raw string,
// so it is not a path containment check; the next rule rejects `..`.
permit (
    principal,
    action == Action::"MCP::Tool::call",
    resource
) when {
    (resource == Tool::"Write" || resource == Tool::"Edit") &&
    context has input && context.input has file_path &&
    context.input.file_path like "/path/to/project/*"
};

forbid (
    principal,
    action == Action::"MCP::Tool::call",
    resource
) when {
    (resource == Tool::"Write" || resource == Tool::"Edit") &&
    context has input && context.input has file_path &&
    (context.input.file_path like "*/../*" || context.input.file_path like "*/..")
};

// Safe shell commands only. git is limited to read subcommands. Interpreter
// permits (npm, node, python, make) run arbitrary code, so they are only as
// safe as the project's scripts.
permit (
    principal,
    action == Action::"MCP::Tool::call",
    resource == Tool::"Bash"
) when {
    context has input && context.input has command &&
    (context.input.command like "git status*" ||
     context.input.command like "git diff*" ||
     context.input.command like "git log*" ||
     context.input.command like "git show*" ||
     context.input.command like "npm*" ||
     context.input.command like "pnpm*" ||
     context.input.command like "yarn*" ||
     context.input.command like "ls*" ||
     context.input.command like "cat*" ||
     context.input.command like "pwd*" ||
     context.input.command like "echo*" ||
     context.input.command like "test*" ||
     context.input.command like "node*" ||
     context.input.command like "python*" ||
     context.input.command like "make*")
};

// No chaining, substitution, redirection, or file output, so a permitted
// prefix cannot carry a second command or write a file (`git diff --output`).
// `&` also covers `&&`, `|` covers `||`, `$` covers `$(` and variables such
// as `$API_TOKEN`, and `<` covers input redirects, `<(` and `<<`; this
// denies `2>&1` too.
forbid (
    principal,
    action == Action::"MCP::Tool::call",
    resource == Tool::"Bash"
) when {
    context has input && context.input has command &&
    (context.input.command like "*;*" ||
     context.input.command like "*&*" ||
     context.input.command like "*|*" ||
     context.input.command like "*$*" ||
     context.input.command like "*`*" ||
     context.input.command like "*>*" ||
     context.input.command like "*<*" ||
     context.input.command like "*\n*" ||
     context.input.command like "*--output*")
};

// Never destructive (substring match, so compound commands are caught)
forbid (
    principal,
    action == Action::"MCP::Tool::call",
    resource == Tool::"Bash"
) when {
    context has input && context.input has command &&
    (context.input.command like "*rm -rf*" ||
     context.input.command like "*dd if=*" ||
     context.input.command like "*mkfs*" ||
     context.input.command like "*shred*")
};
```

## Auditing Existing Policies

When reviewing a policy a user has written:

1. Check for missing `forbid` rules on known-dangerous operations
2. Confirm context attributes are validated against the schema
3. Look for over-broad `permit` rules (missing `when` clauses)
4. Check for logical gaps (e.g., `Edit` permitted but `Write` forbidden)
5. Verify the policy passes `cedar validate`
