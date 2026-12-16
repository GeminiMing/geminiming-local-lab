# GeminiMing Local Lab · 隔离桌面

在 Apple 芯片 Mac 上用 Docker Desktop 运行独立的 Linux 图形桌面，包含 XFCE、Firefox ESR、Claude Desktop 和 Claude Code。通过本机浏览器连接，默认语言为美式英语，时区为 UTC。

## 首次使用

安装 Python 3 和带 Compose v2 的 Docker Desktop，启动 Docker Desktop 并使用本机上下文。构建需要联网下载基础镜像和软件包。容器内存上限为 3 GiB，主机还需要为 Docker 和构建缓存预留空间。

先双击「构建隔离桌面.command」，成功后双击「打开隔离桌面.command」。也可以在项目目录使用下列命令。

| 命令 | 用途 |
| --- | --- |
| `./lab desktop build` | 构建依赖和桌面镜像 |
| `./lab desktop open` | 启动或连接桌面，用一次性入口打开浏览器 |
| `./lab desktop start` | 启动桌面和 Claude，不打开本机浏览器 |
| `./lab desktop status` | 查看容器状态和端口 |
| `python3 -B desktop/verify.py` | 在运行期间检查权限、挂载、端口和连接授权 |
| `./lab desktop check` | 在桌面内的 Firefox 中打开第三方环境检测 |
| `./lab desktop stop` | 停止桌面，保留家目录 |

「隔离环境检测.command」会访问 [IPIP.la](https://ipip.la/claude.html)，向该网站提供网络出口及浏览器环境信息。评分只反映网站对该浏览器的判断。启动桌面本身不会触发此项检测。

## 网络与数据

- 使用独立的 Compose 项目 `geminiming-standalone`。桥接网络默认使用 10.86.42.0/28，避免依赖 Docker 的自动地址池。如与现有网段冲突，首次启动前可通过 GML_SUBNET 环境变量指定空闲的私有子网。桥接网络允许出站访问，可能访问宿主机和局域网。
- 只发布 `127.0.0.1:6081`。其他应用正在使用该端口时无法同时启动。关闭浏览器标签只会断开连接。保存工作后双击「停止隔离桌面.command」停止容器。
- 桌面家目录存放在 Docker 卷 `geminiming-standalone_home`。密钥环解锁文件位于 Mac 的 `~/Library/Application Support/GeminiMing/standalone/login.key`。妥善保管，切勿提交或分享。删除该文件可能导致原密钥环无法解锁。同一 Mac 上的多份项目副本默认共用此桌面。
- 容器以普通用户运行，系统目录只读，不挂载 Mac 文件夹或 Docker 套接字。桌面专用的 [seccomp 配置](desktop/seccomp.json) 基于 Moby v0.1.0，为 Chromium 沙箱补充了命名空间和 chroot 规则。详见[生成脚本](desktop/profile.py)与[许可](desktop/LICENSE.moby)。
