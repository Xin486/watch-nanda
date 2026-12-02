# Node Monitor 服务器监控平台

集中监控 Linux 服务器的 CPU、内存和 GPU，支持 **Agent 主动上报**与 **SSH 密码采集**，提供实时看板、历史曲线、邮件告警和网页运维。

技术栈：Vue 3 / Vite / ECharts / FastAPI / MySQL。主线分支：`feat/sse-realtime-push`。

## 主要功能

| 功能 | 使用入口 |
| --- | --- |
| 实时监控、分组和筛选 | 节点总览；点击卡片查看详情 |
| 算力、显存和功耗展示 | 算力大屏 |
| CPU、内存和显存趋势 | 历史负载 |
| 持续失联告警与恢复通知 | 设置中配置邮件；节点铃铛控制提醒 |
| SSH 连接测试和交互终端 | 运维命令行 |
| Agent 安装与重部署 | 增加服务器、节点配置；数据清理页可选择批量重部署 |
| 节点管理与重名筛选 | 数据清理；按节点 ID 区分记录，删除同时清除对应历史 |
| Hermes 助手（可选） | 右下角悬浮窗；卡片图标可填入节点名，收起后任务继续 |

网页运维无需平台口令登录，访问范围由内网/WAF 策略控制；节点 SSH 仍需用户名、密码及主机指纹确认。站点名称、Agent 上报入口与网段规则、可选 Hermes 的开关/API/模型均可在“设置”配置。

## 快速开始

在 Linux 主机安装 Docker Engine、Compose v2.20+ 和 Python 3。在仓库根目录执行，将地址和管理网段换为本站实际值。

```bash
python3 scripts/docker_deploy.py --host monitor.example.org --admin-network 10.20.0.0/24
```

默认启动 HTTPS 3000、监控后端和独立 MySQL。访问脚本输出的地址，信任本站 CA，并在“设置”填写节点可访问的 Agent 上报地址。离线镜像、已有 MySQL 和可选 Hermes 见 [Docker Compose 部署](docs/DOCKER.md)。

## 日常操作

在本站 Compose 部署目录执行。

```bash
docker compose ps                       # 查看容器状态
docker compose logs --tail 100 backend  # 查看后端日志
docker compose up -d --wait             # 启动或应用 Compose 配置
docker compose down                     # 停止并保留数据卷
```

站点参数保存在根目录 `.env`，数据库密码、证书和 SSH 密钥保存在 `.runtime/docker/`。升级、备份及回退见 [Docker Compose 部署](docs/DOCKER.md)。

## 文档导航

| 要做什么 | 查看文档 |
| --- | --- |
| 安装、升级、备份或故障恢复 | [Docker Compose 部署](docs/DOCKER.md) |
| 接入节点、构建 Agent、签发 Token 或安装回滚 | [Agent 接入说明](agent/README.md) |
| 配置 Hermes 悬浮聊天与后台任务 | [Hermes 接入说明](docs/HERMES_CHAT.md) |
| 查找代码、理解采集/历史/SSE 及数据口径 | [项目架构](docs/PROJECT_CONTEXT.md) |

## 目录结构

```text
backend/            REST、SSE、采集调度和网页运维
frontend/           控制台、大屏与管理页面
agent/              节点采样、HTTPS 上报及安装器
scripts/            初始化、升级与启停编排
deploy/docker/      镜像构建和可选 Compose 服务
docs/               架构、部署和 Hermes 说明
```

## 回归测试

在 Linux 仓库根目录、完成依赖准备后执行：

```bash
backend/.venv/bin/python -m pip install -r backend/requirements-test.txt
backend/.venv/bin/python -m unittest discover -s backend/tests -v
(cd frontend && node --test tests/*.test.mjs && npm run build)
```

后端测试使用临时 SQLite，SSH/SMTP 均模拟；systemd、权限和安装回滚需在 Linux 验证。MySQL 历史专项检查可在 `backend/` 中运行 `.venv/bin/python tests/check_history_mysql.py`，仅操作连接内临时表。
