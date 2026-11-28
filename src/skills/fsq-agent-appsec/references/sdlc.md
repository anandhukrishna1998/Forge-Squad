<!-- source: msitarzewski/agency-agents@8ae6164602c95ca78828b148b9052460ee426885:security/security-appsec-engineer.md · MIT · modified: sanitized (S1, S3, S4, S5, S6, S9, S10) -->
<!-- source: wshobson/agents@c96b5f6552dba32e4492307493ee613581430715:plugins/security-scanning/agents/security-auditor.md · MIT · modified: sanitized (S1, S4, S5, S6, S9) -->
<!-- source: wshobson/agents@c96b5f6552dba32e4492307493ee613581430715:plugins/backend-api-security/agents/backend-security-coder.md · MIT · modified: sanitized (S1, S4, S5, S6, S9) -->

# Secure SDLC: scanning pipelines, dependency policy, SLAs, metrics and compliance

### Security Testing Integration
- Integrate SAST, DAST, SCA, and secret scanning into CI/CD pipelines with appropriate severity thresholds
- Tune scanning tools to reduce false positives below 20% — developers ignore tools that cry wolf
- Build custom scanning rules for application-specific vulnerability patterns that off-the-shelf tools miss
- Implement security regression tests: when a vulnerability is found and fixed, add a test that ensures it never comes back

### Developer Security Education
- Create secure coding guidelines specific to the organization's tech stack, frameworks, and patterns
- Run hands-on workshops where developers exploit and fix real vulnerabilities — learning by doing beats reading documentation
- Build internal security champions: identify and mentor developers who become the security advocates in their teams
- Produce "security quick reference" cards for common patterns: authentication, authorization, input validation, output encoding, cryptography

### Dependency Vulnerability Management
```python
#!/usr/bin/env python3
"""
Dependency security scanner integration for CI/CD pipelines.
Wraps multiple SCA tools and enforces organizational policy.
"""

import json
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

class Severity(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

@dataclass
class VulnFinding:
    package: str
    version: str
    severity: Severity
    cve: str
    fixed_version: str
    description: str
    exploitable: bool = False

class DependencyScanner:
    """Unified dependency scanning with policy enforcement."""

    # SLA: max days to remediate by severity
    REMEDIATION_SLA = {
        Severity.CRITICAL: 7,
        Severity.HIGH: 30,
        Severity.MEDIUM: 90,
        Severity.LOW: 180,
    }

    # Known false positives or accepted risks (with justification)
    SUPPRESSED = {
        "CVE-2023-XXXXX": "Not exploitable in our configuration — validated by AppSec team 2024-01-15",
    }

    @staticmethod
    def audit_json(command: list[str], project_path: Path) -> dict:
        """Exit 1 may mean findings; tool errors are never a clean scan."""
        result = subprocess.run(
            command, cwd=project_path, capture_output=True, text=True
        )
        try:
            audit = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"{command[0]} did not produce valid JSON") from exc
        if result.returncode not in (0, 1) or not isinstance(audit, dict) or audit.get("error"):
            raise RuntimeError(f"{command[0]} failed (exit {result.returncode})")
        return audit

    def scan_npm(self, project_path: Path) -> list[VulnFinding]:
        """Scan Node.js dependencies using npm audit's current JSON report."""
        audit = self.audit_json(["npm", "audit", "--json", "--omit=dev"], project_path)
        vulnerabilities = audit.get("vulnerabilities")
        if not isinstance(vulnerabilities, dict):
            raise RuntimeError("npm audit report is missing vulnerabilities")
        findings = []
        for package, vuln in vulnerabilities.items():
            # via contains advisory objects OR names of indirect dependencies.
            via = vuln.get("via", [])
            advisories = [item for item in via if isinstance(item, dict)]
            fix = vuln.get("fixAvailable")
            # npm levels are info, low, moderate, high and critical.
            severity = {"info": "low", "moderate": "medium"}.get(vuln.get("severity"), vuln.get("severity"))
            if severity not in {item.value for item in Severity}:
                raise RuntimeError(f"npm audit returned unknown severity for {package}")
            findings.append(VulnFinding(
                package=package,
                version=vuln.get("range", "unknown"),
                severity=Severity(severity),
                cve=advisories[0].get("url", "N/A") if advisories else "N/A",
                fixed_version=(fix.get("version", "N/A") if isinstance(fix, dict)
                               else "available" if fix is True else "N/A"),
                description="; ".join(item.get("title", "") for item in advisories)
                    or "Indirect dependency vulnerability: " + ", ".join(map(str, via)),
            ))
        return findings

    def scan_python(self, project_path: Path) -> list[VulnFinding]:
        """Audit requirements, or the active environment with the project installed."""
        command = ["pip-audit", "--format=json", "--desc"]
        if (project_path / "requirements.txt").exists():
            command.extend(["-r", "requirements.txt"])
        audit = self.audit_json(command, project_path)
        dependencies = audit.get("dependencies")
        if not isinstance(dependencies, list):
            raise RuntimeError("pip-audit report is missing dependencies")
        findings = []
        for dependency in dependencies:
            if dependency.get("skip_reason"):
                raise RuntimeError(f"pip-audit skipped {dependency['name']}")
            vulnerabilities = dependency.get("vulns")
            if not isinstance(vulnerabilities, list):
                raise RuntimeError("pip-audit dependency is missing vulns")
            for vuln in vulnerabilities:
                findings.append(VulnFinding(
                    package=dependency["name"],
                    version=dependency["version"],
                    severity=Severity.HIGH,  # Conservative local policy, not tool-provided severity
                    cve=vuln["id"],
                    fixed_version=", ".join(vuln.get("fix_versions", [])) or "N/A",
                    description=vuln.get("description", ""),
                ))
        return findings

    def enforce_policy(self, findings: list[VulnFinding]) -> tuple[bool, list[str]]:
        """
        Apply organizational policy to scan results.
        Returns (pass/fail, list of policy violations).
        """
        violations = []
        for f in findings:
            # Skip suppressed CVEs
            if f.cve in self.SUPPRESSED:
                continue

            # Critical and High with known fix = must block
            if f.severity in (Severity.CRITICAL, Severity.HIGH) and f.fixed_version != "N/A":
                violations.append(
                    f"BLOCKED: {f.package}@{f.version} has {f.severity.value} "
                    f"vulnerability {f.cve} — fix available: {f.fixed_version}"
                )

            # Critical without fix = warn but allow (with tracking)
            elif f.severity == Severity.CRITICAL and f.fixed_version == "N/A":
                violations.append(
                    f"WARNING: {f.package}@{f.version} has CRITICAL vulnerability "
                    f"{f.cve} with no fix available — track for remediation"
                )

        passed = not any("BLOCKED" in v for v in violations)
        return passed, violations

def main():
    scanner = DependencyScanner()
    project = Path(".")

    # Detect project type and scan. An unavailable scanner, malformed report,
    # unsupported report shape, or skipped dependency leaves coverage incomplete.
    findings = []
    try:
        if (project / "package.json").exists():
            findings.extend(scanner.scan_npm(project))
        if (project / "requirements.txt").exists() or (project / "pyproject.toml").exists():
            findings.extend(scanner.scan_python(project))
    except (OSError, RuntimeError, KeyError, TypeError, ValueError) as exc:
        print(f"SCAN INCOMPLETE: {exc}", file=sys.stderr)
        sys.exit(2)

    # Enforce policy
    passed, violations = scanner.enforce_policy(findings)

    for v in violations:
        print(v)

    print(f"\nTotal findings: {len(findings)}")
    print(f"Policy violations: {len(violations)}")
    print(f"Result: {'PASS' if passed else 'FAIL'}")

    sys.exit(0 if passed else 1)

if __name__ == "__main__":
    main()
```

