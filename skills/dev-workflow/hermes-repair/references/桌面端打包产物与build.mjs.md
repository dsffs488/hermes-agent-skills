# 桌面端打包产物与build.mjs（自 SKILL.md 下沉，2026-12-19）

### 升级后桌面端读的是打包产物，不是 `apps/desktop/dist`

改了 `apps/desktop/src` 的前端改动，只 `vite build` 到 `apps/desktop/dist` **不生效**——运行中的客户端是打包版，读的是 `apps/desktop/release/win-unpacked/resources/app.asar.unpacked/dist`（asar 的 `unpack: ['dist/**']`，`app.asar` 里只有 package.json，`main` 指向固定名的 electron-main 入口、位于 dist 内）。三条实测判据：

- **重建走官方管线** `node $AGENT_HOME\Hermes\src\hermes-agent-main\apps\desktop\scripts\build.mjs`（约 90s，711 文件、含 `.hermes-product`）；单独 `vite build` 会少近百个文件且没有 `.hermes-product`，覆盖过去等于把客户端弄坏。
- **`hermes update` 自带的构建产物和本地构建的 chunk 哈希对不上**（同源码也可能 700 个文件名全不同，构建戳不同）。所以最稳的不是整目录覆盖，而是**只改打包目录里那个受影响的 chunk**（同一函数串替换 + `node --check` 验语法），文件名一个都不动。
- asar 完整性校验 fuse `EnableEmbeddedAsarIntegrityValidation` 实测为 0（关）——读法：在 exe 里找哨兵 `dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX`，其后第 6 个字节是 `0`。为 0 才能直接覆盖 unpacked 文件。
- 覆盖前先 `cp -r` 一份到 `_备份\desktop-dist-<日期>\`；改完要老板重载桌面端（Ctrl+R 是窗口级 reload，可用）才看得到。
