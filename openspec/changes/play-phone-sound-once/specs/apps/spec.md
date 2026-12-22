## MODIFIED Requirements

### Requirement: Use the built-in Default template
Every app SHALL open with the Default template, which is defined in code and never stored, and which wants sound. scrcpy SHALL start with `--new-display` without a size, `--display-ime-policy=fallback`, `--start-app=<package>` and `--no-audio`, because the sound of the phone is played as `phone-sound` specifies. It SHALL NOT get `--no-control`, `--no-vd-system-decorations`, `--no-vd-destroy-content` or a window flag other than `--window-title`.

#### Scenario: Exact arguments
- **WHEN** `com.android.chrome` is opened on `1A2B3C4D`
- **THEN** the arguments of the window's scrcpy are exactly `--serial=1A2B3C4D`, `--new-display`, `--display-ime-policy=fallback`, `--start-app=com.android.chrome`, `--window-title=Chrome` and `--no-audio`, in any order
