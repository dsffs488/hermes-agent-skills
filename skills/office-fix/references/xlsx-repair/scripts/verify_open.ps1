# Verify an xlsx opens cleanly in Excel (COM) and reads cell data.
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File verify_open.ps1 "D:/path/to/file.xlsx"
# Keeps the window visible for 120s after a successful open, then closes.
# NOTE: keep this file ASCII-only (path comes from argument, avoids PS5.1 encoding issues).
param([string]$File)
$ErrorActionPreference = 'Stop'
try {
    $excel = New-Object -ComObject Excel.Application
    $excel.Visible = $true
    $excel.DisplayAlerts = $false
    $wb = $excel.Workbooks.Open($File)
    Write-Output ('OK Opened: ' + $wb.Name)
    $ws = $wb.Worksheets.Item(1)
    Write-Output ('OK Sheets: ' + (($wb.Worksheets | ForEach-Object { $_.Name }) -join '|'))
    Write-Output ('OK A1=[' + $ws.Range('A1').Text + ']')
    Write-Output ('OK rows=' + $ws.UsedRange.Rows.Count + ' cols=' + $ws.UsedRange.Columns.Count)
    Start-Sleep -Seconds 120
    $wb.Close($false)
    $excel.Quit()
} catch {
    Write-Output ('ERR: ' + $_.Exception.Message)
    try { $excel.Quit() } catch {}
    exit 1
}
