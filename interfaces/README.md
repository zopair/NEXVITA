# Interfaces

**Status:** Not implemented.

## Purpose
Future user-facing research interface, dashboards, and API adapters for inspecting experiments, subsystem health, evidence, and approved workflows.

## Boundaries
Interfaces present and collect information; they do not own domain rules, trust decisions, immune validation, medical diagnosis, or governance policy. All actions must call the relevant subsystem through explicit contracts and permission checks.

## Build gate
Do not start a UI merely to make the PoC look complete. First stabilize the experiment data contract and ensure the underlying results are reproducible and accurately labeled.
