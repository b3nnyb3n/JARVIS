# Android daily integration — run-013 reference helpers

This directory adds **four helper files that were missing from the public repository**. They are extracted from the existing qualified Android patch chain, separately from the older integration-003 snapshot.

The complete later candidate has focused offline composer and enrollment results. These four files alone are **reference fragments**, not a complete app, complete patch chain or signed Android release.

| File | Responsibility |
| --- | --- |
| `DailyTurn.kt` | Legacy/daily profile namespaces; trusted binding; session/group checks; exact-turn projection; scoped drafts; matching prepare-receipt settlement. |
| `DailyComposer.kt` | Ordinary-message preview, stage and prepare arguments; pinned model route; the latest completed exchange from the exact group as follow-up context. |
| `DailyEnrollment.kt` | Eight-field profile validation, one-use attempt ownership and exact enrollment-response identity checks. |
| `DailyEnrollmentAndroid.kt` | Separate Android attempt marker and vault storage, explicit setup controller and callback/lifecycle handling. |

[Project flow and remaining finish](../../../docs/PROJECT_STATUS.md#android-daily-integration) · [SOURCE-MANIFEST.json](SOURCE-MANIFEST.json)

## Fidelity

The enrollment files match the qualified source bytes exactly. The qualified mount of DailyTurn and DailyComposer used Windows CRLF line endings. Their public copies use the LF bytes from the corresponding complete new-file patch sections. Recreating CRLF from those LF bytes matches the recorded qualified hashes; there is no content change beyond line endings.

The public manifest hashes the **published LF bytes**, rather than claiming byte identity where line endings differ. No test or build was rerun to perform this extraction.

## Coverage and dependencies

The full candidate also changes NativeClient, the main UI, the view model, vault integration and delivery presentation. Those changes are not supplied by this four-file directory. The helpers also require the corresponding ClientCoordinator, SecureTransport, shared functions and Android/Compose dependencies.

Do not substitute the public integration-003 directory as an assumed complete run-013 mount. Preserve those snapshots as distinct versions.

Existing offline evidence exercised the production composer/enrollment helpers with disposable Windows peers and synthetic state. The Android UI glue compiled, but these tests did not establish physical enrollment, Android Keystore behavior on the device, TLS behavior, a genuine model answer on the tablet or the complete two-device reopen finish.

No real endpoint, enrollment invitation, credential, authority identity, device identity or conversation ID is included. The publication does not change the installed 0.47.0 client, its legacy journal, Windows listener state or provider authority.
