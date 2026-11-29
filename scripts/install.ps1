# -----------------------------------------------------------------------------
#  KageBot kurulum betigi - Windows 10/11 (PowerShell 5.1 ve 7+)
#  irm https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.ps1 | iex
#
#  Ne yapar:
#   1. Python 3.9+ var mi bakar; yoksa winget ile kullanici kapsaminda kurar
#   2. Son SURUMU (GitHub Releases) indirir, SHA-256 ozetini dogrular -> %LOCALAPPDATA%\KageBot\app
#      (gh kuruluysa ve oturum aciksa Sigstore kaynak kanitini da dogrular)
#   3. Masaustu + Baslat menusu kisayolu ekler (KageBot)
#  Veriler (haberler, ayarlar) %APPDATA%\KageBot icinde kalir; tekrar calistirmak guvenle gunceller.
#  Yonetici yetkisi gerekmez.
#
#  NOT: Bu dosya bilerek yalnizca ASCII karakter icerir. Windows PowerShell 5.1 betigi
#  yanlis kod sayfasiyla okursa Turkce/Unicode karakterler tirnak isaretine donusup
#  betigi bozabilir.
# -----------------------------------------------------------------------------
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # Invoke-WebRequest'i cok hizlandirir
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch { }

$Repo   = "basriakkaya/kagebot"
$Dest   = Join-Path $env:LOCALAPPDATA "KageBot"
$App    = Join-Path $Dest "app"
# Varsayilan: en son yayimlanmis surum. Belirli surum: $env:KAGEBOT_VERSION="3.2.0"
# Gelistirme dali (dogrulanmaz, onerilmez): $env:KAGEBOT_BRANCH="main"
if ($env:KAGEBOT_BRANCH) {
    $ZipUrl = "https://github.com/$Repo/archive/refs/heads/$($env:KAGEBOT_BRANCH).zip"; $SumsUrl = $null; $What = "dal: $($env:KAGEBOT_BRANCH)"
} elseif ($env:KAGEBOT_VERSION) {
    $V = $env:KAGEBOT_VERSION.TrimStart("v"); $Base = "https://github.com/$Repo/releases/download/v$V"
    $ZipUrl = "$Base/kagebot.zip"; $SumsUrl = "$Base/SHA256SUMS"; $What = "v$V"
} else {
    $Base = "https://github.com/$Repo/releases/latest/download"
    $ZipUrl = "$Base/kagebot.zip"; $SumsUrl = "$Base/SHA256SUMS"; $What = "son surum"
}

function Say($m)  { Write-Host "> $m" -ForegroundColor Red }
function Ok($m)   { Write-Host "[OK] $m" -ForegroundColor Green }
function Fail($m) { Write-Host "[X] $m" -ForegroundColor Red }

# Yolu, kullanici adindaki Turkce karakterlerden etkilenmeyecek sekilde ortam degiskeniyle yazar:
# C:\Users\Basri\AppData\Local\... -> %LOCALAPPDATA%\...
function To-EnvPath([string]$p) {
    foreach ($v in @("LOCALAPPDATA", "APPDATA", "USERPROFILE")) {
        $base = [Environment]::GetEnvironmentVariable($v)
        if ($base -and $p.StartsWith($base, [StringComparison]::OrdinalIgnoreCase)) {
            return "%$v%" + $p.Substring($base.Length)
        }
    }
    return $p
}

Write-Host ""
Write-Host "  KAGEBOT - kurulum" -ForegroundColor Red
Write-Host "  yerel siber guvenlik haber terminali" -ForegroundColor DarkGray
Write-Host ""

# ---- 1. Python ---------------------------------------------------------------
function Find-Python {
    $candidates = New-Object System.Collections.ArrayList
    [void]$candidates.Add(@{ Exe = "py";      Args = @("-3") })
    [void]$candidates.Add(@{ Exe = "python";  Args = @() })
    [void]$candidates.Add(@{ Exe = "python3"; Args = @() })
    foreach ($c in $candidates) {
        if (-not (Get-Command $c.Exe -ErrorAction SilentlyContinue)) { continue }
        try {
            $a = $c.Args
            $out = & $c.Exe @a -c "import sys; print(sys.executable if sys.version_info >= (3, 9) else '')" 2>$null
            $path = ("$out").Trim()
            # Microsoft Store'un sahte "python" kisayolu (WindowsApps) gercek Python degildir
            if ($path -and ($path -notmatch "\\WindowsApps\\") -and (Test-Path $path)) { return $path }
        } catch { }
    }
    return $null
}

