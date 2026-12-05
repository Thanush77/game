# Telegram storage research — checked 2026-10-24

The account-authorized client API/TDLib is appropriate for the user's own Saved
Messages. A bot has a separate identity and cannot inherit that personal file
library. HALLOW already implements in-app TDLib authorization and retains its
encrypted account database/keychain. No session keys were exported this phase.
[Authorization](https://core.telegram.org/api/auth),
[Application identity](https://core.telegram.org/api/obtaining_api_id).

Client transfer parts are at most 512 KiB; maximum part counts come from the
account's current app configuration. Hosted Bot API and a developer-hosted Bot
API server have different transfer limits. The latter still needs operator
hardware; it is not free Telegram-hosted processing. Do not promote the
service's historical hard-coded file cap into a current account entitlement.
[Client files](https://core.telegram.org/api/files),
[Configuration](https://core.telegram.org/api/config),
[Bot API](https://core.telegram.org/bots/api).

Existing components reused rather than rewritten:

| Need | Actual implementation | Evidence boundary |
|---|---|---|
| Chunk upload, manifest and resume | `TelegramGameStore.swift` | Existing client code; large new upload not run |
| Bounded range retrieval | Core `TelegramRangeReader.swift` | Code and existing controls; current full-title throughput unknown |
| Local mock and Telegram gateway | server tests `fakes.py`, `hallow_cloud/telegram.py` | Local fake tests fresh; live service bot not configured |
| Versions, per-part identity, indexing | server `manifest.py`, `store.py` | Fresh local tests |
| Hashing, cache resume/recovery | `preparation.py`, `verified_io.py` | Fresh corruption and restart tests |
| Save recovery | `saves.py` | Local tests; not a live commercial session |
| Guest capsule live restore | `HallowArenaTelegram.swift` | New iPhone test receipt required |

The server manifest allows optional hashes for old v1 compatibility. New trusted
packages should require v2 hashes and publisher identity; digest equality alone
is not an authenticity system. Case-folded path checks and archive budgets are
already implemented. Desktop host caches have actual storage costs.

API use requires independent app identity, clear Telegram integration disclosure
and consent for account actions. A storage-only product needs a specific terms
review before launch; passing API calls is not service approval.
[Telegram API terms](https://core.telegram.org/api/terms).

Tens-of-GB live experiment was not performed: this Mac has less than 1 GiB free.
Do not create sparse files and call their logical size transferred data. Next
use an original deterministic dataset, bounded chunks and actual byte counters
on a worker with adequate disk, recording upload/download/retry/verification
costs. Never use unauthorized repacks as the storage benchmark.
