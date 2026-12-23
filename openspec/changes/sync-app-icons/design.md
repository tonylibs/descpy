# Design

See [ADR-0014](../../../docs/adr/0014-read-launcher-icons-with-an-optional-android-helper.md).

Stock scrcpy lists app names and packages, not images. An optional Android helper
resolves visible launcher activities with Android's public package and drawable APIs.
The owner installs it separately; DESCpy never installs anything. A fixed, read-only
ADB bridge reads small PNGs in the active Android user, with no profile enumeration.

The list and launch routes stay unchanged. A separate protected loopback JSON
endpoint accepts up to twelve recently listed, awake packages from one device.
It returns only requested 64×64 PNGs and never forwards diagnostic text.
The grid fetches near-visible tiles after the ordinary list appears, in serial-scoped
batches. Decoding and memory are bounded; a fresh app list replaces the icon cache.
