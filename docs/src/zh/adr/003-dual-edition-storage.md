# 为什么区分网页版与本地版

## 面临的难题

这个项目同时面向两类需求不同的访客：

1. **公开网页访客：** 想直接在浏览器里看介绍、查文档、翻图纸画廊或逛交互地图——但在公开网站上挂载个人 AI 密钥会面临被盗刷和高额账单风险。
2. **本地部署用户：** 想在自己电脑上使用完整 AI 助手，希望 API 密钥与聊天记录完全私密，重启不丢失，同时绝不把个人聊天混进官方手册文件。

## 我们的选择

1. **同一套界面、两种运行模式：** 公开 GitHub Pages 网站与本地 Docker 应用共用完全相同的网页文件，只靠一个开关决定是否显示 AI 助手功能。
2. **官方资料与个人聊天分开存储：** *TPDM 第三卷* 官方手册只读锁定在程序镜像内；你的聊天历史单独存在本地数据卷中，完全不进入代码仓库。
3. **简洁的单进程架构加重启自清理：** 暂停等待确认的临时进度保存在内存中，省去了额外搭建 Redis 的麻烦；若恰好在等待确认时重启，下次启动会自动清理并提示已取消。

## 优点与取舍

- **优点：** 网页版与本地版界面零割裂、公开站点零服务器托管费用、官方手册只读防篡改、聊天记录完全私密可控。
- **取舍：** 处于「等待挑选地点/图纸」中途重启容器时，该次未完成的选项无法恢复（启动后会自动标记取消）；未来若需扩展到多进程服务器，需要把挂起进度改存至共享数据库。

## 放弃的备选方案

- **对外开放公用 AI 后端：** 容易遭遇恶意刷量导致高额账单，也让用户的提问不再私密留在本地。
- **把聊天记录直接写进手册数据库：** 会破坏官方手册的只读保护，还存在把私密对话与公共参考数据混在一起的风险。
- **把编译后的文档 HTML 提交进 Git：** 会让代码变更记录杂乱臃肿；交给自动部署流程实时编译能保持仓库清爽。

??? info "技术细节：ADR-003 记录与源码范围"

    - **状态：** Accepted（`ADR-003: Dual-Edition Product/Docs Site & Split RO/RW SQLite Storage`）
    - **涉及源码：** `compose.yaml`、`docker/web.Dockerfile`、`docker/backend.Dockerfile`、`src/svg2dxf/server/session_store.py`、`.github/workflows/pages.yml`
    - **实现要点：** 通过 `runtime-config.json` 切换 `api_enabled: false`（GitHub Pages `site/`）与 `true`（Docker `web.Dockerfile`）。`data/tpdm.sqlite` 采用 `?mode=ro&immutable=1`；`/var/lib/svgcad/sessions.sqlite` 运行在命名卷 `assistant_history` 的 SQLite WAL 模式。Gunicorn 以 `--workers 1 --threads 4` 保持 LangGraph `InMemorySaver` 进程内一致，启动时执行 `SessionStore.cleanup_orphaned_waiting()`。
