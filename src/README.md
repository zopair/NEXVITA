# Source Code

**Status:** One partial executable subsystem exists.

## Ownership
`src/` contains canonical Python implementation packages. Domain logic belongs to its owning subsystem package, not to UI adapters, examples, or documentation folders.

## Current package
- `nexvita_immune/`: current synthetic digital-immune and GDM proof of concept.

## Rules
- Search for existing behavior before adding a module or public API.
- Keep modules small and independently testable.
- Avoid speculative packages for systems that have no approved implementation yet.
- Keep tests in `tests/`; examples in `examples/`.
