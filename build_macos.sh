#!/bin/bash
# Native Apple Silicon build only. Invoke with bash build_macos.sh.
set -euo pipefail
cd "$(dirname "$0")"
[[ $(uname -s) == Darwin && $(uname -m) == arm64 ]] || { echo 'Requires native macOS arm64' >&2; exit 1; }
[[ $(sysctl -in sysctl.proc_translated || echo 0) != 1 ]] || exit 1
export MACOSX_DEPLOYMENT_TARGET=14.6 PYTHONDONTWRITEBYTECODE=1
unset DEEPSEEK_API_KEY
py="${PYTHON:-python3}"
out="$PWD/dist-macos"
app="$out/DesktopPet.app"
zip="$out/$("$py" -B tools/release_version.py zip-name macOS-arm64)"
mkdir -p "$out"
[[ ! -e $app && ! -e $zip ]] || { echo 'Archive previous Mac output first' >&2; exit 1; }
work=$(mktemp -d "$out/work.XXXXXXXX")
export DESKTOPPET_DATA_DIR="$work/profile" PYINSTALLER_CONFIG_DIR="$work/cache"
"$py" -m pip check
QT_QPA_PLATFORM=offscreen "$py" -B tests/test_render.py
# Locales and both translated role documents are listed in assets.txt.
QT_QPA_PLATFORM=offscreen "$py" -B tests/test_quick_launch.py
QT_QPA_PLATFORM=offscreen "$py" -B tests/test_locales.py
QT_QPA_PLATFORM=offscreen "$py" -B tests/test_providers.py
"$py" tools/macos_build.py prepare "$work"
icons="$work/DesktopPet.iconset"
mkdir "$icons"
for size in 16 32 128 256 512; do
    sips -z "$size" "$size" "$work/head.png" --out "$icons/icon_${size}x${size}.png" >/dev/null
    double=$((size * 2))
    sips -z "$double" "$double" "$work/head.png" --out "$icons/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns "$icons" -o "$work/DesktopPet.icns"
args=()
while IFS= read -r file; do
    args+=(--add-data "$PWD/$file:${file%/*}")
done < "$work/assets.txt"
"$py" -m PyInstaller --windowed --onedir --target-arch arm64 --name DesktopPet \
    --osx-bundle-identifier io.desktoppet.DesktopPet --icon "$work/DesktopPet.icns" \
    --specpath "$work" --workpath "$work/build" --distpath "$work/release" \
    "${args[@]}" "$PWD/main.py"
bundle="$work/release/DesktopPet.app"
"$py" tools/macos_build.py verify "$bundle"
codesign --force --sign - "$bundle"
"$py" tools/macos_build.py signed "$bundle"
ditto -c -k --sequesterRsrc --keepParent "$bundle" "$work/release.zip"
mv "$bundle" "$app"
mv "$work/release.zip" "$zip"
(cd "$out" && shasum -a 256 "${zip##*/}" | tee "${zip##*/}.sha256")
echo "Intermediate files retained in $work"