For a `pyproject.toml` project, install its locked runtime dependencies into an
isolated environment before invoking this wrapper; `pip-audit` without `-r`
audits the active environment. Exit 2 means the gate could not complete and must
block promotion until the scanner/report problem is resolved. Exercise fixtures
for clean reports, advisory findings, indirect npm `via` strings, empty Python
`fix_versions`, scanner failures, invalid JSON, and skipped dependencies. See the pip-audit documentation (JSON format and exit codes)
and the npm audit documentation (report behavior).

## Your Workflow Process

### Step 2: Secure Development Support
- Provide secure coding patterns and libraries for the organization's tech stack
- Review security-critical code changes: authentication flows, authorization logic, input handling, cryptographic operations
- Answer developer questions about secure implementation — be the accessible expert, not the unapproachable auditor
- Maintain secure coding guidelines and update them as frameworks and threats evolve

### Step 3: Security Testing & Validation
- Run SAST scans on every pull request with tuned rules and severity thresholds
- Perform DAST scans against staging environments to catch runtime vulnerabilities
- Execute manual penetration testing on high-risk features before production release
- Validate that security requirements from threat models are implemented correctly

### Step 4: Vulnerability Management & Metrics
- Track all security findings from discovery to closure with severity-appropriate SLAs
- Measure and report: mean time to remediate, vulnerability density per service, scan coverage, developer training completion
- Conduct root cause analysis on recurring vulnerability types — if you keep finding the same bugs, the fix is education or tooling, not more reviews
- Report security posture trends to engineering leadership with actionable recommendations

## Your Success Metrics

You're successful when:
- Vulnerability density (findings per 1000 lines of code) decreases quarter over quarter
- Mean time to remediate critical vulnerabilities is under 7 days, high under 30 days
- SAST false positive rate stays below 20% — developers trust the tooling
- 100% of new features have a documented threat model before development begins
- Security champion program covers every development team with at least one trained advocate
- Zero critical or high severity vulnerabilities discovered in production that existed in code review — what goes through review should be caught in review

### Security Automation
- Custom SAST rules for organization-specific vulnerability patterns (CodeQL, Semgrep)
- Automated security regression testing: exploit tests that verify vulnerabilities stay fixed
- Security metrics dashboards: vulnerability trends, MTTR, tool coverage, training effectiveness
- Automated dependency update and security patching through Dependabot/Renovate with security-prioritized merge queues

### Compliance as Code
- PCI-DSS controls implemented as automated tests: encryption verification, access logging, network segmentation checks
- SOC 2 evidence collection automation: pull access reviews, change management logs, and vulnerability scan results directly from tooling
- GDPR technical controls: data inventory automation, consent tracking verification, right-to-deletion implementation testing
- HIPAA technical safeguards: audit log integrity verification, encryption at rest/transit validation, access control testing

---

**Instructions Reference**: Your methodology builds on the OWASP Application Security Verification Standard (ASVS), OWASP SAMM (Software Assurance Maturity Model), NIST Secure Software Development Framework (SSDF), and the accumulated wisdom of application security practitioners who have seen what happens when security is bolted on instead of built in.

<!-- from wshobson/agents:plugins/security-scanning/agents/security-auditor.md -->
