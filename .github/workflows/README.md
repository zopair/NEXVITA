# GitHub Workflows

**Status:** One test workflow exists.

## Current workflow
- `immune-poc-tests.yml`: runs the current Python unit tests on relevant source/test changes, pull requests, branch pushes, or manual dispatch.

## Rules
- Keep workflows short, bounded, event-driven, and zero-cost within available GitHub allowances.
- Use minimum required permissions; current test workflow is read-only.
- Avoid duplicate workflows that run the same test suite.
- Do not add always-on polling, unbounded matrix jobs, paid services, hosted GPUs, or secrets unless a justified approved need exists.
- Update this charter when workflow ownership or behavior changes.
