# HALLOW execution architecture

The consumer iPhone owns UI, account consent, input, encrypted networking, hardware video decoding, audio and display. It does not own game simulation, physics, Windows instruction execution or scene rendering.

```mermaid
flowchart LR
    T[Telegram: game / engine / save packages] --> G[Authorized storage gateway]
    G --> W[Identified remote CPU/GPU worker]
    C[Session coordinator] --> W
    W --> E[Video / audio encoder]
    E -->|Encrypted stream| P[iPhone: decode / display / audio]
    P -->|Touch / controller input| W
    W -->|Save checkpoints| G
    G --> T
```

This diagram is the target. The development Mac worker is a control implementation, not Telegram infrastructure and not a customer prerequisite. The iPhone streaming client contains no Arena simulation or scene renderer; the older native Arena remains a separate explicit diagnostic.

Telegram storage and actual execution are different resources. Cocoon is a concrete Telegram-associated GPU candidate, but its audited public protocol is AI inference. An approved game-worker extension and physical qualification would be needed. [Pinned source audit](Reports/cocoon-capability-20261023.json).

Data packages use content-addressed 64 KiB chunks, SHA-256 verification, persistent verified chunks, immutable versions, atomic activation and verified rollback. Digests establish integrity against a manifest; they do not authenticate a publisher. The downloadable installer accepts bounded data resources and does not execute native downloaded code on iPhone.

The research stream uses certificate-pinned TLS with certificate/hostname/validity evaluation, a random session token, bounded packets, increasing input sequences and backpressure into a three-frame producer. Video is actual Metal-rendered H264; audio carries generated PCM. This is an original test game. No AAA compatibility, Internet-scale deployment or pricing conclusion follows from it.
