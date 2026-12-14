# NPU build007 — selected reference source

This directory publishes **18 unchanged first-party files** from the closed build007 normal-path qualification milestone. The Android harness version is 0.2.3-harness, version code 4, with receiver006.

Read the [full report](../../../docs/npu/BUILD007.md) and [aggregate measurements](../../../docs/npu/build007-measurements.json). [SOURCE-MANIFEST.json](SOURCE-MANIFEST.json) records the bytes actually published.

## Source map

| Files | Purpose |
| --- | --- |
| `project/MainActivity.java`, `Pilot.java`, `SampleScope.java` | Foreground orchestration, one-use state transitions, generation ownership and sampled resource gates. |
| `project/probe.cpp`, `observation.hpp` | LiteRT/JNI initialization, strict runtime-path checks, retained buffers, serial invocation, output read and observed release boundaries. |
| `project/Journal.java` | Unique admissions, two-part commits, readback and explicit publication uncertainty. |
| `project/EvidencePack.java`, `Exchange.java` | Bounded signed snapshots and app-owned publication. |
| `project/PrivateChallenge.java` | Trusted-root resolution while retaining strict checks on the existing private child and challenge. |
| `project/AndroidManifest.xml` | Isolated package and component declarations. |
| `receiver-006/pc/collect.cjs`, `normal-evidence.cjs` | Collection classifications and normal-path semantic verification. |
| `receiver-006/pc/mtp-read.ps1` | Bounded USB readback with unknown-size handling and stable-byte verification. |
| `receiver-006/tests/` | Selected challenge, framing and mocked readback test sources retained for inspection. |

## Build and dependency boundary

This is a **non-deployable reference selection**. It does not contain every class, asset, helper or configuration file needed by the original build.

Examples of missing dependencies include the device-profile and grant-validation classes, generated `ProbeConfig`, `@xml/no_backup`, local release and acceptance files, the full Windows evidence parser, authority bindings, the operational issuer and enrollment helper, model/input assets, LiteRT headers/libraries and the compiled JNI binary. Some selected tests also depend on omitted files.

The qualified build used an isolated Android package, a fixed model and input, pinned native dependencies and separately retained signing/authority material. This archive includes none of those deployable assets. It introduces no signing key, device binding, grant or new execution authorization.

The original implementation files were not modified for publication. Deployment-bound files were excluded. The public manifest identifies only this selection; it is not the original private candidate manifest or signed pilot evidence.

The previous tests were not rerun for this publication, and this selection is not presented as an independently runnable test suite. No new license grant or third-party binary redistribution is introduced.
