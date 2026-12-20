"""The built-in features. To add a feature or an option, only change this file.

The API, the stored choices and the app follow from it (see ADR-0008). Ids and values are
stored and used by scripts, so don't change or reuse them.
"""

from descpy_api.domain.features.entities import Choice, Feature, Option, ScreenOption

_AUDIO = Option(
    id="audio",
    name="Audio",
    choices=(Choice("on", "On"), Choice("off", "Off", {"no_audio": True})),
    default="on",
)
_WINDOW = Option(
    id="window",
    name="Window",
    choices=(
        Choice("normal", "Normal"),
        Choice("on-top", "Always on top", {"always_on_top": True}),
        Choice("fullscreen", "Fullscreen", {"fullscreen": True}),
    ),
    default="normal",
)

MIRROR = Feature(
    id="mirror",
    name="Mirror",
    description="Show and control a screen of your phone.",
    options=(
        ScreenOption(id="screen", name="Screen"),
        Option(
            id="quality",
            name="Quality",
            choices=(
                Choice("best", "Best", {"video_bit_rate": "16M"}),
                Choice(
                    "balanced",
                    "Balanced",
                    {"max_size": 1600, "video_bit_rate": "8M", "max_fps": 60},
                ),
                Choice(
                    "low",
                    "Low bandwidth",
                    {"max_size": 1024, "video_bit_rate": "2M", "max_fps": 30},
                ),
            ),
            default="balanced",
        ),
        _AUDIO,
        Option(
            id="phone-screen",
            name="Phone screen",
            choices=(
                Choice("on", "Keep on", {"stay_awake": True}),
                # Without `stay_awake` the phone would soon go to sleep.
                Choice("off", "Turn off", {"stay_awake": True, "turn_screen_off": True}),
            ),
            default="on",
        ),
        _WINDOW,
    ),
)

DEX = Feature(
    id="dex",
    name="Dex",
    description="Use your phone as a desktop, on a new screen.",
    options=(
        Option(
            id="resolution",
            name="Resolution",
            choices=(
                Choice("1280x720", "1280x720", {"new_display": "1280x720/160"}),
                Choice("1920x1080", "1920x1080", {"new_display": "1920x1080/160"}),
                # As much room as 1920x1080, but sharper.
                Choice("2560x1440", "2560x1440", {"new_display": "2560x1440/213"}),
            ),
            default="1920x1080",
        ),
        Option(
            id="on-close",
            name="When the window closes",
            choices=(
                Choice("move", "Move apps to the phone", {"no_vd_destroy_content": True}),
                Choice("close", "Close apps"),
            ),
            default="move",
        ),
        _AUDIO,
        _WINDOW,
    ),
    # The keyboard shows on the phone.
    fixed={"display_ime_policy": "fallback"},
)

FEATURES = (MIRROR, DEX)
