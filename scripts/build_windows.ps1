<#
.SYNOPSIS
    Builds the portable Windows x64 distribution of WE Quota Monitor (PyInstaller --onedir).

.DESCRIPTION
    By default (and when -BuildOnly is passed), this script ONLY writes inside the local
    repository's build/ and dist/ directories, producing:
      - dist\WEMonitor\WEMonitor.exe
      - dist\WEMonitor-Windows-x64.zip

    It NEVER stops running WEMonitor processes and NEVER touches %LOCALAPPDATA%\Programs\WEMonitor
    unless -Install is explicitly specified.

.PARAMETER BuildOnly
    Explicitly enforces portable local-only build into build/ and dist/ (default behavior).

.PARAMETER Install
    Opt-in local installation to %LOCALAPPDATA%\Programs\WEMonitor with Start Menu and Desktop shortcuts.
#>
[CmdletBinding()]
param(
    [switch]$BuildOnly,
    [switch]$Install
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ($BuildOnly -and $Install) {
    throw "Cannot combine -BuildOnly and -Install. Pass -BuildOnly for portable build or -Install for local installation."
}

$ShouldInstall = [bool]$Install -and (-not $BuildOnly)
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

Push-Location $RepoRoot
try {
    $env:PYTHONPATH = "src"
    $env:PYTHONUTF8 = "1"

    $BuildDir = Join-Path $RepoRoot "build"
    $DistDir = Join-Path $RepoRoot "dist"
    $DistAppDir = Join-Path $DistDir "WEMonitor"
    $ZipPath = Join-Path $DistDir "WEMonitor-Windows-x64.zip"
    $IconDir = Join-Path $BuildDir "icons"

    if (Test-Path -LiteralPath $DistAppDir) {
        Remove-Item -LiteralPath $DistAppDir -Recurse -Force
    }
    if (Test-Path -LiteralPath $ZipPath) {
        Remove-Item -LiteralPath $ZipPath -Force
    }
    New-Item -ItemType Directory -Force -Path $IconDir | Out-Null
    New-Item -ItemType Directory -Force -Path $DistDir | Out-Null

    Write-Host "==> Generating application icons..."
    $env:PYTHONPATH = "src"; python -c "from pathlib import Path; from we_monitor.icon_gen import write_icons; write_icons(Path('build/icons'))"
    if ($LASTEXITCODE -ne 0) {
        throw "Icon generation failed with exit code $LASTEXITCODE."
    }

    $SrcDir = Join-Path $RepoRoot "src"
    $AssetsDir = Join-Path $SrcDir "we_monitor\assets"
    $WorkDir = Join-Path $BuildDir "pyinstaller"
    $EntryScript = Join-Path $RepoRoot "scripts\pyinstaller_entry.py"

    $PyInstallerArgs = @(
        "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name", "WEMonitor",
        "--paths", $SrcDir,
        "--distpath", $DistDir,
        "--workpath", $WorkDir,
        "--specpath", $BuildDir,
        "--add-data", "$AssetsDir;we_monitor/assets",
        "--collect-submodules", "we_monitor",
        "--exclude-module", "pytest",
        "--exclude-module", "ruff",
        "--exclude-module", "playwright",
        "--exclude-module", "numpy",
        "--exclude-module", "scipy",
        "--exclude-module", "pandas",
        "--exclude-module", "matplotlib",
        "--exclude-module", "torch",
        "--exclude-module", "onnxruntime",
        "--exclude-module", "fastembed",
        "--exclude-module", "IPython"
    )

    $IcoFile = Get-ChildItem -Path $IconDir -Filter "*.ico" -File -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -ne $IcoFile) {
        Write-Host "==> Using generated icon: $($IcoFile.Name)"
        $PyInstallerArgs += @("--icon", $IcoFile.FullName)
    }

    $PyInstallerArgs += $EntryScript

    Write-Host "==> Running PyInstaller portable build..."
    & python @PyInstallerArgs
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE."
    }

    $BuiltExe = Join-Path $DistAppDir "WEMonitor.exe"
    if (-not (Test-Path -LiteralPath $BuiltExe)) {
        throw "Build failed: expected executable not found at $BuiltExe."
    }

    Write-Host "==> Creating portable archive dist\WEMonitor-Windows-x64.zip..."
    Compress-Archive -Path $DistAppDir -DestinationPath $ZipPath -CompressionLevel Optimal -Force
    if (-not (Test-Path -LiteralPath $ZipPath)) {
        throw "Archive creation failed: expected zip not found at $ZipPath."
    }

    $ZipSizeMb = [Math]::Round(((Get-Item -LiteralPath $ZipPath).Length / 1MB), 2)
    Write-Host "==> Portable build complete: $BuiltExe and $ZipPath ($ZipSizeMb MB)"

    if ($ShouldInstall) {
        $InstallDir = Join-Path $env:LOCALAPPDATA "Programs\WEMonitor"
        Write-Host "==> Installing WE Monitor to $InstallDir (-Install requested)..."

        Get-Process -Name "WEMonitor" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 600

        if (Test-Path -LiteralPath $InstallDir) {
            Remove-Item -LiteralPath $InstallDir -Recurse -Force
        }
        New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
        Copy-Item -Path (Join-Path $DistAppDir "*") -Destination $InstallDir -Recurse -Force

        $InstalledExe = Join-Path $InstallDir "WEMonitor.exe"
        $WshShell = New-Object -ComObject WScript.Shell

        $StartMenuDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
        foreach ($ShortcutDir in @($StartMenuDir, [Environment]::GetFolderPath("Desktop"))) {
            if ($ShortcutDir -and (Test-Path -LiteralPath $ShortcutDir)) {
                $ShortcutPath = Join-Path $ShortcutDir "WE Monitor.lnk"
                $Shortcut = $WshShell.CreateShortcut($ShortcutPath)
                $Shortcut.TargetPath = $InstalledExe
                $Shortcut.WorkingDirectory = $InstallDir
                $Shortcut.IconLocation = "$InstalledExe,0"
                $Shortcut.Description = "WE Quota Monitor - Local WE Quota & Huawei Router Dashboard"
                $Shortcut.Save()
            }
        }
        Write-Host "==> Local installation complete: $InstalledExe"
    }
}
finally {
    Pop-Location
}
