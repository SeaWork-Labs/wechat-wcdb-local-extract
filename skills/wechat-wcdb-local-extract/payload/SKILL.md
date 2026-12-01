---
name: wechat-wcdb-local-extract
description: 微信 4.x (WCDB) 本地数据库的离线解密与群/联系人消息提取。当用户要求读取微信聊天记录、群消息、联系人、群成员，或任何 wechat-cli PyPI 包不可用 / 网络受限不能从 GitHub 拉源码时，本 skill 提供端到端的本地取证流程。覆盖：密钥提取（XOR 解码 + 内嵌 salt 定向 PBKDF2）、选择解密（message/contact/session 库）、消息提取（zstd 压缩解压、local_type 掩码、每库独立的 real_sender_id 反推）、HTML 报告生成（带视觉核验）。
agent_created: true
display_name: 微信WCDB本地解密与消息提取
display_name_en: "WeChat WCDB Local Decrypt & Message Extract"
description_zh: 微信桌面版 4.x（WCDB）本地数据库的离线解密与群/联系人消息提取。当用户要求读取本机微信聊天记录、群消息、联系人、群成员，或 wechat-cli PyPI 包不可用、网络受限无法从 GitHub 拉取源码时使用。覆盖：密钥提取（XOR 解码 + 内嵌 salt 定向 PBKDF2）、选择性解密（message/contact/session 库）、消息提取（zstd 解压、local_type 掩码、real_sender_id 反推）、HTML 报告生成。全程本地处理，数据不出本机。
description_en: Offline decryption and group/contact message extraction from the local WeChat Desktop 4.x (WCDB) database. Use when the user asks to read local WeChat chat history, group messages, contacts, or group members, or when the wechat-cli PyPI package is unavailable and GitHub cloning is blocked by network restrictions. Covers key extraction (XOR decode + embedded-salt targeted PBKDF2), selective decryption (message/contact/session DBs), message extraction (zstd decompress, local_type mask, real_sender_id reverse lookup), and HTML report generation. All processing stays local.
version: 1.0.0
---

# 微信 WCDB 4.x 本地数据库解密与群消息提取

## 适用场景