$Py = Find-Python
if (-not $Py) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Say "Python bulunamadi, winget ile kuruluyor (onay penceresi cikarsa 'Evet' de)..."
        try {
            winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements --silent | Out-Null
        } catch { }
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
        $Py = Find-Python
        if (-not $Py) {
            # winget yeni kurulumu PATH'e henuz yansitmamis olabilir: bilinen konuma bak
            $guess = Get-ChildItem (Join-Path $env:LOCALAPPDATA "Programs\Python") -Filter python.exe -Recurse -ErrorAction SilentlyContinue |
                     Where-Object { $_.FullName -notmatch "\\Scripts\\" } | Sort-Object FullName -Descending | Select-Object -First 1
            if ($guess) { $Py = $guess.FullName }
        }
    }
    if (-not $Py) {
        Fail "Python otomatik kurulamadi."
        Say  "https://www.python.org/downloads/ adresinden Python kur ('Add python.exe to PATH' kutusunu isaretle),"
        Say  "sonra bu komutu tekrar calistir."
        return
    }
}
Ok ("Python: " + (& $Py --version 2>&1) + "  (" + $Py + ")")

# ---- 2. indir ----------------------------------------------------------------
Say "KageBot indiriliyor ($What)..."
$Tmp = Join-Path ([IO.Path]::GetTempPath()) ("kagebot-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Tmp | Out-Null
try {
    $Zip = Join-Path $Tmp "kagebot.zip"
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $ZipUrl -OutFile $Zip
    } catch {
        Fail "Indirme basarisiz: $($_.Exception.Message)"
        Say  "Internet baglantini kontrol et ve tekrar dene."
        return
    }
    # ---- butunluk: SHA-256 (+ varsa Sigstore kaynak kaniti) ----
    if ($SumsUrl) {
        $Sums = Join-Path $Tmp "SHA256SUMS"
        try { Invoke-WebRequest -UseBasicParsing -Uri $SumsUrl -OutFile $Sums }
        catch { Fail "Ozet dosyasi (SHA256SUMS) indirilemedi: $($_.Exception.Message)"; return }
        $want = (Get-Content $Sums | Where-Object { $_ -match "kagebot\.zip\s*$" } | Select-Object -First 1)
        $want = if ($want) { ($want -split "\s+")[0].ToLower() } else { "" }
        $got  = (Get-FileHash -Algorithm SHA256 -Path $Zip).Hash.ToLower()
        if (-not $want -or $got -ne $want) {
            Fail "SHA-256 dogrulamasi BASARISIZ: paket degistirilmis olabilir, kurulum durduruldu."
            return
        }
        Ok "SHA-256 dogrulandi"
        if (Get-Command gh -ErrorAction SilentlyContinue) {
            # PS 5.1: yerel komutun stderr'i + ErrorActionPreference=Stop istisna firlatabilir -> gecici olarak gevset
            $eap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
            try {
                $null = & gh auth status 2>&1; $authed = ($LASTEXITCODE -eq 0)
                if ($authed) { $null = & gh attestation verify $Zip -R $Repo 2>&1; $attOk = ($LASTEXITCODE -eq 0) }
            } catch { $authed = $false } finally { $ErrorActionPreference = $eap }
            if ($authed) {
                if (-not $attOk) { Fail "Kaynak kaniti dogrulanamadi: paket bu depodan derlenmemis olabilir."; return }
                Ok "Kaynak kaniti dogrulandi (GitHub Actions, $Repo)"
            }
        }
    } else {
        Say "Uyari: gelistirme dali kuruluyor; paket dogrulanmadi."
    }
    Expand-Archive -Path $Zip -DestinationPath (Join-Path $Tmp "x") -Force
    $Src = Get-ChildItem (Join-Path $Tmp "x") -Directory | Select-Object -First 1
    if (-not $Src -or -not (Test-Path (Join-Path $Src.FullName "kagebot\__main__.py"))) {
        Fail "Indirilen paket beklenen yapida degil."
        return
    }
    New-Item -ItemType Directory -Force -Path $Dest | Out-Null
    if (Test-Path $App) {
        try { Remove-Item -Recurse -Force $App }
        catch { Fail "Eski surum silinemedi. Calisan bir KageBot penceresi varsa kapatip tekrar dene."; return }
    }
    Move-Item $Src.FullName $App
} finally {
    Remove-Item -Recurse -Force $Tmp -ErrorAction SilentlyContinue
}

