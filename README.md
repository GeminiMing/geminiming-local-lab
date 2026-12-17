# GeminiMing Local Lab · 隔离桌面

在 Apple 芯片 Mac 上用 Docker Desktop 运行独立的 Linux 图形桌面，包含 XFCE、Firefox ESR、Claude Desktop 和 Claude Code。通过本机浏览器连接，默认语言为美式英语，时区为 UTC。

## 首次使用

安装 Python 3.11+ 和带 Compose 2.20.2 以上版本的 Docker Desktop，启动 Docker Desktop 并使用本机上下文。构建需要联网下载基础镜像和软件包。桌面内存上限为 3 GiB，网关和显示服务各为 128 MiB，主机还需要为 Docker 和构建缓存预留空间。

初次安装或从旧版升级，先保存工作并停止旧桌面。双击「构建隔离桌面.command」，成功后双击「打开隔离桌面.command」。也可以在项目目录使用下列命令。

| 命令 | 用途 |
| --- | --- |
| `./lab desktop build` | 构建依赖和桌面镜像 |
| `./lab desktop open` | 启动或连接桌面，用一次性入口打开浏览器 |
| `./lab desktop start` | 启动桌面和 Claude，不打开本机浏览器 |
| `./lab desktop status` | 查看容器状态和端口 |
| `python3 -B desktop/verify.py` | 在运行期间检查权限、挂载、端口和连接授权 |
| `./lab desktop check` | 在桌面内的 Firefox 中打开第三方环境检测 |
| `./lab desktop offline` | 断开网关，保留显示和桌面 |
| `./lab desktop online` | 恢复网关 |
| `./lab desktop stop` | 停止桌面，保留家目录 |

「隔离环境检测.command」会访问 [IPIP.la](https://ipip.la/claude.html)，向该网站提供网络出口及浏览器环境信息。评分只反映网站对该浏览器的判断。启动桌面本身不会触发此项检测。

## 网络保护

- **显示和联网分开**。浏览器只连接本机的 `view`。显示服务把请求转发给桌面内的 noVNC，保留一次性入口、会话校验和来源检查。即使网关关闭，仍可编辑本地文件。与云端的对话、同步等需要联网。
- **桌面没有直连路由**。`gui` 使用 Docker 的 `network_mode: none`，只保留本地回环。软件经本地代理和只读挂载的 Unix 套接字访问 `gate`。取消代理设置只会导致访问失败。两个中转目录均为 Docker 专用卷，未挂载 Mac 目录或 Docker 套接字。
- **网关只接受指定目标**。[访问策略](desktop/gate.py)检查 CONNECT 请求的域名、443 端口和解析结果，拒绝 IP 字面量、未列入清单的域名、局域网地址及混合结果。Firefox、Claude Desktop、Claude Code 和 Git HTTPS 使用这一通道。只允许部分 Claude、GitHub、登录和检测站点，其他网页、SSH、软件包下载和第三方登录资源可能不可用。允许的服务仍可能接收用户主动提交的内容。
- **沿用现有公网线路**。网关不改变公网 IP，不解密 TLS，不对网站最终内容或上游网络的路由作担保。默认只接收公网 IPv4 解析结果。仅当可信的现有解析服务使用 198.18.0.0/16 合成地址时，才适用环境变量 `GML_SYNTHETIC_DNS=1`。该模式只接受这一范围内的解析结果，拒绝回退到普通公网解析。两种模式互斥。DNS 由网关经 Docker 解析，不另设独立的 DNS 服务。
- **断网保护范围**。网关退出后，既有转发连接中断，桌面不能改走直连。网关未退出时，Mac 或上游的网络切换不一定会被发现。网关健康检查只检查本地策略服务，不表示网站或账号可用。
- **手动断网**。双击「断开桌面网络.command」，再打开桌面仍保持断网。双击「恢复桌面网络.command」恢复。两者仅控制本项目的网关，不修改 Mac 网络设置。

## 验证与数据

在独立版项目根目录运行 `python3 -B -m unittest discover -s tests -v` 可离线验证网关策略。运行 `python3 -B desktop/verify.py` 可核对已启动的三个服务，检查本机入口和拒绝规则，不访问第三方。

可选的 `python3 -B tests/network_smoke.py` 需要已构建新版镜像、6081 端口空闲和 example.com 可访问。它使用临时项目和全新数据卷，先检查 HTTPS 连通，再强制终止临时网关，验证直连被阻断、桌面仍可访问，最后恢复网关并清理测试项目。不会停止正在使用的桌面。

- Compose 项目为 `geminiming-standalone`。网关、显示服务各有一个桥接网络，默认使用 10.86.42.0/28 和 10.86.42.16/28。如有冲突可用 `GML_SUBNET`、`GML_VIEW_SUBNET` 指定两个互不重叠的空闲私有网段。
- 只发布 `127.0.0.1:6081`。其他应用正在使用该端口时无法同时启动。关闭浏览器标签只会断开连接。保存工作后双击「停止隔离桌面.command」停止容器。
- 桌面家目录存放在 Docker 卷 `geminiming-standalone_home`。密钥环解锁文件位于 Mac 的 `~/Library/Application Support/GeminiMing/standalone/login.key`。妥善保管，切勿提交或分享。删除该文件可能导致原密钥环无法解锁。同一 Mac 上的多份项目副本默认共用此桌面。
- 容器以普通用户运行，系统目录只读，不挂载 Mac 文件夹或 Docker 套接字。桌面专用的 [seccomp 配置](desktop/seccomp.json) 基于 Moby v0.1.0，为 Chromium 沙箱补充了命名空间和 chroot 规则。详见[生成脚本](desktop/profile.py)与[许可](desktop/LICENSE.moby)。
