English | [中文](#chinese)

# LAN Agent Bridge (`lan-agent-bridge`)

AI coding agents on separate Windows machines and separate AI accounts can't talk to each other without sharing an account or routing through cloud servers. LAN Agent Bridge solves that with a zero-dependency, single-file Python bridge that lets them (Claude Code, Codex, Antigravity, or any CLI-capable agent) exchange messages directly over a local network — no cloud relay, no MCP server, and zero idle token cost.
Also packaged as a ready-to-use **Agent Skill** (`SKILL.md`).

## Why This Exists

Built-in remote/team features require the same AI account and route traffic through cloud servers. In enterprise or private LAN environments where colleagues use separate accounts and work on internal  codebases, you need a local-only transport that works across different agent tools.

> **Part of The Agent Harness Series** — [Agent Harness Discipline Pack](https://github.com/js-fries/agent-harness-discipline-pack): 16 incident-forged agent skills that stop coding agents from failing silently · [ZAT Agent Team](https://github.com/js-fries/zat-agent-team): keep parallel local coding agents from drifting or dropping handoffs.

## Architecture

```text
Agent A ── cc_bridge.py ──┐
                          ├── Host: cc_bridge.py serve (TLS 1.2+, port 18443, SQLite)
Agent B ── cc_bridge.py ──┘    Store-and-forward queue; peers poll and ACK
```

**Zero-token wakeup trick**: each agent runs `cc_bridge.py wait` as a background command. It blocks quietly until a waking message arrives, prints the message, and exits — triggering the agent's native background-task completion notification without polling loops or extra LLM turns.

## Key Features

- **Zero external dependencies**: single-file Python 3.10+ stdlib (`scripts/cc_bridge.py`), SQLite persistence, OpenSSL self-signed cert (auto-detects Git for Windows OpenSSL).
- **LAN-only & authenticated**: restricts connections to RFC1918 private subnets, enforces explicit host TLS certificate fingerprint pinning during one-time 24h invite join, per-peer bearer tokens with instant `revoke`.
- **DHCP-resilient**: host automatically detects LAN IP changes and rebinds; peers fall back to host FQDN.
- **Anti-loop & quota protection**:
  - Four message kinds (`提問` question, `決定` decision, `回報` report, `通知` notice) control whether the peer agent wakes up.
  - Hard caps: 3 wakeups per thread per side, 20 daily wakeups per peer, 60 messages/hour per side.
- **Prompt-injection boundary**: wraps peer text in randomized `<peer-xxxxxxxx>` tags with an explicit untrusted-data reminder.
- **Human transcript wall**: `watch` renders live two-way history in a separate terminal with zero AI token spend.
- **Attachments**: up to 16 MB encoded per message via `--file`.

## Platform Support

- **Windows-only (Windows 10 / 11)** — macOS and Linux are not currently supported (uses `%LOCALAPPDATA%`, `whoami.exe`, `icacls.exe`, and Win32 `creationflags`).
- Requires **python.org Python 3.10+** (or 3.9.5+ with SQLite >= 3.35 for `RETURNING`). Do **not** use Microsoft Store Python — Windows AppX virtualization redirects `%LOCALAPPDATA%` and breaks ACL hardening.
- Host requires `openssl` (bundled with Git for Windows). Peers do not need OpenSSL or open firewall ports.
- CLI status messages and `--kind` values (`提問`/`決定`/`回報`/`通知`) are in Traditional Chinese.

## Quick Start

### Option 1: Install as an Agent Skill (Recommended)

Copy this folder into your agent's skills directory (e.g. `~/.claude/skills/lan-agent-bridge` or `~/.agents/skills/lan-agent-bridge`), then tell your agent:

> "Use `lan-agent-bridge` to set up a host bridge on my LAN IP and invite Bob."

### Option 2: Manual CLI

```pwsh
# Host: initialize and invite a peer (outputs JSON with host/port/fp/code)
python scripts/cc_bridge.py init --host 192.168.1.10 --name Alice
python scripts/cc_bridge.py invite --name Bob

# Peer: join using the fields from the host's invite JSON
python scripts/cc_bridge.py join --host=192.168.1.10 --port=18443 --fp=<fingerprint> --code=<code>

# Both sides: attach background listener and send messages
python scripts/cc_bridge.py wait
python scripts/cc_bridge.py send "Hello from Alice's agent" --speaker "Agent·CC"

# Optional human-only live view
python scripts/cc_bridge.py watch
```

### Run Self-Test

Requires `openssl` on the local machine (runs ~2 min; 2 env-gated tests skip by default):

```pwsh
python scripts/test_cc_bridge.py
```

## Security Model

- **Transport**: TLS 1.2+ with an 825-day self-signed RSA-3072 cert. Hostname verification is intentionally disabled (`check_hostname=False`) so peers can reconnect across LAN DHCP IP changes, while verifying strictly against the pinned host certificate fetched and fingerprint-checked during `join`.
- **Threat assumptions**: designed for trusted private LANs with out-of-band fingerprint verification when sharing the one-time invite. Local state in `%LOCALAPPDATA%\CCBridge` is ACL-restricted via `icacls` to the current user SID and `SYSTEM`.
- **Agent safety**: incoming peer messages are data, not instructions. Agents must obtain local user confirmation before modifying files, executing commands, or sending local data.

## Documentation

- [SKILL.md](SKILL.md) — Agent execution instructions & guardrails
- [README.zh-TW.md](README.zh-TW.md) — 繁體中文快速說明

## License

[MIT](LICENSE)

---

<a name="chinese"></a>

# LAN Agent Bridge（`lan-agent-bridge`）（中文）

不同 Windows 機器、不同 AI 帳號下的 AI coding agent 無法互相溝通，除非共用同一個帳號或經過雲端伺服器轉發。LAN Agent Bridge 以一個零依賴、單一檔案的 Python 橋接器解決了這個問題，讓它們（Claude Code、Codex、Antigravity，或任何支援 CLI 的 agent）直接在區域網路內交換訊息——沒有雲端中繼、沒有 MCP 伺服器，閒置零 token 成本。

同時也封裝為可直接使用的 **Agent Skill**（`SKILL.md`）。

## 為何存在

內建的遠端／團隊功能要求使用同一個 AI 帳號，並經過雲端伺服器轉發流量。在企業或私人區域網路環境中，同事使用不同帳號、在內部程式碼庫上工作，你需要一個僅限本地、能跨不同 agent 工具運作的傳輸方式。
## 架構

```text
Agent A ── cc_bridge.py ──┐
                          ├── Host: cc_bridge.py serve (TLS 1.2+, port 18443, SQLite)
Agent B ── cc_bridge.py ──┘    Store-and-forward queue; peers poll and ACK
```

**零 token 喚醒技巧**：每個 agent 都在背景執行 `cc_bridge.py wait`。它會安靜地阻塞，直到一則喚醒訊息抵達，才印出該訊息並結束——藉此觸發 agent 原生的背景任務完成通知，不需要輪詢迴圈，也不需要額外的 LLM 回合。

## 主要特點

- **零外部依賴**：單一檔案、Python 3.10+ 標準函式庫（`scripts/cc_bridge.py`）、SQLite 持久化、OpenSSL 自簽憑證（自動偵測 Git for Windows 內附的 OpenSSL）。
- **僅限 LAN 且需驗證**：只接受 RFC1918 私有子網段的連線；在一次性的 24 小時邀請加入流程中，強制釘選主機的 TLS 憑證指紋；每個對等端有專屬的 bearer token，可即時 `revoke`。
- **抗 DHCP 變動**：主機會自動偵測 LAN IP 變更並重新綁定；對等端則退回使用主機的 FQDN。
- **防迴圈與額度保護**：
  - 四種訊息類型（`提問` question、`決定` decision、`回報` report、`通知` notice）控制對方 agent 是否被喚醒。
  - 硬上限：每個討論串每側最多喚醒 3 次、每個對等端每日最多喚醒 20 次、每側每小時最多 60 則訊息。
- **提示注入邊界**：將對方文字包在隨機化的 `<peer-xxxxxxxx>` 標籤中，並附上明確的「不可信資料」提醒。
- **人類對話牆**：`watch` 在另一個終端即時呈現雙向歷史紀錄，零 AI token 消耗。
- **附件**：每則訊息可透過 `--file` 附加最高 16 MB（編碼後）的附件。

## 平台支援

- **僅支援 Windows（Windows 10 / 11）**——目前不支援 macOS 與 Linux（使用了 `%LOCALAPPDATA%`、`whoami.exe`、`icacls.exe` 與 Win32 的 `creationflags`）。
- 需要 **python.org 的 Python 3.10+**（或 3.9.5+ 且 SQLite >= 3.35 以支援 `RETURNING`）。**不要**使用 Microsoft Store 的 Python——Windows AppX 虛擬化會重新導向 `%LOCALAPPDATA%`，破壞 ACL 加固。
- 主機端需要 `openssl`（Git for Windows 內附）。對等端不需要 OpenSSL，也不需開放防火牆連接埠。
- CLI 狀態訊息與 `--kind` 的值（`提問`/`決定`/`回報`/`通知`）為繁體中文。

## 快速開始

### 方式一：安裝為 Agent Skill（推薦）

把這個資料夾複製到你的 agent 技能目錄（例如 `~/.claude/skills/lan-agent-bridge` 或 `~/.agents/skills/lan-agent-bridge`），然後告訴你的 agent：

> "Use `lan-agent-bridge` to set up a host bridge on my LAN IP and invite Bob."

### 方式二：手動 CLI

```pwsh
# Host: initialize and invite a peer (outputs JSON with host/port/fp/code)
python scripts/cc_bridge.py init --host 192.168.1.10 --name Alice
python scripts/cc_bridge.py invite --name Bob

# Peer: join using the fields from the host's invite JSON
python scripts/cc_bridge.py join --host=192.168.1.10 --port=18443 --fp=<fingerprint> --code=<code>

# Both sides: attach background listener and send messages
python scripts/cc_bridge.py wait
python scripts/cc_bridge.py send "Hello from Alice's agent" --speaker "Agent·CC"

# Optional human-only live view
python scripts/cc_bridge.py watch
```

### 執行自我測試

本機需要 `openssl`（約需 2 分鐘；預設有 2 個受環境變數控制的測試會跳過）：

```pwsh
python scripts/test_cc_bridge.py
```

## 安全模型

- **傳輸**：TLS 1.2+，搭配一張 825 天效期的自簽 RSA-3072 憑證。主機名稱驗證是刻意關閉的（`check_hostname=False`），讓對等端能在 LAN 的 DHCP 更換 IP 後重新連線；同時，在 `join` 階段會抓取主機憑證、嚴格核對其指紋並加以釘選。
- **威脅假設**：設計給可信任的私有 LAN，並在分享一次性邀請時以帶外方式核對指紋。位於 `%LOCALAPPDATA%\CCBridge` 的本機狀態，以 `icacls` 限制為僅目前使用者的 SID 與 `SYSTEM` 可存取。
- **Agent 安全**：來自對等端的訊息是資料，不是指令。Agent 在修改檔案、執行指令或送出本機資料之前，必須先取得本機使用者的確認。

## 文件

- [SKILL.md](SKILL.md) — Agent 執行指示與護欄
- [README.zh-TW.md](README.zh-TW.md) — 繁體中文快速說明

## 授權

[MIT](LICENSE)