# kurulan paketin calistigini dogrula
# (PS 5.1'de stderr + ErrorActionPreference=Stop istisna firlatir; bu yuzden try/catch)
$Ver = $null
try {
    $Ver = (& $Py -c "import sys; sys.path.insert(0, sys.argv[1]); import kagebot; print(kagebot.__version__)" $App 2>$null | Out-String).Trim()
} catch { }
if (-not $Ver -or $LASTEXITCODE -ne 0) { Fail "KageBot paketi yuklenemedi. Python surumu: $(& $Py --version)"; return }
Ok "KageBot v$Ver kuruldu -> $App"

# uygulamanin gercekten acilabildigini dogrula (eksik dosya, veritabani, kaynak listesi)
$Check = $null
Push-Location $App
try { $Check = (& $Py -m kagebot --check 2>$null | Out-String).Trim() } catch { } finally { Pop-Location }
if ($LASTEXITCODE -ne 0 -or -not $Check) { Fail "Kurulum dogrulanamadi: $Check"; return }
Ok $Check

# ---- 3. baslatici + kisayollar -------------------------------------------------
# .cmd dosyasi ASCII kalir: yollar %LOCALAPPDATA% gibi degiskenlerle yazilir
$Launcher = Join-Path $Dest "KageBot.cmd"
$PyEnv  = To-EnvPath $Py
$AppEnv = To-EnvPath $App
# arguman yoksa on planda calisir (kisayol); "kagebot ac/kapat/durum" gibi komutlar terminalden
$cmd = @(
    "@echo off",
    "setlocal",
    "chcp 65001 >nul",
    "if `"%~1`"==`"`" title KageBot (kapatirsan KageBot durur)",
    "pushd `"$AppEnv`"",
    "`"$PyEnv`" -m kagebot %*",
    "set `"KB_RC=%ERRORLEVEL%`"",
    "popd",
    "if `"%~1`"==`"`" if not `"%KB_RC%`"==`"0`" pause",
    "exit /b %KB_RC%"
) -join "`r`n"
[IO.File]::WriteAllText($Launcher, $cmd + "`r`n", (New-Object Text.ASCIIEncoding))
# kisa hali: kage ac / kage kapat / kage help
[IO.File]::WriteAllText((Join-Path $Dest "kage.cmd"), "@call `"%~dp0KageBot.cmd`" %*`r`n", (New-Object Text.ASCIIEncoding))

# "kagebot" komutu her yeni terminalde calissin: baslatici klasorunu kullanici PATH'ine ekle
try {
    $UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $parts = @(); if ($UserPath) { $parts = $UserPath.Split(";") | Where-Object { $_ } }
    $has = $parts | Where-Object { [Environment]::ExpandEnvironmentVariables($_).TrimEnd("\") -ieq $Dest.TrimEnd("\") }
    if (-not $has) {
        [Environment]::SetEnvironmentVariable("Path", (($parts + $Dest) -join ";"), "User")
    }
    if (($env:Path.Split(";") | Where-Object { $_.TrimEnd("\") -ieq $Dest.TrimEnd("\") }).Count -eq 0) { $env:Path += ";$Dest" }
    Ok "Terminal komutu eklendi: kagebot (kisa hali: kage). Yardim: kagebot help"
} catch {
    Say "PATH guncellenemedi ($($_.Exception.Message)). Komutu tam yoluyla calistir: $Launcher"
}

try {
    $Shell = New-Object -ComObject WScript.Shell
    $targets = @([Environment]::GetFolderPath("Desktop"), (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"))
    foreach ($dir in $targets) {
        if (-not $dir -or -not (Test-Path $dir)) { continue }
        $lnk = $Shell.CreateShortcut((Join-Path $dir "KageBot.lnk"))
        $lnk.TargetPath = $Launcher
        $lnk.WorkingDirectory = $App
        $lnk.IconLocation = "$Py,0"
        $lnk.WindowStyle = 7          # kucultulmus baslar; arayuz tarayicida acilir
        $lnk.Description = "KageBot - yerel siber guvenlik haber terminali"
        $lnk.Save()
    }
    Ok "Masaustu ve Baslat menusu kisayolu eklendi (KageBot)"
} catch {
    Say "Kisayol olusturulamadi ($($_.Exception.Message)). Baslatmak icin: $Launcher"
}

Write-Host ""
Write-Host "  Hazir. Masaustundeki KageBot kisayoluna cift tikla" -ForegroundColor Green
Write-Host "  ya da yeni bir terminalde:  kage ac   /   kage kapat   /   kage durum   /   kage help"
Write-Host "  Arayuz: http://127.0.0.1:1337"
Write-Host ""
if ($env:KAGEBOT_NO_START -ne "1") {
    $ans = Read-Host "Simdi baslatilsin mi? [E/h]"
    if ($ans -notmatch '^(h|H|n|N)') { Start-Process -FilePath $Launcher -WindowStyle Minimized }
}
