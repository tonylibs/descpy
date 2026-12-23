# Optional Android icon provider

This source-only Android helper lets descpy show icons from the selected phone
instead of the letter tiles. If it is not installed, an icon is missing, or the
phone does not answer, the desktop app can still list and open apps. This does
not change the phone's launcher or copy installed APKs. The helper has no
Internet permission and writes no files or database.

## Build and install on a phone you manage

Build from this directory in PowerShell 7.4+ with JDK 17 or newer. Install
**Android SDK Platform 36**, **Build Tools 36.0.0**, and **Platform Tools** through
the [Android SDK Manager](https://developer.android.com/tools/sdkmanager). The
example writes the build outside the repository. On Linux/macOS, the same
Android tools have no `.exe` or `.bat` suffix.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$sdk = $env:ANDROID_HOME
if (!$sdk) { $sdk = $env:ANDROID_SDK_ROOT }
$bt = Join-Path $sdk 'build-tools\36.0.0'
$android = Join-Path $sdk 'platforms\android-36\android.jar'
$work = Join-Path ([IO.Path]::GetTempPath()) ('descpy-icons-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path "$work/classes", "$work/tests", "$work/dex" | Out-Null

$src = @(Get-ChildItem src -Recurse -Filter '*.java' | ForEach-Object FullName)
$test = @(Get-ChildItem tests -Recurse -Filter '*.java' | ForEach-Object FullName)
javac --release 8 -classpath $android -d "$work/classes" @src
javac --release 8 -classpath "$work/classes" -d "$work/tests" @test
java -cp "$work/classes$([IO.Path]::PathSeparator)$work/tests" app.descpy.iconprovider.IconRequestTest
jar --create --file "$work/provider.jar" -C "$work/classes" .
& "$bt/aapt2.exe" link -I $android --manifest AndroidManifest.xml -o "$work/resources.apk"
& "$bt/d8.bat" --min-api 24 --lib $android --output "$work/dex" "$work/provider.jar"
jar --update --file "$work/resources.apk" -C "$work/dex" classes.dex
& "$bt/zipalign.exe" -f 4 "$work/resources.apk" "$work/unsigned.apk"
```

Sign the aligned APK with your own local test key. If you do not have one,
`keytool -genkeypair` can create one locally. Do not put the keystore, passwords,
or built APK in Git. Use the same key for upgrades of your own installation.

```powershell
& "$bt/apksigner.bat" sign --ks 'PATH_TO_YOUR_LOCAL_KEYSTORE' `
    --out "$work/descpy-icon-provider.apk" "$work/unsigned.apk"
& "$bt/apksigner.bat" verify --verbose "$work/descpy-icon-provider.apk"
```

Manually install that signed APK on your authorized Android 7.0+ device with
USB or wireless debugging already approved. Use `adb -s SERIAL install` followed
by the APK path, with the serial of the phone you intend to use. Then refresh
Apps in descpy. Installing or updating this helper is never triggered by
descpy. Uninstall the helper in Android Settings when you no longer want it.
A separate profile, locked device, or vendor policy may make icons unavailable;
leave Android's permissions in place and use the letter tiles in that case.

## Contract and tests

- ADB accesses the content provider in the selected Android user. The provider
  requires Android's `DUMP` permission at its entry and explicitly requires
  the Android debugging shell UID for the one allowed method. It exposes no
  data changes, file access, URL fetches, or package enumeration.
- The method accepts 1–12 explicitly named, unique package identifiers.
  It reads a matching launcher activity in that user, uses the icon that
  Android resolves, and rasterizes it as a 64×64 transparent PNG (maximum
  20 KiB before transport encoding). Missing/disabled apps and unreadable
  drawables may be omitted. The system launcher's theme and icon packs are
  not reproduced.
- The JDK-only test above covers request shape, ordering and limits. A device
  smoke check should independently verify a legacy bitmap, one adaptive icon,
  a missing icon, and refresh after an app changes. Also test without the
  helper installed. Use synthetic apps on a disposable emulator first; verify
  the normal Apps grid still opens apps and never blocks on an icon. Building
  the APK does not establish device or OEM compatibility.
