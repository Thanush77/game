# Retained CPU fast paths

`CompiledBlocks.c` is the unchanged build-time C registry used by the earlier
native HALLOW experiment. Its SHA256 is
`5f2921e8ce148303f9320419c6fb882fb9c8b51770f82a9c72b70c5d9685ad78`.
`selection.json` retains the generator/profile identities and the derivation
that inlined the arithmetic helpers. This is retained generated source, not
a claim that the original profiling input was regenerated today.

The current checked adapter enables a block only after exact instruction-byte
matching, guest permission and memory-view checks. Hooks, changed bytes,
cross-page operands and insufficient budgets fall back to ordinary execution.
The bounded borrowing mode checks the execution deadline between chunks.
The registry is signed into the app at build time; no executable memory or
runtime native-code generation is used. Game files are not changed.

Current-adapter checks and phone comparisons are under
`Reports/local/jsnow-20261021/aot-restore-*` and `hallow-native-device-v6`.
Isolated block speedups are not gameplay or whole-engine speed guarantees.
