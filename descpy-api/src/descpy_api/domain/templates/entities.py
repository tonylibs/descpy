"""Built-in templates for opening an app in its own window."""

from descpy_api.domain.scrcpy.profiler import Profiler

# Everything that isn't set here follows scrcpy: full control, system decorations on, and
# an app that ends when its window closes.
DEFAULT_TEMPLATE: Profiler = (
    Profiler.builder()
    # The keyboard shows on the phone.
    .virtual_display(lambda d: d.default_size().ime_policy("fallback"))
    .audio(lambda a: a.enabled(True))
    .build()
)
