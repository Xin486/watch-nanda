# 用 Docker Compose 部署

在 Linux x86_64 或 aarch64 主机安装 Docker Engine、BuildKit、Compose v2.20+ 和 Python 3。首次构建需要访问基础镜像仓库、Python 和 npm 软件源。可选 Hermes 还需要访问官方发行源。被监控节点沿用 Linux/systemd。

## 新站点

在仓库根目录执行。地址用于签发 TLS 证书并生成默认 Agent 上报 URL。管理网段填写访问者的来源网段，可重复传入。

```bash
python3 scripts/docker_deploy.py --host monitor.example.org --port 3000 \
  --admin-network 10.20.0.0/24
```

命令生成站点配置、构建镜像并等待服务健康。访问 `https://monitor.example.org:3000`，将 `.runtime/docker/security/tls/ca.crt` 提供给需要信任本站的浏览器。只分发 CA 公钥证书。Nginx 在同一 HTTPS 入口提供页面、SSE 和网页 SSH，只有精确的 Agent 上报路径允许管理网段以外的请求。已有代理或 WAF 的站点需在上游继续限制真实客户端来源，容器看到的来源地址可能是代理地址。

首次安装加 `--with-hermes` 会构建独立助手，默认关闭。到网页设置填写 API 地址、模型、密钥后开启。已部署的 Compose 站点可在根目录 `.env` 的 `COMPOSE_FILE` 末尾追加 `:deploy/docker/hermes.yaml`，再运行下方升级命令。助手使用普通账户，只读挂载自己的配置文件所在目录。

如构建机无法克隆 GitHub，可把含项目固定提交的官方 Hermes Git bundle 放在 `deploy/docker/source/hermes.bundle`。构建时会校验 Git 对象和提交，源码包只在构建步骤中挂载。运行时依赖仍需从其发行源获取。

## 离线部署

从 [GitHub Releases](https://github.com/Xin486/watch-nanda/releases) 下载同一版本的源码 ZIP、Linux amd64 镜像包和 SHA-256 校验文件。以 `v2026.12.02` 为例，在下载目录执行。

```bash
sha256sum -c watch-nanda-v2026.12.02-SHA256SUMS.txt
docker load -i watch-nanda-linux-amd64-20261202.tar.gz
unzip watch-nanda-v2026.12.02-source.zip
cd watch-nanda-v2026.12.02
python3 scripts/docker_deploy.py --configure-only --host monitor.example.org \
  --admin-network 10.20.0.0/24
printf '\nMYSQL_IMAGE=mysql:8.0\n' >> .env
docker compose up -d --no-build --pull never --wait
```

上面的 `MYSQL_IMAGE` 对应此离线包内置的 MySQL 镜像。使用已有数据库时，在配置步骤添加 `--external-db` 等连接参数，并跳过 `MYSQL_IMAGE` 设置。需要 Hermes 时，在配置步骤添加 `--with-hermes`。

## 网页设置

- **Agent 上报入口**填写节点可访问的 HTTPS 地址和端口。可按 CIDR 配置不同入口，重叠时最具体的网段优先。设置变更用于后续安装和重部署。
- **证书来源**可选本站 CA、系统信任链或自定义 PEM CA 公钥证书。上报地址应与入口证书匹配。
- **Hermes**先随 Compose 部署可选服务，再填写 API 地址、模型 ID 和密钥并开启。更换 API 地址时需重新填写密钥。关闭或修改助手配置会停止当前任务。

## 已有 MySQL

```bash
python3 scripts/docker_deploy.py --host monitor.example.org --admin-network 10.20.0.0/24 \
  --external-db db.example.org --db-port 3306 --db-name monitor_db --db-user monitor
```

密码由终端交互读取。无人值守安装可预先将数据库密码保存为 `.runtime/docker/db-password`，权限 600。已有库模式仅连接指定库，按项目迁移器增量补齐结构。连接宿主机上发布的 MySQL 可使用 `host.docker.internal`，前提是 MySQL 在 Docker 网关地址可达并授权该来源。容器的 `127.0.0.1` 指向容器自身。

迁移已有站点时，先备份原库和现场配置，给上述命令加 `--configure-only`。在新部署目录中恢复以下内容，并核对路径和服务账户权限：

| 内容 | 容器部署位置 |
| --- | --- |
| 原 TLS 证书、CA、私钥、SSH 加密密钥和常用凭据 | `.runtime/docker/security/`，对应容器 `/etc/node-monitor/` |
| 原采集服务用户的 SSH 指纹 | `.runtime/docker/ssh/known_hosts` |
| 平台设置、上报路由、自定义 CA | `.runtime/docker/runtime/`，对应容器 `/app/.runtime/` |
| 站点特有的采集阈值和环境覆盖 | 在 Compose override 的 backend.environment 中传入对应设置 |
| 已启用的 Hermes 配置、原生历史和工作目录 | 分别恢复至 `bridge-config`、`hermes-data`、`hermes-workspace` 卷，助手 UID 为 10001 |

SSH 加密密钥必须由容器后端用户拥有（默认 UID 0），模式 600。已有加密节点记录时，启动器会先验证原密钥。数据库、密钥和节点 ID 应成套恢复。不要把含宿主机绝对路径的 `site.json` 整份覆盖进容器；根据实际路径迁移对应配置。

先以独立项目名、空测试库和闲置端口验收镜像。正式切换前确认无活动运维或部署任务，停用原采集服务，再用同一套镜像连接原库。默认项目名为 `watch-nanda`，同机多个站点应各用独立目录和 `COMPOSE_PROJECT_NAME`。

## 日常使用

在本站 Compose 部署目录执行。使用外部 MySQL 的站点，由其原有运维流程管理数据库。

```bash
docker compose ps                      # 查看运行与健康状态
docker compose logs --tail 100 backend # 查看后端日志
docker compose up -d --wait            # 启动或应用 Compose 配置
docker compose down                    # 停止，保留数据卷
```

根目录 `.env` 保存非秘密站点选项和启用的 Compose 文件。`.runtime/docker/` 保存站点文件和数据库连接密码。内置 MySQL 数据在 `mysql-data` 卷。备份应包括 MySQL 一致性备份、站点目录、根目录 `.env` 和启用的助手卷。带 `-v` 的 down 会删除 Compose 数据卷。

后端镜像包含构建架构对应的独立 Agent 安装包。管理其他 CPU 架构的节点时，用该架构构建相同源码版本的 Agent 包，将对应归档只读挂载到 `/app/agent/dist/node-monitor-agent-linux-<架构>.tar.gz`。中心只发布 HTTPS 端口，Uvicorn 和助手均为单进程回环服务。一个数据库同时只运行一个监控后端。

## 升级与回退

升级前结束网页终端、Agent 部署和 Hermes 任务，保存当前版本、镜像及站点备份。源码部署更新到目标版本后执行 `docker compose up -d --build --wait`。离线部署导入目标版本镜像、更新同版本的 Compose 文件，再执行 `docker compose up -d --no-build --pull never --wait`。沿用原部署目录、项目名和持久化数据。

用本站 CA 检查 HTTPS 首页和节点 API，打开实时看板验证 SSE，并观察 SSH 节点跨采集周期更新。已有 Agent 节点应继续上报。回退时恢复匹配的 Compose 文件和镜像，再启动并验证。已有库只做增量结构变更，回退应用时保留数据库及其历史。
