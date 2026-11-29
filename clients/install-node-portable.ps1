# Installs the current Node.js LTS without admin rights into %USERPROFILE%\node and adds it to the user PATH.
# Needed only for Claude Desktop (mcp-remote). Run in PowerShell, then open a new PowerShell window.
$ProgressPreference = 'SilentlyContinue'
$all = (Invoke-RestMethod https://nodejs.org/dist/index.json)
$v = ($all | Where-Object { $_.lts } | Select-Object -First 1).version
"Version: $v"
Invoke-WebRequest "https://nodejs.org/dist/$v/node-$v-win-x64.zip" -OutFile "$env:TEMP\node.zip"
Expand-Archive "$env:TEMP\node.zip" "$env:USERPROFILE" -Force
Remove-Item "$env:USERPROFILE\node" -Recurse -Force -ErrorAction SilentlyContinue
Rename-Item "$env:USERPROFILE\node-$v-win-x64" "$env:USERPROFILE\node"
$p = [Environment]::GetEnvironmentVariable("Path","User")
if ($p -notlike "*$env:USERPROFILE\node*") {
  [Environment]::SetEnvironmentVariable("Path", "$p;$env:USERPROFILE\node", "User")
}
"Installed Node $v. Open a new PowerShell window and run: node -v"
