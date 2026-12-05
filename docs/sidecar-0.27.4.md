# Historical build evidence (2026-12-05)

# AFFiNE 0.27.4 no-play debug sidecar APK

Built: 2026-12-05T14:50:41.465188+08:00 (Asia/Shanghai UTC+8)

## Artifact
- Path: `/workspace/affine-debug-sidecar-20261205/AFFiNE-0.27.4-noplay-debug-sidecar.apk`
- Size: 85403817 bytes
- SHA256: `2ac14fbb875f6f2449636a1f5b10a9263fc73172b89e10d1399c5b9cd365087b`
- Package: `app.affine.pro.debug` (NOT `app.affine.pro`)
- Label: AFFiNE Debug
- versionName: 0.27.4-debug / versionCode: 439
- debuggable: true
- ABI: arm64-v8a only
- Cert SHA256: `2dd720533b6b4830d36b0a5aeafef09ff0aede36a8b0aa585cfdd5456998716f`
- apksigner: v2/v3 PASS
- zipalign -c -P 16 -v 4: PASS

## Method
Binary AXML remap of existing same-package debug APK (debuggable already set). Remapped package, custom permission, three provider authorities, deep-link scheme (`affine`→`affine-debug`), versionName, and application/activity labels to raw `AFFiNE Debug`. Updated `assets/capacitor.config.json` appId/appName. Signed with existing no-play keystore (alias `k`). Password never written to artifacts.

apktool full rebuild was attempted first but failed linking Material `state_dragged` attrs; fell back to binary remap (same family as 2026-11-25 debug patch).

## Safety
- Did not touch devices or `app.affine.pro`
- Did not overwrite `/workspace/affine-apk/AFFiNE-0.27.4-noplay.apk` or the prior same-package debug APK (SHA256 unchanged)
- Did not invent a new keystore

## Drive
- id: `1SKittevEYMxlBRDIa9NYNNbwcB9lOyI-`
- link: https://drive.google.com/file/d/1SKittevEYMxlBRDIa9NYNNbwcB9lOyI-/view?usp=drivesdk
- Folder: APKs (no sharing permission changes)
