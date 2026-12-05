#!/usr/bin/env bash
# Optionally remap applicationId / deep-link scheme in an AFFiNE Android tree
# for side-by-side install beside app.affine.pro.
set -euo pipefail
ROOT="${1:?AFFiNE source root}"
PACKAGE="${2:-app.affine.pro.debug}"
SCHEME="${3:-affine-debug}"
LABEL="${4:-AFFiNE Debug}"

GRADLE="$ROOT/packages/frontend/apps/android/App/app/build.gradle"
MANIFEST="$ROOT/packages/frontend/apps/android/App/app/src/main/AndroidManifest.xml"
STRINGS="$ROOT/packages/frontend/apps/android/App/app/src/main/res/values/strings.xml"

test -f "$GRADLE"
test -f "$MANIFEST"

# applicationId only (namespace / Kotlin package stay app.affine.pro)
python3 - "$GRADLE" "$PACKAGE" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
pkg = sys.argv[2]
t = p.read_text()
old = 'applicationId = "app.affine.pro"'
new = f'applicationId = "{pkg}"'
if old not in t:
    raise SystemExit('applicationId line not found or already changed')
p.write_text(t.replace(old, new, 1))
print('applicationId ->', pkg)
PY

python3 - "$MANIFEST" "$SCHEME" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
scheme = sys.argv[2]
t = p.read_text()
old = 'android:scheme="affine"'
new = f'android:scheme="{scheme}"'
if old not in t:
    raise SystemExit('affine scheme not found or already changed')
p.write_text(t.replace(old, new, 1))
print('scheme ->', scheme)
PY

if [[ -f "$STRINGS" ]]; then
  python3 - "$STRINGS" "$LABEL" <<'PY'
import pathlib, sys, re
p = pathlib.Path(sys.argv[1])
label = sys.argv[2]
t = p.read_text()
t2, n = re.subn(
    r'(<string name="app_name">)[^<]*(</string>)',
    rf'\g<1>{label}\g<2>',
    t,
    count=1,
)
if n != 1:
    raise SystemExit('app_name string not patched')
# title_activity_main often mirrors app name
t2, n2 = re.subn(
    r'(<string name="title_activity_main">)[^<]*(</string>)',
    rf'\g<1>{label}\g<2>',
    t2,
    count=1,
)
p.write_text(t2)
print('label strings ->', label, 'title_patched=', n2)
PY
fi
