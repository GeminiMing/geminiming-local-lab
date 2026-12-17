# GeminiMing Local Lab

**在 Apple 芯片 Mac 上，给 Claude 单独开一个 Linux 桌面。** 在浏览器里打开它，下载一份项目副本，让 Claude 试改，再查看改动。需要暂停联网时，关掉桌面的网关，仍然可以看代码、保存文件。

仓库提供构建脚本。首次构建会联网下载并安装 **Debian 13、XFCE 图形桌面、Firefox ESR、Claude Desktop、Claude Code 和 Git**。不用自己安装 Linux，也不用另买电脑。仓库不含预装好的系统镜像、Claude 账号或订阅。

[首次安装](#首次安装) · [试改一个项目](#试改一个项目) · [功能和边界](#功能和边界) · [日常操作](#日常操作) · [验证断网保护](#验证断网保护) · [常见问题](#常见问题)

## 首次安装

### 1. 准备好 Mac

- **电脑**　当前支持 Apple 芯片 Mac。Intel Mac、Windows 和 Linux 主机尚未验证。
- **软件**　安装并启动 [Docker Desktop for Mac](https://docs.docker.com/desktop/setup/install/mac-install/)，选择 Apple silicon 版本。再安装 [Python 3.11 或更新版本](https://www.python.org/downloads/macos/)。使用本机 Docker，不支持远程 Docker 主机。
- **资源**　桌面最多使用 3 GiB 内存和 2.5 核 CPU，网关和显示服务各有 128 MiB 内存上限。首次构建还要为下载、镜像、缓存和项目文件预留磁盘空间。

### 2. 下载、构建、打开

1. [下载项目 ZIP](https://github.com/GeminiMing/geminiming-local-lab/archive/refs/heads/main.zip) 并完整解压，进入包含 `lab` 和 `desktop` 的文件夹。
2. 双击 **构建隔离桌面.command**，等终端显示构建完成。首次需要联网，构建结束后不会自动打开桌面。
3. 双击 **打开隔离桌面.command**。默认浏览器会打开本机页面，看到 Linux 桌面后，用自己的账号登录 Claude。
4. 下次使用时，启动 Docker Desktop，直接双击 **打开隔离桌面.command** 即可。

> **入口只对本机开放。** 独立版使用 `127.0.0.1:6081`。直接访问根地址只会看到说明。启动脚本生成的入口限用一次，60 秒内有效。链接失效或桌面重启后，再双击一次打开脚本。
>
> 桌面默认使用美式英语和 UTC。已安装中文字体，能显示中文。**拼音输入法需要另装**，Mac 和隔离桌面之间的双向剪贴板默认关闭。

<details>
<summary>习惯用终端？展开查看安装命令</summary>

已安装 Git 的用户可以在 **Mac 终端**运行以下命令。已下载 ZIP 的用户进入解压目录后，从第三行开始运行。

```bash
git clone https://github.com/GeminiMing/geminiming-local-lab.git
cd geminiming-local-lab
./lab desktop build
./lab desktop open
```

如果要检查安装环境，可执行 `python3 --version`、`docker version` 和 `docker compose version`。项目的健康检查使用 `start_interval`，建议使用包含 Docker Engine 25+ 和 Compose 2.20.2+ 的 Docker Desktop。

</details>

## 试改一个项目

第一次可以直接拿这个公开仓库做练习，不需要给 Claude 任何远程写权限。

1. 在**隔离桌面里**打开终端（Terminal），运行下面三行。即使你已经在 Mac 上下载了项目，这一步仍会在隔离桌面里另存一份。

   ```bash
   git clone https://github.com/GeminiMing/geminiming-local-lab.git
   cd geminiming-local-lab
   git switch -c try-readme
   ```

2. 在同一个终端运行 `claude`，按提示完成 Claude Code 授权。试着让它做一个小改动。

   > 只修改 README.md，在标题下面加一句项目介绍。完成后告诉我改了什么，不要提交或推送。

3. 退出 Claude Code 后，在这个目录运行 `git diff -- README.md`。看到改动后再决定是否保留。整个练习都不需要 `git push`。

只想聊天时，直接用桌面里的 **Claude** 图标即可。浏览器负责显示和操作桌面，Claude 对话仍需要联网。

## 功能和边界

| 想解决的问题 | 项目做了什么 | 你还需要注意什么 |
| --- | --- | --- |
| AI 误改 Mac 上的文件 | 不共享 Mac 文件夹、SSH 密钥或 Docker 控制接口。在里面单独下载项目。 | 桌面内的文件仍可被修改或删除。重要工作另做备份。 |
| 日常软件和 AI 混在一起 | 桌面有自己的程序、浏览器资料、语言和时区，默认不共享剪贴板。 | 主动登录云服务或上传文件后，对应服务仍会收到数据。 |
| 程序自行联网 | 桌面没有外网直连路由。独立网关只允许清单中的域名通过 443 端口建立连接，拒绝直接指定 IP 和局域网目标。 | 默认支持部分 Claude、GitHub、登录和检测站点。SSH、软件包下载和部分第三方登录页面可能不可用。 |
| 网关意外停止 | 出网连接中断，桌面没有备用直连路径。本机仍可操作和保存文件。 | 沿用 Mac 现有网络，不提供独立公网 IP，无法保证识别上游的每次线路切换。 |
| 代码误推线上 | 可以在单独的副本和测试分支中检查改动。 | 项目不拦截 Git 推送。授予 GitHub 写权限后，远程仓库仍可能被修改。 |
| 账号、地区与付款 | 可以用自己的账号登录，按需检测浏览器环境。 | 不改变服务使用资格，不提供代付、额外额度或防封保证。 |

## 日常操作

以下脚本都在项目根目录。表内命令在 **Mac 终端**运行。

| 想做什么 | 双击脚本 | 终端命令 |
| --- | --- | --- |
| 首次构建或升级 | 构建隔离桌面.command | `./lab desktop build` |
| 打开或重新连接 | 打开隔离桌面.command | `./lab desktop open` |
| 启动桌面和 Claude，不打开浏览器 | — | `./lab desktop start` |
| 查看服务状态和端口 | — | `./lab desktop status` |
| 断开桌面网络，保留画面 | 断开桌面网络.command | `./lab desktop offline` |
| 恢复桌面网关 | 恢复桌面网络.command | `./lab desktop online` |
| 在桌面内打开第三方检测页 | 隔离环境检测.command | `./lab desktop check` |
| 停止服务并保留数据 | 停止隔离桌面.command | `./lab desktop stop` |

**关标签页**只断开画面，程序仍在运行。**手动断网**后，重新打开桌面也会保持离线。**恢复网络**只启动网关。如果你已经停止了桌面，还需要再双击打开脚本。

## 验证断网保护

不用登录 Claude，也可以做一次验证。

1. 打开隔离桌面，在里面的 Firefox 访问 [example.com](https://example.com/)，先确认能打开。
2. 在 Mac 上双击 **断开桌面网络.command**。在里面的 Firefox 新开标签页，访问 `https://example.com/?offline=1`，避免误把原来缓存的页面当成联网成功。
3. 确认新请求失败，再在隔离桌面的文本编辑器里写一句话，保存到桌面。
4. 双击 **恢复桌面网络.command**，重新加载刚才失败的页面。确认页面恢复，刚才的文件也能打开。

### 三种检查分别能说明什么

| 检查 | 怎么运行 | 能说明什么 |
| --- | --- | --- |
| 本机隔离自检 | 三个服务正常运行时，在 Mac 项目目录运行 `python3 -B desktop/verify.py` | 检查容器权限、文件挂载、网络路由、拒绝规则和浏览器授权。成功显示 4 行 `OK`，不访问第三方网站。 |
| 网关故障演练 | 保存工作并停止独立版，腾出 6081 端口，再运行 `python3 -B tests/network_smoke.py` | 使用临时桌面访问 example.com，强制停止临时网关，验证 IPv4、IPv6 和局域网无法直连，再验证恢复联网和离线保存。结束时清理临时项目。 |
| 第三方环境检测 | 联网时双击 **隔离环境检测.command** | 在隔离桌面内启动 Firefox 访问 [IPIP.la](https://ipip.la/claude.html)。网站会收到当次网络和浏览器信息。评分只反映这个浏览器，不能证明隔离强度或账号安全。 |

还可以运行 `python3 -B -m unittest discover -s tests -v` 离线测试网关规则。启动桌面本身不会自动访问第三方检测页。

## 常见问题

**双击脚本找不到 Python 或 Docker，怎么办？**

先确认 Docker Desktop 已运行。如果软件安装在自定义位置，双击脚本可能找不到它。请在能运行 `python3` 和 `docker` 的终端进入项目目录，使用上表命令。解压后如提示缺少执行权限，在确认源码可信后运行 `chmod +x lab ./*.command`。

**桌面能打开，为什么网页打不开？**

运行 `./lab desktop status`。正常联网时，`gui`、`view`、`gate` 都应显示 `healthy`。如果手动断过网，先恢复网关。若 example.com 能打开但某个站点不行，检查[网关允许的域名](desktop/gate.py)。网关健康只表示本地服务可用。

**项目和登录资料存在哪里？**

隔离桌面的家目录保存在 Docker 卷 `geminiming-standalone_home`。密钥环解锁文件保存在 Mac 的 `~/Library/Application Support/GeminiMing/standalone/login.key`。两者都要妥善保管、分开备份，不要提交到仓库。删除卷会丢失其中的文件，删除密钥可能导致原密钥环无法解锁。

**怎么升级？多下载一份能开两个桌面吗？**

先保存工作、备份重要文件并停止桌面。更新项目后重新构建，再打开。相同 Docker 环境中的多份源码默认共用同一个桌面和数据卷，复制文件夹不会创建第二个独立环境。

<details>
<summary>技术说明 · 显示、联网和高级网络配置</summary>

| 服务 | 职责 |
| --- | --- |
| [view](desktop/viewer.py) | 仅向 Mac 本机发布 6081 端口，将请求送到桌面里的 noVNC 服务。入口校验一次性链接、浏览器会话和 WebSocket 来源。 |
| [gui](desktop/start.sh) | 运行 Linux 桌面和应用。使用 `network_mode: none`，只启用本地回环，应用经本地代理和 Unix 套接字请求联网。 |
| [gate](desktop/gate.py) | 负责域名解析和连接。检查请求目标、端口和全部 IPv4 解析结果，不解密 TLS 内容。 |

三个服务都以普通用户运行，系统根目录只读，禁止提权。具备本机 Docker 管理权限的人仍可管理容器和数据卷。详细配置见 [Compose](desktop/compose.yaml)、[安装脚本](desktop/install.sh) 和 [Firefox 策略](desktop/policies.json)。

- **网段冲突**　网关和显示服务默认分别使用 `10.86.42.0/28`、`10.86.42.16/28`。如与已有网络冲突，使用 `GML_SUBNET` 和 `GML_VIEW_SUBNET` 指定两个互不重叠的空闲私有网段。
- **DNS 模式**　默认只接受公网 IPv4 解析结果。仅当已有可信解析服务使用 `198.18.0.0/16` 合成地址时，才适用 `GML_SYNTHETIC_DNS=1`。该模式只接受此范围内的结果，两种模式不会相互回退。网关使用 Docker 提供的解析服务。
- **变量生效范围**　启动器禁用自动读取 `.env`。自定义参数请在同一终端中通过 `export` 设置，再从该终端运行 `./lab desktop` 的相应命令。Finder 双击不会继承这个终端的变量。
- **第三方许可**　[桌面 seccomp 规则](desktop/seccomp.json)基于 Moby v0.1.0，针对 Chromium 沙箱补充了命名空间和 chroot 规则。见[生成脚本](desktop/profile.py)和 [Apache 2.0 许可](desktop/LICENSE.moby)。

</details>
