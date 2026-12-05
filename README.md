# affine-android-noplay

自用 **AFFiNE Android no-play / debug** 构建包装仓库。  
本仓库**不是** AFFiNE 上游 fork，也不会替代 [toeverything/AFFiNE](https://github.com/toeverything/AFFiNE)。  
工作流会按你选择的官方 tag **浅克隆上游**，应用本地 no-play 补丁后编译或做 sidecar 重打包。

## 这个仓库里有什么

| 路径 | 作用 |
| --- | --- |
| `patches/no-play-v0.27.4.patch` | 针对官方 `v0.27.4` 的 no-play 补丁（已 `git apply --check`） |
| `patches/no-play-v0.27.5-beta.4.patch` | 针对官方 `v0.27.5-beta.4` 的 no-play 补丁（本机已成功编过） |
| `scripts/repackage_sidecar.py` | 把**同包名** debug APK 二进制 remap 成 `app.affine.pro.debug`（apktool 全量重建会卡 Material `state_dragged`） |
| `scripts/select_patch.sh` | 按 tag 选补丁 |
| `scripts/apply_side_by_side.sh` | 源码树侧把 `applicationId` / deep link 改成可并排安装 |
| `.github/workflows/build-apk.yml` | `workflow_dispatch`：`sidecar-remap` 或 `full-build` |

## 必读：私有仓库 runner 内存

GitHub 官方文档（[GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)）：

- **私有仓库**标准 `ubuntu-latest`：**2 vCPU / 8 GB RAM / 14 GB SSD**
- **公开仓库**同标签才是 4 vCPU / 16 GB

本机冷构建历史（约 8 CPU / 15 GB、无 swap）：Gradle `assembleBetaRelease` 约 **17m49s～20m38s**；全量（yarn + Rust/native + web + Gradle）通常 **20～30+ 分钟**。  
在 8 GB 私有 runner 上跑 `full-build` **很可能会 OOM**。Workflow 里加了 swap 与降并发，但只是缓解，不是保证。

可选出路：

1. 优先用 **`sidecar-remap`**（轻量，已验证路径）
2. 配置 **larger runners**（需付费/团队能力）或 **self-hosted runner**（例如本机/Mac mini）
3. 继续在本机编，只把脚本/补丁放在本仓库

## GitHub Secrets（切勿提交到 git）

在仓库 Settings → Secrets and variables → Actions 中配置（名称固定）：

| Secret | 内容 |
| --- | --- |
| `AFFINE_SIGNING_KEYSTORE_BASE64` | 签名用 `.jks` 的 base64（`base64 -w0 file.jks`） |
| `AFFINE_SIGNING_PASSWORD` | keystore / key 密码 |
| `AFFINE_KEY_ALIAS` | 可选，默认脚本回退为 `k` |

**永远不要**把 `*.jks`、密码文件、`.signing-pass`、明文密码写进 README、issue、commit 或 Actions 日志。

用 CLI 设置示例（本机执行，勿把值贴到聊天）：

```bash
base64 -w0 /path/to/your.jks | gh secret set AFFINE_SIGNING_KEYSTORE_BASE64 -R qydxyx/affine-android-noplay
gh secret set AFFINE_SIGNING_PASSWORD -R qydxyx/affine-android-noplay < /path/to/password-file
gh secret set AFFINE_KEY_ALIAS -R qydxyx/affine-android-noplay -b k
```

## 如何跑工作流

1. 打开 Actions → **Build AFFiNE Android no-play APK** → Run workflow  
2. 选模式：
   - **`sidecar-remap`**（推荐先用）：提供 `source_apk_url`（同包名 `app.affine.pro` 的 **debuggable** no-play APK 直链），输出 `app.affine.pro.debug`
   - **`full-build`**：选 `affine_tag`（默认 `v0.27.4`，也可 `v0.27.5-beta.4`）、`build_type`、`version_code` / `version_name`、是否 `side_by_side`
3. 产物在该次 run 的 Artifacts；不要把大 APK commit 进 git

### sidecar 安装（不要覆盖日常包）

```bash
# 不要用 -r 去覆盖 app.affine.pro
adb install /path/to/AFFiNE-*-noplay-debug-sidecar.apk
```

- 日常包：`app.affine.pro`（保持不动）
- Debug 包：`app.affine.pro.debug`，桌面名 **AFFiNE Debug**
- Deep link：日常仍是 `affine://`；debug 为 **`affine-debug://`**，因此 `affine://` 回调**不会**自动打开 debug 包

### no-play 含义（边界）

`-PaffineNoPlay=true`：跳过 Google Services / Crashlytics 插件应用、关掉 FirebaseInitProvider 自动初始化，并在代码里跳过若干 Crashlytics / 云日志调用。  
**不是**「二进制里完全没有 Google/Firebase 依赖」，也**没有**伪造 `google-services.json`。

## 本机已验证的 sidecar（2026-12-05）

- 包名 `app.affine.pro.debug` / versionName `0.27.4-debug` / versionCode `439`
- 方法：二进制 AXML remap + 重签  
- SHA256：`2ac14fbb875f6f2449636a1f5b10a9263fc73172b89e10d1399c5b9cd365087b`  
- 大 APK **不进 git**，如已发布则见本仓库 Releases

## 许可

补丁与脚本按本仓库用途自用；上游 AFFiNE 仍遵循其原有许可证。构建出的 APK 版权与商标归 AFFiNE / toeverything 及相关方。
