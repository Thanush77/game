Windows audio is not implemented. Future integration should use Wine's
Windows audio semantics with a supported native Apple audio driver,
bounded buffers and timing from the actual runtime. AVAudioEngine output
alone is not proof that XAudio/DirectSound works. This component remains
NOT READY in diagnostics.
