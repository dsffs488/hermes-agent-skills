param([int]$Seconds = 900, [string]$Log = (Join-Path $env:TEMP "fn_f7_log.txt"))
# Probe: does the MSI BIOS emit a WMI hotkey event when the user presses a Fn key?
# Run it, ask the user to press the key a few times, then read the log.
# Verified working on MS-1585 (root\WMI:MSI_Event subscription succeeds after MSI Center removal).
# Pure ASCII on purpose: non-ASCII paths break inside PowerShell scripts.
$ErrorActionPreference = 'Continue'
Set-Content -Path $Log -Value ('--- listener start ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' seconds=' + $Seconds) -Encoding ASCII
function W([string]$m) { Add-Content -Path $Log -Value ((Get-Date -Format 'HH:mm:ss.fff') + ' ' + $m) -Encoding ASCII }

try {
    Register-WmiEvent -Namespace 'root\WMI' -Query 'SELECT * FROM MSI_Event' -SourceIdentifier 'MsiEvt' -ErrorAction Stop
    W 'SUBSCRIBED root\WMI:MSI_Event OK'
} catch {
    W ('SUBSCRIBE FAILED: ' + $_.Exception.Message)
    exit 1
}

$end = (Get-Date).AddSeconds($Seconds)
while ((Get-Date) -lt $end) {
    $ev = Wait-Event -SourceIdentifier 'MsiEvt' -Timeout 2 -ErrorAction SilentlyContinue
    if ($ev) {
        try {
            $raw = [uint32]$ev.SourceEventArgs.NewEvent['MSIEvt']
            $code = $raw -band 0xFF
            $extra = $raw -shr 8
            $name = switch ($code) {
                3 {'CameraApp'} 4 {'CoolerBoost'} 11 {'FnKey'} 15 {'WebcamLock'} 25 {'MicMute'}
                29 {'PerformanceMode(Fn+F7)'} 67 {'TouchpadOff'} 68 {'TouchpadOn'} 70 {'LaunchCC'}
                75 {'MonitorOff'} 86 {'Bluetooth'} 87 {'Webcam'} 92 {'FnLock'} 95 {'WiFi'}
                111 {'LaunchCC2'} 120 {'BluetoothSettings'} default {'unknown'}
            }
            W ('EVENT raw=' + $raw + ' code=' + $code + ' name=' + $name + ' extra=0x' + $extra.ToString('X'))
        } catch {
            W ('EVENT unreadable: ' + $_.Exception.Message)
        }
        Remove-Event -EventIdentifier $ev.EventIdentifier -ErrorAction SilentlyContinue
    }
}
try { Unregister-Event -SourceIdentifier 'MsiEvt' -ErrorAction SilentlyContinue } catch {}
W '--- listener end'