- 需要读取**微信桌面版 4.x**（Windows 微信 = `Weixin.exe`）的本地聊天记录、群消息、联系人。
- `wechat-cli` PyPI 包已下架（pip install 失败：`No matching distribution`），从 GitHub（`freestylefly/wechat-cli`）克隆又受网络限制。
- 用户已有 `C:\Users\<用户名>\.workbuddy\skills\wechat-cli__skillhub\`（自带 `wcdb_key_tool_windows.py` 完整工具链），但其内置 `extract_keys.py` 简化版对 4.1.12+ 命中率为 0/25。

## 工作流程（四步）

### 第 1 步：环境核查

确认本机满足以下条件：

1. **微信 4.x 已安装并登录**（运行中，`tasklist | grep -i weixin` 应能看到 `Weixin.exe`）。
2. **数据目录在 `D:\xwechat_files\<wxid>\db_storage`**（用 ini 文件定位：`%APPDATA%\Tencent\xwechat\config\*.ini` 第一行写的就是 db 根）。
3. **Python venv 已就绪**（默认：`C:\Users\<用户名>\.workbuddy\binaries\python\envs\default\Scripts\python.exe`）。
4. **依赖安装**：`pip install zstandard`（必须，其它依赖 `wcdb_key_tool_windows.py` 自带）。

### 第 2 步：提取所有数据库密钥

**不要用** `extract_keys.py`（简化版无 XOR 解码，必失败）。
**不要直接用** `wcdb_key_tool_windows.py extract`（暴力 25×PBKDF2/候选，817MB 进程会卡很久）。

**改用 `scripts/fast_extract.py`**（优化版）：
- 复用 `_windows_v411_config_key_candidates`：先 XOR 解码 blob，再按 64-hex 窗口切片。
- **关键加速**：blob 同时含 (32B 派生后密钥/passphrase + 16B salt) 对 → 用**内嵌 salt 定向**做 PBKDF2，把派生次数从 25×候选 降到 1×候选（实测 25/25 命中，4 秒完成）。
- 输出 `all_keys.json`，结构：`{rel_path: {enc_key, salt, size_mb}}`。
- 已内嵌 blob 缓存（`blobs.json`），复用避免反复扫内存。

### 第 3 步：选择解密需要的库

**不要全量解密**（25 个库 1TB+）。

**只解密必需的 6 个**：`message_0..3.db / contact.db / session.db`。
用 `scripts/decrypt_selective.py`（复用 `_decrypt_database` + `_strip_key_metadata`）。

### 第 4 步：消息提取 + 报告生成

`scripts/extract_messages.py` 关键陷阱：

1. **必须 `text_factory = bytes`** —— `message_content` / `compress_content` 可能是 zstd 压缩（`0xFD2FB528` magic），不当解码会成乱码。
2. **`local_type` 取低 32 位** —— 高位是子类型标志。例如 `244813135921 = 0x3900000031` → 类型 49 应用消息。
3. **`real_sender_id` 是每个 `message_N.db` 独立的本地索引** —— 库内无映射表。**唯一可靠的反推**：全库扫描所有 `Msg_*` 表的文本消息，用内容前缀 `wxid_xxx:\n` 实证构建 `{local_id → wxid}` 映射。
4. **群聊中本账号自己发的消息没有 `wxid_xxx:\n` 前缀** —— 即无前缀 + 无映射 = 本人（与 `real_sender_id` 大小无关，跟 ID 永远映射不上挂钩）。
5. **WAL 文件**通常是 0 有效帧（已被 checkpoint 进主库），无须合并。验证方法：读 WAL 头（应 = `0x377f0682` magic），逐帧检查 frame salt 与 header salt 一致数。

`scripts/build_report.py` 生成 HTML 报告。

### 第 5 步（强制）：渲染级目视核验

按用户要求："提交/交付前做视觉级详细审核"。**绝不能只读 HTML 代码宣称"自检通过"**。
用 headless Edge 截图（无需管理员，需 sandbox bypass）：

```bash
"/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" \
  --headless --disable-gpu \
  --screenshot=out.png --window-size=1280,3000 \
  --virtual-time-budget=8000 \
  --user-data-dir=<独立临时目录> \
  "file:///D:/path/to/report.html"
```

读 PNG 检查：表格是否对齐、文字是否清晰、无错位/重叠/截断。

## 关键常量与代码片段

```python
# WCDB 4.1+ XOR 掩码（来源：freestylefly/wcdb-key-tool）
WINDOWS_CONFIG_XOR_MASK = bytes.fromhex(
    "d2c7442458020000004889442450488b450048844c2448488944254048584c24")
# zstd 压缩 magic
ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"
# 消息表名
def tname(username): return "Msg_" + hashlib.md5(username.encode()).hexdigest()
# 本账号 wxid（用户级常量，需替换为真实账号）
SELF_WXID = "wxid_<你的wxid>"
```

## 本机参考环境

- Python venv: `C:\Users\<用户名>\.workbuddy\binaries\python\envs\default\Scripts\python.exe`
- 微信数据目录: `D:\xwechat_files\wxid_<你的wxid>_xxxx\db_storage`
- 技能脚本仓库: `C:\Users\<用户名>\.workbuddy\skills\wechat-cli__skillhub\scripts\`（仅 `wcdb_key_tool_windows.py` 关键，`extract_keys.py`/`gen_keys.py`/`dump_config_blobs.py` 切勿直接用）

## 实测案例

| 群名 | wxid | 时间范围 | 消息数 |
|------|------|----------|--------|
| 群A（示例） | <chatroom_id_1> | 2026-08-01 ~ 09-01 | 25 |
| 群B（示例） | <chatroom_id_2> | 2026-08-01 ~ 09-01 | 0（停更于 2026-06-15）|

## 已知限制

- 仅支持 Windows 微信 4.x（macOS/Linux 走 `freestylefly/wcdb-key-tool` 的对应分支脚本）。
- 微信更新版本（4.1.x → 4.2.x）可能变更 Config.Cipher 格式，需重新提取密钥并验证。
- 媒体文件（图片/视频/语音原文件）仍是密文 `.dat`，不在本 skill 范围。