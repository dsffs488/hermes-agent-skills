### Windows git-bash 环境坑
- 原生 exe 不做 MSYS 路径转换：路径参数一律 `D:/...` 正斜杠形式。
- 命令行含中文路径解析失败：经 `python -X utf8` 的 subprocess 桥接调用，不直接在 bash 引号里塞中文。
- 脚本 print 禁 emoji（控制台 gbk 解码崩）；临时文件落 `$AGENT_HOME\_tmp`，不落家目录或系统 temp。
- terminal timeout 420s / execute_code 300s：下载、训练、批量处理必须 background + 轮询。
