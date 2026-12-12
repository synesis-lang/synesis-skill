# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
#
# Synesis assistant for OpenCode - installer and updater for Windows.
# Run it again at any time to update: it never touches research projects.
#
#   1. OpenCode Desktop (official channel: winget), if it is not installed
#   2. the Synesis kit: the skill, the "synesis" agent and the /synesis command
#   3. the Synesis tools (synesis, synesis-coder, synesis-help), with the skill's own installer
#   4. the AI model, chosen once (lab server, Ollama on this computer, or a cloud provider)
#   5. a "Synesis" shortcut on the desktop
#
# Released as instalar-synesis-windows.cmd (this script inside a .cmd, so a double-click runs it).
param(
    [string]$Kit = "https://github.com/synesis-lang/synesis-skill/releases/latest/download/synesis-kit-opencode.zip",
    [string]$ConfigDir = (Join-Path $HOME ".config\opencode"),
    [string]$ShortcutDir = [Environment]::GetFolderPath("Desktop"),
    [ValidateSet("ask", "lab", "ollama", "cloud", "keep")][string]$Model = "ask",
    [string]$ServerUrl = "",
    [switch]$SkipDesktop,
    [switch]$SkipTools
)
$ErrorActionPreference = "Stop"
$Utf8 = New-Object System.Text.UTF8Encoding $false
$DesktopExe = Join-Path $env:LOCALAPPDATA "Programs\ai.opencode.desktop\OpenCode.exe"
$Report = [ordered]@{}

function Write-Step($n, $text) { Write-Host ""; Write-Host "[$n/5] $text" -ForegroundColor Cyan }
function Write-Text($path, $text) { [System.IO.File]::WriteAllText($path, $text, $Utf8) }
function Get-SynesisPython($window) {
    # The Python of the Synesis tools (uv tool environment); "" when the tools are not installed.
    $uvCmd = Get-Command uv -ErrorAction SilentlyContinue
    if (-not $uvCmd) { return "" }
    $exe = if ($window) { "pythonw.exe" } else { "python.exe" }
    $p = Join-Path ((& $uvCmd.Source tool dir).Trim()) "synesis\Scripts\$exe"
    if (Test-Path $p) { return $p } else { return "" }
}

# ------------------------------------------------------------------ 1. OpenCode Desktop
Write-Step 1 "OpenCode Desktop"
if ($SkipDesktop) {
    $Report["opencode_desktop"] = "skipped"
} elseif (Test-Path $DesktopExe) {
    $Report["opencode_desktop"] = "already installed (it updates itself)"
    Write-Host "Already installed."
} elseif (Get-Command winget -ErrorAction SilentlyContinue) {
    Write-Host "Installing from the official channel (winget)..."
    winget install --id Anomaly.OpenCode.Desktop -e --accept-source-agreements --accept-package-agreements --silent
    $Report["opencode_desktop"] = if (Test-Path $DesktopExe) { "installed" } else { "winget finished; check the Start menu" }
} else {
    Write-Host "winget is not available. Opening the official download page: install OpenCode Desktop from it."
    Start-Process "https://opencode.ai/download"
    $Report["opencode_desktop"] = "install it from https://opencode.ai/download"
}

