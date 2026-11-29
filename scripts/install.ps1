# ─────────────────────────────────────────────────────────────
#  KageBot kurulum betiği · Windows 10/11 (PowerShell)
#  irm https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.ps1 | iex
#
#  Ne yapar:
#   1. Python 3.9+ var mı bakar; yoksa winget ile kurar
#   2. Son sürümü GitHub'dan indirir      → %LOCALAPPDATA%\KageBot\app
#   3. Masaüstü + Başlat menüsü kısayolu ekler (KageBot)
#  Verilerin (haberler, ayarlar) %APPDATA%\KageBot içinde kalır; tekrar çalıştırmak güvenli günceller.
#  Yönetici yetkisi gerekmez.
# ─────────────────────────────────────────────────────────────
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # indirmeyi çok hızlandırır
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Repo   = "basriakkaya/kagebot"
$Branch = if ($env:KAGEBOT_BRANCH) { $env:KAGEBOT_BRANCH } else { "main" }
$Dest   = Join-Path $env:LOCALAPPDATA "KageBot"
$App    = Join-Path $Dest "app"
$ZipUrl = if ($env:KAGEBOT_ZIP_URL) { $env:KAGEBOT_ZIP_URL } else { "https://github.com/$Repo/archive/refs/heads/$Branch.zip" }

function Say($m) { Write-Host "▸ $m" -ForegroundColor Red }
function Ok($m)  { Write-Host "✓ $m" -ForegroundColor Green }

Write-Host ""
Write-Host "  KAGEBOT · kurulum" -ForegroundColor Red
Write-Host "  yerel siber güvenlik haber terminali" -ForegroundColor DarkGray
Write-Host ""

# ── 1. Python ──
function Find-Python {
    foreach ($c in @(@("py", "-3"), @("python"), @("python3"))) {
        $exe = $c[0]; $args_ = @($c | Select-Object -Skip 1)
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        try {
            $ok = & $exe @args_ -c "import sys; print(1 if sys.version_info >= (3, 9) else 0)" 2>$null
            if ($ok -eq "1") {
                $path = & $exe @args_ -c "import sys; print(sys.executable)"
                if ($path -and ($path -notmatch "WindowsApps")) { return $path.Trim() }
            }
        } catch { }
    }
    return $null
}

$Py = Find-Python
if (-not $Py) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Say "Python bulunamadı, winget ile kuruluyor (bir onay penceresi çıkarsa 'Evet' de)…"
        winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements --silent | Out-Null
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
        $Py = Find-Python
    }
    if (-not $Py) {
        Say "Python otomatik kurulamadı. https://www.python.org/downloads/ adresinden kur"
        Say "(kurulumda 'Add python.exe to PATH' kutusunu işaretle), sonra bu komutu tekrar çalıştır."
        return
    }
}
Ok ("Python: " + (& $Py --version))

# ── 2. indir ──
Say "KageBot indiriliyor ($Branch)…"
$Tmp = Join-Path ([IO.Path]::GetTempPath()) ("kagebot-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Tmp | Out-Null
try {
    $Zip = Join-Path $Tmp "kagebot.zip"
    Invoke-WebRequest -UseBasicParsing $ZipUrl -OutFile $Zip
    Expand-Archive -Path $Zip -DestinationPath (Join-Path $Tmp "x") -Force
    $Src = Get-ChildItem (Join-Path $Tmp "x") -Directory | Select-Object -First 1
    if (-not (Test-Path (Join-Path $Src.FullName "kagebot\__main__.py"))) { throw "İndirilen paket beklenen yapıda değil." }
    New-Item -ItemType Directory -Force -Path $Dest | Out-Null
    if (Test-Path $App) { Remove-Item -Recurse -Force $App }
    Move-Item $Src.FullName $App
} finally {
    Remove-Item -Recurse -Force $Tmp -ErrorAction SilentlyContinue
}
$Ver = & $Py -c "import sys; sys.path.insert(0, r'$App'); import kagebot; print(kagebot.__version__)"
Ok "KageBot v$Ver kuruldu → $App"

# ── 3. başlatıcı + kısayollar ──
$Launcher = Join-Path $Dest "KageBot.cmd"
@"
@echo off
chcp 65001 >nul
title KageBot
cd /d "$App"
"$Py" -m kagebot %*
if errorlevel 1 pause
"@ | Set-Content -Path $Launcher -Encoding ASCII

$Shell = New-Object -ComObject WScript.Shell
$Icon  = (Get-Command $Py).Source
foreach ($dir in @([Environment]::GetFolderPath("Desktop"), (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"))) {
    $lnk = $Shell.CreateShortcut((Join-Path $dir "KageBot.lnk"))
    $lnk.TargetPath = $Launcher
    $lnk.WorkingDirectory = $App
    $lnk.IconLocation = "$Icon,0"
    $lnk.WindowStyle = 7          # küçültülmüş başlar; arayüz tarayıcıda açılır
    $lnk.Description = "KageBot · yerel siber güvenlik haber terminali"
    $lnk.Save()
}
Ok "Masaüstü ve Başlat menüsü kısayolu eklendi (KageBot)"

Write-Host ""
Write-Host "  Hazır. Masaüstündeki KageBot kısayoluna çift tıkla." -ForegroundColor Green
Write-Host "  Arayüz: http://127.0.0.1:1337"
Write-Host ""
if ($env:KAGEBOT_NO_START -ne "1") {
    $ans = Read-Host "Şimdi başlatılsın mı? [E/h]"
    if ($ans -notmatch '^(h|H|n|N)') { Start-Process -FilePath $Launcher -WindowStyle Minimized }
}
