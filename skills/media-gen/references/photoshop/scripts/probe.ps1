[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
try {
  $ps = New-Object -ComObject Photoshop.Application
  Write-Host ("PS版本: " + $ps.Version)
  # JSX 写文件回读验证 (不弹窗、不传参, 最稳)
  $jsx = 'var f = new File("D:/ps/probe.txt"); f.open("w"); f.write(app.version + "|docs=" + app.documents.length); f.close(); "OK"'
  $r = $ps.DoJavaScript($jsx)
  Write-Host ("JSX返回: " + $r)
} catch {
  Write-Host ("失败: " + $_.Exception.Message)
  Write-Host "若报 busy/0x8001010A: PS里可能有未关闭的 alert 对话框, 手动关掉再跑。"
}