# ------------------------------------------------------------------ 2. Kit
Write-Step 2 "Synesis kit (skill, agent, /synesis command)"
$work = Join-Path ([System.IO.Path]::GetTempPath()) ("synesis-kit-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Path $work | Out-Null
try {
    if (Test-Path $Kit -PathType Container) {
        $kitRoot = (Resolve-Path $Kit).Path
    } else {
        $zip = Join-Path $work "kit.zip"
        if ($Kit -match "^https?://") {
            Write-Host "Downloading the latest kit..."
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Invoke-WebRequest -Uri $Kit -OutFile $zip -UseBasicParsing
        } else {
            Copy-Item $Kit $zip
        }
        Expand-Archive -Path $zip -DestinationPath (Join-Path $work "kit")
        $kitRoot = Join-Path $work "kit"
    }
    $skillSrc = Join-Path $kitRoot "skills\synesis"
    if (-not (Test-Path (Join-Path $skillSrc "SKILL.md"))) { throw "The kit has no skills\synesis\SKILL.md: $Kit" }
    $kitVersion = ""
    $vfile = Join-Path $kitRoot "version.json"
    if (Test-Path $vfile) { $kitVersion = (Get-Content $vfile -Raw | ConvertFrom-Json).version }

    foreach ($d in @($ConfigDir, "$ConfigDir\skills", "$ConfigDir\agents", "$ConfigDir\commands", "$ConfigDir\backup")) {
        if (-not (Test-Path $d)) { New-Item -ItemType Directory -Path $d | Out-Null }
    }
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"

    # The skill: replaced as a whole. A link (a developer's working copy) is left alone.
    $skillDst = Join-Path $ConfigDir "skills\synesis"
    $item = Get-Item $skillDst -ErrorAction SilentlyContinue
    if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        $Report["skill"] = "left as is: $skillDst is a link (developer copy)"
    } else {
        if ($item) { Remove-Item -Recurse -Force $skillDst }
        Copy-Item -Recurse $skillSrc $skillDst
        Get-ChildItem $skillDst -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
        $Report["skill"] = $skillDst
    }

    # Agent and command: ours; a changed copy is kept in backup\ before it is replaced.
    $lang = (Get-Culture).Name
    $langName = if (-not $lang) { "" } elseif ($lang -eq "pt-BR") { "Brazilian Portuguese" } else { [Globalization.CultureInfo]::GetCultureInfo($lang).EnglishName }
    foreach ($rel in @("agents\synesis.md", "commands\synesis.md")) {
        $src = Get-Content (Join-Path $kitRoot "opencode\$rel") -Raw
        if ($rel -like "agents*" -and $langName) {
            $src = $src.TrimEnd() + "`n`nUntil the researcher writes, talk in the language of this computer: $langName.`n"
        }
        $dst = Join-Path $ConfigDir $rel
        if ((Test-Path $dst) -and ((Get-Content $dst -Raw) -ne $src)) {
            Copy-Item $dst (Join-Path $ConfigDir ("backup\" + ($rel -replace "\\", "-") + ".$stamp"))
        }
        Write-Text $dst $src
    }
    $Report["agent_and_command"] = "$ConfigDir\agents, $ConfigDir\commands"
    $Report["kit_version"] = if ($kitVersion) { $kitVersion } else { "(no version.json)" }
    $template = Get-Content (Join-Path $kitRoot "opencode\opencode.jsonc") -Raw
} finally {
    Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
}

# ------------------------------------------------------------------ 3. Synesis tools
Write-Step 3 "Synesis tools (synesis, synesis-coder, synesis-help)"
if ($SkipTools) {
    $Report["tools"] = "skipped"
} else {
    $toolsInstaller = Join-Path $ConfigDir "skills\synesis\scripts\install.ps1"
    & powershell -NoProfile -ExecutionPolicy Bypass -File $toolsInstaller
    $Report["tools"] = if ($LASTEXITCODE -eq 0) { "installed (report above)" } else { "FAILED (exit $LASTEXITCODE): see above" }
}

# ------------------------------------------------------------------ 4. Model
Write-Step 4 "AI model"
$configFile = Join-Path $ConfigDir "opencode.jsonc"
$hasConfig = (Test-Path $configFile) -or (Test-Path (Join-Path $ConfigDir "opencode.json"))
# Settings this kit wrote and whose model line is still empty (for example, the server did not answer
# the first time): a new run completes them. Settings written by the researcher are never changed.
$marker = "  // SYNESIS-MODEL: the installer writes the chosen model in place of this line.`n"
function Test-HasModel($path) {
    # A "model" or "provider" key outside a comment: someone already chose a model there.
    if (-not (Test-Path $path)) { return $false }
    return [bool]((Get-Content $path -Raw) -match '(?m)^\s*"(model|provider)"\s*:')
}
$ownIncomplete = (Test-Path $configFile) -and ((Get-Content $configFile -Raw) -replace "\r\n", "`n").Contains($marker)
# If a model was set by hand (the marker line left in place), or in opencode.json next to it, the
# file is no longer ours to complete: in doubt, keep it as it is.
if ($ownIncomplete -and ((Test-HasModel $configFile) -or (Test-HasModel (Join-Path $ConfigDir "opencode.json")))) {
    $ownIncomplete = $false
}
$userConfig = $hasConfig -and -not $ownIncomplete

function Get-ServerModels($base) {
    $base = $base.TrimEnd("/") -replace "/v1$", ""
    try {
        $r = Invoke-RestMethod -Uri "$base/v1/models" -TimeoutSec 10
        return @($r.data | ForEach-Object { $_.id })
    } catch { return @() }
}

if ($Model -eq "keep" -or ($userConfig -and $Model -eq "ask")) {
    $Report["model"] = if ($userConfig) { "kept: $configFile already exists (change models in OpenCode)" } else { "not set" }
    if ($userConfig) { Write-Host "Your OpenCode settings already exist; the model stays as it is." }
} else {
    if ($Model -eq "ask") {
        Write-Host "Which AI model will the assistant use?"
        Write-Host "  1. A server of my lab or university (llama.cpp or Ollama)"
        Write-Host "  2. Ollama on this computer"
        Write-Host "  3. A cloud provider (paid; chosen inside OpenCode)"
        $c = Read-Host "Type 1, 2 or 3"
        $Model = @{ "1" = "lab"; "2" = "ollama"; "3" = "cloud" }[$c.Trim()]
        if (-not $Model) { $Model = "cloud" }
    }
    $block = ""
    if ($Model -eq "lab" -or $Model -eq "ollama") {
        if ($Model -eq "ollama") { $ServerUrl = "http://localhost:11434" }
        elseif (-not $ServerUrl) { $ServerUrl = Read-Host "Server address (for example http://192.168.0.10:8080)" }
        $base = $ServerUrl.TrimEnd("/") -replace "/v1$", ""
        $models = @(Get-ServerModels $base)  # @() keeps one model a list, not a string
        if ($models.Count -eq 0) {
            Write-Host "The server did not answer at $base/v1/models. Check the address and run this installer again." -ForegroundColor Yellow
            $Report["model"] = "not set: no answer from $base"
        } else {
            $pick = $models[0]
            if ($models.Count -gt 1 -and [Environment]::UserInteractive) {
                for ($i = 0; $i -lt $models.Count; $i++) { Write-Host ("  {0}. {1}" -f ($i + 1), $models[$i]) }
                $n = Read-Host "Model number (Enter = 1)"
                if ($n -match "^\d+$" -and [int]$n -ge 1 -and [int]$n -le $models.Count) { $pick = $models[[int]$n - 1] }
            }
            $name = if ($Model -eq "ollama") { "ollama" } else { "lab" }
            $block = @"
  "provider": {
    "$name": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "$(if ($name -eq 'ollama') { 'Ollama (this computer)' } else { 'Lab server' })",
      "options": { "baseURL": "$base/v1" },
      "models": { "$pick": { "name": "$pick", "tool_call": true } }
    }
  },
  "model": "$name/$pick",
"@
            $Report["model"] = "$name/$pick at $base"
            # Listing models only shows the server is up: check tool calls (assistant) and JSON (coder).
            $py = Get-SynesisPython $false
            $skpy = Join-Path $ConfigDir "skills\synesis\scripts\sk.py"
            if ($py -and (Test-Path $skpy)) {
                Write-Host "Checking that this model can work as the assistant and as the coder..."
                & $py $skpy check-model $base --model $pick
                $Report["model_check"] = if ($LASTEXITCODE -eq 0) { "passed (tool calls and JSON answers)" } else { "FAILED: see the lines above; the assistant may not work with this model" }
            }
        }
    } else {
        $Report["model"] = "cloud: in OpenCode, open Settings > Providers and sign in or paste the key there"
    }
    if (-not $hasConfig -or $ownIncomplete) {
        # A new file comes from the kit's template; an incomplete one of ours keeps what it has.
        $text = if ($ownIncomplete) { Get-Content $configFile -Raw } else { $template }
        $text = $text -replace "\r\n", "`n"
        if ($block) { $text = $text.Replace($marker, $block.Replace("`r`n", "`n") + "`n") }
        Write-Text $configFile $text
        $Report["settings"] = $configFile
    } elseif ($block) {
        Write-Host "Your OpenCode settings already exist, so they were not changed. To use this model, add to $configFile :" -ForegroundColor Yellow
        Write-Host $block
    }
}

# ------------------------------------------------------------------ 5. Shortcut
Write-Step 5 "Desktop shortcut"
if ((Test-Path $DesktopExe) -and $ShortcutDir) {
    $ws = New-Object -ComObject WScript.Shell
    $lnk = $ws.CreateShortcut((Join-Path $ShortcutDir "Synesis.lnk"))
    # Through "sk.py desktop" (no console window), so graph secrets reach OpenCode from the
    # system's credential store; straight to OpenCode if the Synesis tools are not there.
    $pythonw = Get-SynesisPython $true
    $skpy = Join-Path $ConfigDir "skills\synesis\scripts\sk.py"
    if ($pythonw -and (Test-Path $pythonw) -and (Test-Path $skpy)) {
        $lnk.TargetPath = $pythonw
        $cfgArg = if ($ConfigDir -ne (Join-Path $HOME ".config\opencode")) { " --config-dir `"$ConfigDir`"" } else { "" }
        $lnk.Arguments = "`"$skpy`" desktop$cfgArg"
    } else {
        $lnk.TargetPath = $DesktopExe
    }
    $lnk.WorkingDirectory = [Environment]::GetFolderPath("MyDocuments")
    $lnk.IconLocation = "$DesktopExe,0"
    $lnk.Description = "Synesis assistant (OpenCode)"
    $lnk.Save()
    $Report["shortcut"] = Join-Path $ShortcutDir "Synesis.lnk"
} else {
    $Report["shortcut"] = "not created (OpenCode Desktop not found)"
}

Write-Host ""
Write-Host "SYNESIS ASSISTANT INSTALL REPORT" -ForegroundColor Green
$Report.GetEnumerator() | ForEach-Object { Write-Host ("{0,-18} {1}" -f $_.Key, $_.Value) }
Write-Host ""
Write-Host "Next: open 'Synesis' on the desktop, choose your research folder and type /synesis"
Write-Host "To update later, run this installer again."
