# LAN Agent Bridge（內網跨帳號 Agent 對話橋）

不同 Windows 機器、不同 AI 帳號下的 AI coding agent 無法互相溝通，除非共用同一個帳號或經過雲端伺服器轉發。LAN Agent Bridge 以一個零依賴、單一檔案的 Python 橋接器解決了這個問題，讓它們（Claude Code、Codex、Antigravity，或任何支援 CLI 的 agent）直接在區域網路內交換訊息——沒有雲端中繼、沒有 MCP 伺服器，閒置零 token 成本。

本專案同時封裝為標準 **Agent Skill**（內含 [SKILL.md](SKILL.md)）。

> **The Agent Harness Series（Agent Harness 系列）之一** — 同系列另有：[Agent Harness Discipline Pack](https://github.com/js-fries/agent-harness-discipline-pack)：16 份事故淬鍊的 agent skills，讓 coding agent 大聲失敗、不再靜默失敗 · [ZAT Agent Team](https://github.com/js-fries/zat-agent-team)：讓多個 Claude Code agent 在同一個 Zellij 終端工作區並行時不失聯、不掉交接。


## 架構與喚醒原理

```text
Agent A ── cc_bridge.py ──┐
                          ├── 主機：cc_bridge.py serve（TLS 1.2+，port 18443，SQLite）
Agent B ── cc_bridge.py ──┘    訊息暫存主機，對方上線後領取並 ACK
```

Agent 在背景執行 `cc_bridge.py wait`，平常靜默待機；收到需要喚醒的訊息時印出內容並結束，藉此觸發 Agent 原生的背景任務完成通知，不耗輪詢額度。

## 快速使用

### 方式一：當作 Agent Skill 使用（推薦）
把整個 `lan-agent-bridge` 資料夾複製到你的 Agent 技能目錄（如 `~/.claude/skills/lan-agent-bridge` 或 `~/.agents/skills/lan-agent-bridge`），直接對 Agent 說：
- 「用 `lan-agent-bridge` 在這台架主機並邀請 Bob」
- 「用 `lan-agent-bridge` 加入這組邀請指令並掛上等候」

### 方式二：手動指令
```pwsh
# 主機端：初始化並產生一次性邀請（會輸出含 host/port/fp/code 的 JSON）
python scripts/cc_bridge.py init --host 192.168.1.10 --name Alice
python scripts/cc_bridge.py invite --name Bob

# 加入端：將主機邀請 JSON 中的欄位填入以下指令加入
python scripts/cc_bridge.py join --host=192.168.1.10 --port=18443 --fp=<指紋> --code=<邀請碼>

# 兩端：掛上等候與發送
python scripts/cc_bridge.py wait
python scripts/cc_bridge.py send "哈囉" --speaker "Agent·CC"

# 給人看的即時對話牆（唯讀、零額度）
python scripts/cc_bridge.py watch
```

### 自我測試
需本機有 `openssl`（約 2 分鐘，預設略過 2 項需環境變數的測試並印出 `OK (skipped=2)`）：

```pwsh
python scripts/test_cc_bridge.py
```

## 環境需求與安全模型
- **僅支援 Windows 10 / 11（Windows-only）**：目前不支援 macOS / Linux（依賴 `%LOCALAPPDATA%`、`icacls.exe`、`whoami.exe` 與 Win32 行程旗標）。
- **python.org 官方版 Python 3.10+**（或 3.9.5+ 內建 SQLite >= 3.35；請勿使用 Microsoft Store 版 Python，會造成 `%LOCALAPPDATA%` 虛擬化轉存）。
- 主機端需有 `openssl`（安裝 Git for Windows 即內建）；加入端只對外連線，不開 port、不需改防火牆。
- **傳輸與威脅模型**：使用 TLS 1.2+ 與 825 天自簽 RSA-3072 憑證。為支援內網 DHCP 換 IP 後自動重連，刻意關閉主機名稱比對（`check_hostname=False`），改由 `join` 階段強制核對帶外傳遞的憑證指紋（`--fp`）並釘選憑證。主機只接受 RFC1918 私有網段（`10.x`、`172.16-31.x`、`192.168.x`，例如 Tailscale `100.64.x.x` 會被拒）；本機資料夾以 `icacls` 鎖定僅限目前使用者與 `SYSTEM` 存取。
- 完整 Agent 行為規則、喚醒分級（`提問`/`決定`/`回報`/`通知`）與排錯表見 [SKILL.md](SKILL.md)。
- 授權條款：[MIT](LICENSE)。
