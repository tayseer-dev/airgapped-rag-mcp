# Connect Claude to the library

The MCP endpoint is `http://192.168.50.1:8765/mcp` (streamable HTTP, no login).

**Important:** claude.ai in a web browser and **custom connectors** connect from Anthropic's cloud, not from your laptop. They cannot reach a server on a private cable network. Use one of the options below.

## Option A: Claude Code (recommended)

### Install on Windows (no admin rights needed)

PowerShell:
```powershell
irm https://claude.ai/install.ps1 | iex
```
If the installer says that `C:\Users\<you>\.local\bin` is not in your PATH, add it:
```powershell
$p = [Environment]::GetEnvironmentVariable("Path","User"); [Environment]::SetEnvironmentVariable("Path", "$p;$env:USERPROFILE\.local\bin", "User")
```
Then open a new PowerShell window and run `claude --version`.

### Install on macOS or Linux

```bash
curl -fsSL https://claude.ai/install.sh | bash
```
For other install methods and requirements, see the official guide: https://code.claude.com/docs/en/setup

### Add the server (for all folders)

```
claude mcp add --scope user --transport http docs-rag http://192.168.50.1:8765/mcp
claude
```
In Claude Code, type `/mcp`. `docs-rag` must show **connected** with **3 tools**.
The line `SDK auth failed: Dynamic Client Registration rejected (HTTP 404)` is harmless: the server has no login. Do not select "Authenticate".

If you added it without `--scope user`, it works only in the folder where you ran the command. To fix it, run `claude mcp remove docs-rag`, then add it again with `--scope user`.

## Option B: Claude desktop app (local MCP bridge)

The app starts `mcp-remote` on your laptop, and `mcp-remote` connects to the server. This is **not** a custom connector.

1. **Install Node.js.** Without admin rights, run `clients/install-node-portable.ps1` in PowerShell. Then check with `node -v` in a new window.
2. **Turn on Developer Mode.** In the app menu (☰, or press Alt), go to **Help → Troubleshooting → Enable Developer Mode**.
3. **Edit the config.** Go to **Developer → Open Developer Config File** (not "App Config File"). Add the `mcpServers` block from `clients/claude_desktop_config.json`, and keep any existing keys. Example:
   ```json
   {
     "allowDevTools": true,
     "mcpServers": {
       "docs-rag": {
         "command": "C:\\Users\\YOUR_USER\\node\\npx.cmd",
         "args": ["-y", "mcp-remote", "http://192.168.50.1:8765/mcp", "--allow-http"]
       }
     }
   }
   ```
   On macOS or Linux, use `"command": "npx"`.
4. **Reload.** Go to **Developer → Reload MCP Configuration**. Open a new chat and check the **+** menu for `docs-rag`. The first start takes about 20–30 s, because `npx` downloads `mcp-remote`.
5. **If it does not appear,** check **Developer → Open MCP Log File**.

## Drop folder on macOS and Linux

- **macOS:** Finder → Go → Connect to Server → `smb://192.168.50.1/inbox`. Log in with the server user name and the Samba password.
- **Linux:** in the file manager, open `smb://192.168.50.1/inbox`, or mount it with `gio mount smb://192.168.50.1/inbox`.

The laptop gets its cable address by DHCP automatically on all systems.

## Prompt tips

- "Search my docs for …, cite document and pages."
- "Use only docs-rag, no web search. If the library has no evidence, say NOT FOUND."
- For exact terms: "Use must_contain = 'SC-200'."
- For context: "Read pages 120–125 of <document> with get_pages."
