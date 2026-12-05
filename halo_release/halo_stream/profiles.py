"""120 fps streaming profiles.

Bitrates are chosen so the *encoder* is not the thing limiting picture quality:
at these rates H.265/AV1 is visually transparent for game content at 120 fps, so
the image the player sees is the game at full settings, not a softened version of
it. Game graphics settings are never reduced — the host GPU renders at maximum
and the encoder is given enough bits to carry it.

Phone cost is independent of game quality: the iPhone decodes in fixed-function
silicon and runs zero shader passes, so raising the game's settings costs the
phone nothing. Higher bitrate costs only decode-block throughput, not GPU time.
"""

PROFILES = {
    # name:            (width, height, fps, bitrate bits/s, codec preference)
    "720p120":        (1280, 720, 120, 15_000_000, "hevc"),
    "1080p120":       (1920, 1080, 120, 25_000_000, "hevc"),
    "1440p120":       (2560, 1440, 120, 40_000_000, "hevc"),
    # iPhone native panel resolutions — matching these means the display
    # compositor does no scaling, which is both sharper and cheaper.
    "iphone16pro":    (2556, 1179, 120, 30_000_000, "hevc"),
    "iphone16promax": (2796, 1290, 120, 35_000_000, "hevc"),
}

# Encoder preference order. Hardware first: software x264 cannot hold a 8.33 ms
# frame budget at 1080p (measured 21.0 ms on a 2-core Intel laptop).
ENCODERS = {
    "hevc": ["hevc_nvenc", "hevc_videotoolbox", "libx265"],
    "h264": ["h264_nvenc", "h264_videotoolbox", "libx264"],
    "av1":  ["av1_nvenc", "libsvtav1"],
}


def pick_encoder(kind="hevc"):
    """First available encoder for this codec family, hardware preferred."""
    import av
    have = set(av.codecs_available)
    for name in ENCODERS[kind]:
        if name in have:
            return name
    raise RuntimeError(f"no encoder available for {kind}")


def decoder_for(encoder_name):
    return "hevc" if ("hevc" in encoder_name or "265" in encoder_name) else (
        "av1" if "av1" in encoder_name else "h264")
