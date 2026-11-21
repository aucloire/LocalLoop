# Membuat berkas pengumpulan dari dokumentasi Markdown sebagai sumber utama.
# Prasyarat: Pandoc (pandoc) dan WeasyPrint (weasyprint) tersedia di PATH.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

if (-not (Get-Command pandoc -ErrorAction SilentlyContinue)) {
    throw 'Pandoc belum tersedia. Pasang Pandoc atau gunakan fitur ekspor Markdown ke PDF di editor.'
}
if (-not (Get-Command weasyprint -ErrorAction SilentlyContinue)) {
    throw 'WeasyPrint belum tersedia. Pasang WeasyPrint atau ekspor README.md ke PDF melalui editor.'
}

Push-Location $root
$html = Join-Path $root '.localloop-readme-export.html'
try {
    & pandoc README.md --from=gfm --to=html5 --standalone --output="$html"
    if ($LASTEXITCODE -ne 0) { throw 'Pandoc gagal mengubah README.md menjadi HTML.' }

    & weasyprint --stylesheet=docs/readme-print.css "$html" README.pdf
    if ($LASTEXITCODE -ne 0) { throw 'WeasyPrint gagal membuat README.pdf.' }

    & pandoc integration/README.md --from=gfm --to=plain --output=integration/README.txt
    if ($LASTEXITCODE -ne 0) { throw 'Pandoc gagal membuat integration/README.txt.' }

    Write-Host 'Berhasil: README.pdf dan integration/README.txt dibuat dari sumber Markdown.'
}
finally {
    if (Test-Path $html) { Remove-Item -Force $html }
    Pop-Location
}
