<#
.SYNOPSIS
  Install atjournal and paper-search-mcp for Claude Desktop on Windows.

.DESCRIPTION
  Run it by double-clicking install\pasang.bat, or from PowerShell:
    powershell -ExecutionPolicy Bypass -File install\install-windows.ps1 [-Email you@example.com] [-OpenAlexKey KEY] [-SemanticScholarKey KEY] [-DoajKey KEY] [-SjrCsv path\to\scimagojr.csv]

  Steps: install uv (if missing), install paper-search-mcp and atjournal as uv
  tools, import the SCImago (Scopus) CSV, then register both MCP servers in
  Claude Desktop's config (other settings are kept and a backup is made).
  Safe to run again, for example after downloading a newer atjournal.

  This file is plain ASCII on purpose: Windows PowerShell 5.1 reads scripts
  without a BOM in the legacy code page.
#>
param(
    [string]$Email = "",
    [string]$OpenAlexKey = "",
    [string]$SemanticScholarKey = "",
    [string]$DoajKey = "",
    [string]$SjrCsv = ""
)

$ErrorActionPreference = "Stop"
$PaperSearchVersion = "0.1.4"
$PythonVersion = "3.12"
$ProjectDir = Split-Path -Parent $PSScriptRoot

function Write-Step([int]$Number, [string]$Text) {
    Write-Host ""
    Write-Host "[$Number/6] $Text" -ForegroundColor Cyan
}

function Stop-WithError([string]$Text) {
    Write-Host ""
    Write-Host "GAGAL: $Text" -ForegroundColor Red
    Write-Host "Foto/salin pesan di atas dan kirim ke pembuat atjournal." -ForegroundColor Red
    exit 1
}

function Get-ClaudeDesktop {
    # Claude Desktop runs as claude.exe from %LOCALAPPDATA%\AnthropicClaude (installer)
    # or from WindowsApps (Microsoft Store). Claude Code is also claude.exe, so match the path.
    Get-Process -Name "claude" -ErrorAction SilentlyContinue | Where-Object {
        $_.Path -and ($_.Path -like "*\AnthropicClaude\*" -or $_.Path -like "*\WindowsApps\Claude*")
    }
}

if (-not (Test-Path (Join-Path $ProjectDir "pyproject.toml"))) {
    Stop-WithError "Folder proyek atjournal tidak ditemukan di $ProjectDir. Jalankan pasang.bat dari dalam folder install milik atjournal."
}

Write-Host "Pemasangan atjournal untuk Claude Desktop" -ForegroundColor Green
Write-Host "Folder proyek: $ProjectDir"

# 1. uv: installs Python and both tools without touching any system Python.
Write-Step 1 "Memeriksa uv (pemasang Python)"
$uv = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uv) {
    Write-Host "uv belum ada, memasang dari https://astral.sh/uv ..."
    powershell -NoProfile -ExecutionPolicy ByPass -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072; irm https://astral.sh/uv/install.ps1 | iex"
    if ($LASTEXITCODE -ne 0) { Stop-WithError "uv tidak bisa dipasang. Periksa koneksi internet, lalu jalankan pasang.bat lagi." }
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
    $uv = Get-Command uv -ErrorAction SilentlyContinue
    if (-not $uv) { Stop-WithError "uv sudah dipasang tetapi belum terbaca. Tutup jendela ini, lalu jalankan pasang.bat sekali lagi." }
}
$UvExe = $uv.Source
Write-Host "uv: $UvExe"

# 2. paper-search-mcp 0.1.4 does not start under mcp 2.x, hence the pin.
Write-Step 2 "Memasang paper-search-mcp (mesin pencari artikel)"
& $UvExe tool install --force --python $PythonVersion "paper-search-mcp==$PaperSearchVersion" --with "mcp<2"
if ($LASTEXITCODE -ne 0) { Stop-WithError "paper-search-mcp tidak bisa dipasang." }

# 3. atjournal from this folder. --reinstall rebuilds it even if only the code changed.
Write-Step 3 "Memasang atjournal (verifikasi dan label SINTA/Scopus)"
& $UvExe tool install --force --reinstall --python $PythonVersion "$ProjectDir"
if ($LASTEXITCODE -ne 0) { Stop-WithError "atjournal tidak bisa dipasang." }

$BinDir = (& $UvExe tool dir --bin | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or -not $BinDir) { Stop-WithError "Folder program uv tidak ditemukan." }
$env:Path = "$BinDir;$env:Path"
Write-Host "Program terpasang di: $BinDir"

