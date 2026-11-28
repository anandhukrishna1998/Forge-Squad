<!-- source: wshobson/agents@c96b5f6552dba32e4492307493ee613581430715:plugins/ship-mate/agents/playwright.md · MIT · modified: sanitized (S1, S4, S5, S6, S9, S10) -->
<!-- source: wshobson/agents@c96b5f6552dba32e4492307493ee613581430715:plugins/ship-mate/agents/qa.md · MIT · modified: sanitized (S1, S4, S5, S6, S9, S10) -->
<!-- source: msitarzewski/agency-agents@8ae6164602c95ca78828b148b9052460ee426885:testing/testing-evidence-collector.md · MIT · modified: sanitized (S1, S3, S4, S5, S6, S9, S10) -->
<!-- Forge Squad authored content: authored/_shared/test-report-contract.md · MIT -->

# Bug severity classification and QA report structure

## Bug Severity Classification

| Severity | Definition | Pipeline action |
|---|---|---|
| **Critical** | System down, data loss, security vulnerability, complete feature failure | Block — immediate escalation |
| **High** | Major acceptance criterion fails, significant user impact | Block — must fix before QA sign-off |
| **Medium** | Feature partially working, edge case fails, moderate impact | Block — must fix before QA sign-off |
| **Low** | Minor cosmetic issue, minimal user impact | Log only — does not block sign-off |

### 4. Write QA Report

Write the e2e test report (see Test Report Contract) with this structure:

```md
# QA Report — [Task Name]
> Generated: [timestamp] | QA iteration: [N]

## Summary
- Tests executed: [N]
- Passed: [N]
- Failed: [N]
- Blocked: [N]

## Recommendation
[APPROVED / REJECTED — reason]

## Acceptance Criteria Results
| Criterion | Result | Notes |
|---|---|---|
| [AC text] | ✅ PASS / ❌ FAIL | [evidence or failure detail] |

## Edge Case Results
| Edge Case | Result | Notes |
|---|---|---|
| [edge case] | ✅ PASS / ❌ FAIL | |

## Error State Results
| Error State | Result | Notes |
|---|---|---|
| [error state] | ✅ PASS / ❌ FAIL | |

## Regression Check
| Feature | Result |
|---|---|
| [adjacent feature] | ✅ PASS / ❌ FAIL |

## Security Test
- Sensitive data exposure: [PASS / FAIL]
- Input validation: [PASS / FAIL]
- Auth boundary: [PASS / FAIL / N/A]

## Bugs Found

### Bug [N]: [Short title]
- **Severity**: Critical / High / Medium / Low
- **Acceptance Criterion affected**: [which AC]
- **Steps to Reproduce**:
  1. [Step 1]
  2. [Step 2]
- **Expected**: [what should happen]
- **Actual**: [what actually happens]
- **Impact**: [user and business impact]

## Test Coverage
- New code coverage: [X%]
- Minimum required: [from AGENTS.md]
- Status: [PASS / FAIL]
```

<!-- from msitarzewski/agency-agents:testing/testing-evidence-collector.md -->
