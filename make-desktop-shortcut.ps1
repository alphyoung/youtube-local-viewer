# Run once: right-click > Run with PowerShell. Creates a desktop shortcut with
# the app icon AND a custom AppUserModelID, so pinning it to the taskbar shows
# our icon instead of Chrome's.
# If PowerShell blocks scripts, run this instead in a PowerShell window:
#   powershell -ExecutionPolicy Bypass -File "make-desktop-shortcut.ps1"
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

# Resolve an interpreter to run the creator script. python.exe shows output;
# pythonw.exe works too but runs silently. A bare name is fine here -- the
# resulting .lnk stores an absolute target resolved by the Python script.
$py = $null
foreach ($name in @('python.exe', 'pythonw.exe')) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($cmd) { $py = $cmd.Source; break }
}
if (-not $py) {
    Write-Error 'Python 3 not found on PATH. Install it from python.org and re-run.'
    exit 1
}

& $py (Join-Path $root 'make-desktop-shortcut.pyw')
