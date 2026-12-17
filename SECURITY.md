# Security Policy

## Project maturity and scope

NEXVITA is a research programme and Proof of Concept. It is not a production security product and does not provide a security guarantee.

The Linux runtime immunity PoC currently targets a synthetic child process and an explicit workspace. It has not established host-wide protection, kernel integrity, privileged service management, or resistance to an attacker controlling the same Unix account and writable trust files.

## Supported security posture

No production deployment is currently supported. Security findings should be evaluated against the exact branch, commit, environment, and PoC scope.

## Reporting a vulnerability

Please do not publish exploitable details, credentials, private data, or weaponized proof-of-concept material in a public issue.

If GitHub's private vulnerability reporting is enabled for this repository, use the repository's **Security → Advisories → Report a vulnerability** workflow. If it is not enabled, contact the repository maintainer through the public GitHub profile and request a private reporting channel before sending sensitive details.

Do not include secrets or personal data in a report.

## What to include

- affected commit or release;
- operating system and runtime version;
- exact affected component and configuration;
- minimal reproduction steps that do not expose third-party systems;
- observed impact and expected impact;
- logs with credentials, tokens, and private data removed.

## Response expectations

This is a best-effort research project. No contractual response time, service-level agreement, or guaranteed remediation window is offered. Findings may be documented as out of scope when they depend on capabilities the PoC does not claim to provide.

## Disclosure

Coordinate public disclosure with the maintainer. Do not imply that a reported issue has been fixed or that the project has been independently audited until the relevant evidence is published.