# 4. Scopus quartiles come from the SCImago CSV, downloaded by hand from scimagojr.com.
Write-Step 4 "Mengimpor data Scopus (SCImago)"
if (-not $SjrCsv) {
    $found = Get-ChildItem -Path $ProjectDir -Filter "scimagojr*.csv" -File -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($found) { $SjrCsv = $found.FullName }
}
if ($SjrCsv) {
    & (Join-Path $BinDir "atjournal-import-sjr.exe") "$SjrCsv"
    if ($LASTEXITCODE -ne 0) { Stop-WithError "Data Scopus dari $SjrCsv tidak bisa diimpor." }
} else {
    Write-Host "File scimagojr*.csv tidak ada di $ProjectDir." -ForegroundColor Yellow
    Write-Host "Tanpa file ini label Scopus (Q1-Q4) tidak muncul. Bila sudah pernah diimpor, abaikan." -ForegroundColor Yellow
    Write-Host "Cara menambahkan: unduh dari https://www.scimagojr.com/journalrank.php (tombol Download data)," -ForegroundColor Yellow
    Write-Host "taruh di folder di atas, lalu jalankan pasang.bat lagi." -ForegroundColor Yellow
}

# 5. Claude Desktop can write its config back when it quits, which would undo
#    step 6, so it must be closed before the config is changed.
Write-Step 5 "Memeriksa Claude Desktop"
$tries = 0
while (Get-ClaudeDesktop) {
    $tries++
    if ($tries -gt 3) { Stop-WithError "Claude Desktop masih terbuka. Tutup Claude Desktop, lalu jalankan pasang.bat lagi." }
    Write-Host "Claude Desktop sedang terbuka. Tutup sepenuhnya: klik kanan ikon Claude di pojok kanan bawah layar, pilih Quit." -ForegroundColor Yellow
    $answer = Read-Host "Tekan Enter setelah ditutup, atau ketik T lalu Enter agar pemasang yang menutupnya"
    if ($answer.Trim().ToUpper() -eq "T") {
        Get-ClaudeDesktop | Stop-Process -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 2
}
Write-Host "Claude Desktop tidak sedang terbuka."

# 6. Register both servers in claude_desktop_config.json.
Write-Step 6 "Mendaftarkan atjournal di Claude Desktop"
if (-not $PSBoundParameters.ContainsKey("Email")) {
    Write-Host "Email dipakai sebagai kontak saat meminta data ke OpenAlex, Crossref, dan Unpaywall"
    Write-Host "(permintaan lebih jarang ditolak). Boleh dikosongkan; email yang pernah diisi akan dihapus."
    $Email = Read-Host "Email (tekan Enter untuk tanpa email)"
}
$Downloads = $null
try { $Downloads = (New-Object -ComObject Shell.Application).NameSpace("shell:Downloads").Self.Path } catch { }
if (-not $Downloads) { $Downloads = Join-Path $env:USERPROFILE "Downloads" }

# "--name=value" keeps an empty value: Windows PowerShell 5.1 drops empty native arguments.
# An empty email removes the old one. Each API key is only changed when its parameter is given.
$setupArgs = @("--bin-dir", $BinDir, "--export-dir", $Downloads, "--email=$($Email.Trim())")
if ($PSBoundParameters.ContainsKey("OpenAlexKey")) { $setupArgs += "--openalex-key=$($OpenAlexKey.Trim())" }
if ($PSBoundParameters.ContainsKey("SemanticScholarKey")) { $setupArgs += "--semantic-key=$($SemanticScholarKey.Trim())" }
if ($PSBoundParameters.ContainsKey("DoajKey")) { $setupArgs += "--doaj-key=$($DoajKey.Trim())" }
& (Join-Path $BinDir "atjournal-setup-desktop.exe") @setupArgs
if ($LASTEXITCODE -ne 0) { Stop-WithError "Pengaturan Claude Desktop tidak bisa diubah." }

Write-Host ""
Write-Host "SELESAI." -ForegroundColor Green
Write-Host "Langkah berikutnya:"
Write-Host "  1. Buka Claude Desktop (tutup dulu sepenuhnya bila masih terbuka)."
Write-Host "  2. Ketik: carikan 5 artikel tentang stunting balita, minimal SINTA 3"
Write-Host "  3. Saat Claude minta izin memakai alat, pilih izinkan selalu (Always allow)."
Write-Host "File sitasi .ris akan disimpan di: $Downloads"
