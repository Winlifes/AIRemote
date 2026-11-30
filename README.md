# AIRemote

从手机查看和继续电脑上的 AI 对话。支持网页、Android APK、Mac 和 Windows 连接器，可部署到自己的服务器。

[下载最新版本](https://github.com/Winlifes/AIRemote/releases/latest) · [MIT License](LICENSE) · [安全说明](SECURITY.md)

## 功能

- 读取 Mac Codex 原有对话、真实运行状态、回复和关联文件；向同一个桌面对话发送指令。
- 原生项目层级，展开项目才读取列表；打开聊天才读取最新消息，上翻才读取更早历史。
- 原生队列添加、编辑、删除、排序、清空和立即执行，以及新建真实对话。
- DeepSeek Harness 现有 Host 的项目、聊天、续聊、文件、新建和队列；其当前版本没有排序接口。
- Claude Code 本地项目、已有会话、运行状态、历史分页及关联文件。配置 CLI 的 API 凭据后，可继续原会话或新建。
- 手机抽屉侧栏、胶囊输入框、Markdown、用户消息右对齐和真实处理时间。
- 侧栏与全屏遮罩同时过渡；当前 Codex 模型、思考强度、工作/计划模式及权限从原桌面 owner 实时读取。
- Mac 应用启动/停止连接器；Android 支持系统文件下载和 GitHub Releases 更新。
- 一个站点支持多个受邀账号。Mac 和 Windows 可绑定到同一账号，对话按 AI 客户端汇总并路由到原设备。
- Codex 对话目标：查看状态、目标消耗与预算，创建/修改、暂停/继续及关闭；在原桌面 app-server 上写入并回读确认。

CodeBuddy、图片和音频指令、手机处理 AI 审批仍待扩展。

## 架构

```text
Android / 手机浏览器 --HTTPS--> 自托管 relay <--HTTPS 主动轮询-- Mac agent
                                                                  |
                                                          loopback connector
                                                                  |
                                     Codex owner / DeepSeek Host / Claude Code CLI
```

Mac 主动连接中继。Codex 和 DeepSeek 由原桌面进程执行。Claude Code 使用原会话 ID 从 CLI 续聊。

## 部署中继

需要 Linux、Python 3.9+、Caddy 和已指向服务器的域名。示例域名需要替换。

```sh
git clone https://github.com/Winlifes/AIRemote.git
cd AIRemote
cd web && npm ci && npm run build && cd ..
python3 deploy/setup_relay.py --origin https://remote.example.com --config /your/private/relay.json
```

初始化只打印文件路径。`phone-login.txt` 保存手机登录信息，`mac-agent-credentials.json` 保存 Mac 独立凭据；均为 0600，不要上传仓库。

将 `relay/`、`deploy/`、`web/dist/`、`VERSION` 放到服务器 `/opt/airemote/releases/<version>/`，以 root 执行：

```sh
python3 /opt/airemote/releases/<version>/deploy/install.py \
  --release /opt/airemote/releases/<version> \
  --config /your/private/relay.json --domain remote.example.com --auto-update
```

安装器创建独立用户与 systemd 服务，服务仅监听 loopback。Caddy 负责 HTTPS，保留已有其他站点。

`--auto-update` 启用每六小时的 GitHub 稳定版更新。可省略并手动执行 `python3 /opt/airemote/current/deploy/update_server.py --apply`。只检查使用 `--apply` 以外的默认模式。更新先校验 SHA-256，再切换独立版本目录；服务未通过版本健康检查时恢复上一个版本，配置和数据库始终保留。`systemctl disable --now airemote-update.timer` 可关闭自动更新。

## 配置 Mac

Mac 须保持联网，对应 AI 客户端保持运行和登录。准备 Python 3.9+；Apple 的 Python 可能需要先安装 Command Line Tools。

### 邀请和配对

服务端升级后，原站点账号可登录网页打开「账号与设备」→「管理员」。管理员输入账号名生成邀请码，邀请有效期为 24 小时。受邀成员在网页登录页点击「使用邀请码」并设置至少 6 个字符的密码。管理员可查看账号和绑定设备的连接状态、停用账号、撤销邀请或解绑设备。

每台电脑从对应账号的「账号与设备」取得一次性配对码。在电脑端 AIRemote 填入同一 HTTPS 网址、配对码、设备名称和授权项目目录，点击「配对并启动」。配对码 10 分钟有效；配对后应用会保存该设备的独立连接凭据。

同一账号可以配对多台电脑。项目和对话仍通过 Codex、DeepSeek 和 Claude 图标切换，在线设备的同名项目一起展示。会话读取、指令、队列和文件操作路由到原设备。新建对话使用所选工作目录匹配到的在线设备。管理员页面展示其他账号的设备元数据；对话和文件始终按账号授权。

### Windows 连接器

下载并解压 `AIRemote-windows.zip`。安装 [Python 3.11 或更新版本](https://www.python.org/downloads/windows/)，保留 Python Launcher 和 Tcl/Tk，然后双击 `AIRemote.cmd`。通过同一个站点的「账号与设备」获取配对码，选择需要访问的 Codex 项目目录。再次打开程序会启动已配对的连接，关闭窗口会停止连接。

Windows 首版对本地 Codex 会话提供只读访问，覆盖项目、历史分页、最近记录的回合状态，以及授权目录内明确链接的文件。使用 `CODEX_HOME` 或当前 Windows 用户的 `.codex` 目录读取本地记录。Mac 原桌面连接器提供指令、队列和新建能力。

### Mac 命令行配置

将上一步的私有 `mac-agent-credentials.json` 安全复制到 Mac，然后：

```sh
python3 deploy/configure_mac.py \
  --credentials /your/private/mac-agent-credentials.json \
  --workspace /your/project
```

默认配置位于 `~/Library/Application Support/AIRemote/.local/`。可重复 `--workspace` 授权多个目录，`--home` 指定配置位置。默认接入原生项目目录；文件下载仍限制在授权目录内，并且必须有 AI 回复中的明确关联。

从 Releases 下载 Mac 应用，放入“应用程序”后打开；自定义配置位置可在应用中选择。源码启动可使用 `deploy/start_mac.py --config <mac-runtime.json>`。`--status` 只读，`--stop` 停止，`--restart` 重启；日志在配置旁的 `logs/`。关闭窗口后，AIRemote 收到顶部菜单栏，后台服务继续运行。点击菜单栏的 AIRemote 图标，选择「打开 AIRemote」即可回到窗口。

Mac 应用启动服务时会注册当前用户的 `LaunchAgent`。退出管理窗口后连接仍受系统托管，用户重新登录或连接器意外退出时会自动恢复。「停止服务」会移除该登录项。后台管理日志位于 `~/Library/Logs/AIRemote/supervisor.log`。如果后台恢复尚未就绪，可在「系统设置 → 通用 → 登录项与扩展」查看 AIRemote 的权限；保存于「文稿」等受保护目录的配置还需授予 AIRemote 对相应文件夹的正常访问权限。Mac 需要保持联网并登录对应用户会话。

Mac 安装包同时支持 Apple Silicon / Intel、macOS 13+，携带连接器代码，升级无需重新下载源码。开启自动检查后，应用每次启动都会检查 GitHub 稳定版，发现新版时弹出“更新并重启”和“稍后”选项。运行期间每六小时检查一次，也可以点“检查更新”。检查、下载、校验、解压和安装分别显示阶段，下载时展示百分比、已下载字节和速率。更新会保留配置、校验下载和代码签名，并在连接器启动失败时回退。安装包当前使用 ad-hoc 签名，尚未 Apple 公证；后续可在发布工作流中接入自己的 Developer ID。

勾选“空闲时自动安装更新”后，AIRemote 会在定时检查发现新版时下载更新，等本机连接器的请求和任务空闲后安装并重启。关闭窗口后，菜单栏里的 AIRemote 仍会按时检查和更新。

Mac 应用打开时自动使用上次保存的配置目录。首次使用时从 `~/Library/Application Support/AIRemote` 读取默认配置。配置缺失或权限受限时，应用会显示尝试读取的位置，点击“配置文件夹…”可以打开保存的位置或更换目录。GitHub 下载遇到临时网络故障会有界限地重试，校验失败始终停止更新。

DeepSeek 使用 `deploy/install_deepseek.py` 注册本机 companion，仅将当前桌面 Host 的正常认证入口写入私有文件，不上传登录 token/cookie。

### Claude Code

在网页或 Flutter 应用的侧栏点击 Claude 图标。可读取授权目录下的本地 Claude Code 会话。开启 `--discover-desktop-projects` 后，也会显示 Claude Desktop 的 Code 页中的本地会话。会话历史按需翻页，运行状态来自 `claude agents --json`。文件下载限于会话回复明确链接的授权文件。

续聊和新建需要 Mac 上的官方 Claude Code CLI，可使用独立安装或 Claude Desktop 自带的版本。给 CLI 配置自己的 API 凭据，例如从已设置 `ANTHROPIC_API_KEY` 的本机终端启动连接器。桌面仍打开同一会话时可查看消息和状态；关闭会话后，可从手机在已授权的工作目录中按原会话 ID 继续。新建会话需填写第一条指令。回执确认真实写入的消息和回复后才显示完成。

在可续聊的会话中，可使用 AIRemote 队列，编辑、重排或删除待执行指令。当前轮完成后，下一条在同一个本地会话执行。「下一条」将选中指令移到队首。停止当前指令、执行失败或重启连接器后，待执行指令会保留并暂停，直到手动继续。工作设置可选择模型、思考强度和计划模式，从下一条指令生效。需要交互确认的工具权限依照本机授权规则处理，连接器不会代批。

Claude Code CLI 2.1.326 起可在页面上执行并回读 `/goal`，支持设置、暂停、继续、修改和关闭目标。暂停会停止本轮执行并保留目标条件，修改或关闭前请先暂停。Claude Code 在继续目标时重新计算本次运行的用量。

当前适配范围是 Mac 上已授权的 Claude Code 本地会话。由 Claude Desktop 占用的会话可查看，发送和控制由 AIRemote 执行的会话提供。

- [Claude Code Desktop](https://code.claude.com/docs/en/desktop)
- [Claude Code CLI 认证说明](https://code.claude.com/docs/en/legal-and-compliance#authentication-and-credential-use)

### Codex 对话目标

打开聊天后，点击顶部的靶心图标。目标状态条直接附在输入框上方，突出目标内容，状态和处理时间合并在第二行；可直接暂停/继续，通过“更多”查看详情、修改或关闭目标。详情包含已用 tokens 和可选预算。暂停会停止目标的自动推进，当前轮次可能继续；关闭会移除目标，保留对话消息。继续或创建活动目标会恢复自动执行。

新版 Codex 使用 `CODEX_CLI_PATH` 接入原桌面 App Server。启动器在原进程位置执行 Codex 自带的签名程序，AIRemote 在其子进程转发消息，浏览器工具沿用 Codex 原生的运行环境和权限。Codex 已经打开时，在 Mac AIRemote 中点击「重启 Codex」并确认。AIRemote 请求桌面应用正常退出，用连接通道重新打开，并检查新进程是否就绪。Codex 未打开时，点击「通过连接通道启动 Codex」。从手机发送指令时，正在运行的桌面 App Server 会按原对话 ID 加载尚未打开的聊天。

源码方式：`python3 deploy/setup_goal_channel.py --prepare` 只准备私有启动器；`--launch` 在 Codex 未运行时以单次进程环境启动，`--status` 只读检查。配置、随机令牌和本用户 Unix socket 位于 `~/.airemote/goal-channel/`，均限制为本用户访问。查看历史按需读取，发送时才加载。目标写入使用当前持有对话的进程，原生初始化、回复、通知和审批原样转发。

### 通过接口新建 Codex 对话

外部程序使用同一 AIRemote 站点的账号会话。向中继提交请求时携带会话 Cookie 和 `X-AIRemote-CSRF` 请求头。

1. 向中继的 `POST /api/requests` 提交 `{"method":"GET","path":"/api/capabilities","key":"<唯一请求编号>"}`。轮询 `GET /api/requests/<id>`，状态为 `done` 后从 `GET /api/requests/<id>/result` 读取 `workspaces`。
2. 从返回的目录中选一个作为 `cwd`，通过同一个中继入口提交创建请求。

   ```json
   {
     "method": "POST",
     "path": "/api/threads",
     "key": "<本次创建的唯一请求编号>",
     "body": {
       "cwd": "<workspaces 中的一个目录>",
       "title": "新对话",
       "text": ""
     }
   }
   ```

3. 轮询并读取本次创建结果。连接器回执为 `requestStatus: "applied"` 时，可用 `result.threadId` 打开新对话。填入 `text` 会发送首条指令，可经中继提交 `GET /api/operations/<operationId>` 回读执行状态。提交超时时，用相同的请求编号和内容重新提交可取回同一个中继任务。

能否写入由运行中的 Codex 握手和接口响应决定。目标编辑校验当前内容和状态的版本摘要，写入后在同一进程回读确认。Codex 暂无原子条件写入接口，桌面和手机同时操作仍可能竞争。请求使用幂等键，结果不确定时先核对对话。

Codex 的手动分叉和历史重写按原始记录中的截点连接历史分页。若分叉指向已归档的 Zstandard 源文件，Python 3.14 的标准库或本机 `zstd` 命令可读取它。来源档案暂不可读时仍可读取该分叉的新消息。

0.7.1 修正桌面握手兼容：观察并转发原生 `initialize` 成功响应后启用通道，不等待 SDK 才会发送的 `initialized` 通知。0.7.0 已启动的透明代理仍在运行旧代码，更新后需要通过 Mac AIRemote 再次正常打开 Codex；单独重启 AIRemote 服务不能替换 Codex 持有的 stdio 代理。

## Android / iOS（Flutter）

Android 0.8.1 起使用 Flutter 组件渲染全部界面：原生路由、侧栏、聊天列表、输入框、队列和目标表单。客户端直接通过 HTTPS API 接入自己的中继，不加载网页 UI；React 网页仍可单独访问。

下载 Releases 中的 `AIRemote-android.apk`，支持 Android 8+。包名和长期签名保留，原版本可覆盖升级。首次填写自己的 HTTPS 服务器地址，再登录该服务器账号；旧版本的地址和登录会话会迁移到加密存储。APK 不内置服务器密码或 agent 凭据。

在应用右上角打开「应用设置与更新」→「账号与设备」，即可查看、配对或解绑电脑。管理员可从该页面进入「管理员」管理邀请、账号和设备；受邀成员可在 App 登录页选择「使用邀请码」。

Android 默认在每次冷启动时检查 GitHub 稳定版。发现新版时会显示当前版本、下载和稍后选项，弹窗内可查看下载进度与校验状态。同一次运行中，同一版本只提示一次。也可以在「应用设置与更新」手动检查或关闭自动检查。

侧栏和遮罩覆盖整屏，内容控件避开系统栏和刘海；不在原生容器外层加空白安全区。键盘通过 Flutter 布局调整。输入框聚焦时从窄胶囊平滑展开；点击空白处或收起键盘后收回，保留草稿和光标。动画期间使用同一个输入控件，支持中文输入状态；普通输入框不显示工作提示文字。项目展开后才拉取对话，选中聊天后才轮询最新消息、状态和队列，向上翻页才读取历史；前台恢复时重新同步，后台停止轮询。

网页与 Flutter 前台会订阅当前会话的更新提示。重连后按事件编号补发。事件过期、中继重启或连接不支持事件订阅时，会继续按需拉取当前对话。事件中只有设备状态或对话更新提示，指令依然走原有发送与回执流程。

文件交给 Android 系统下载管理器；iOS 使用系统分享面板保存文件。更新来自 GitHub Releases，持续显示百分比、已下载大小、总大小和速率；源站没有提供大小时显示不定进度。下载与 SHA-256 校验、安装包签名验证分别显示状态。关闭设置面板不会取消下载，再次打开可查看进度。系统安装需用户确认，并验证包名、递增版本和原安装签名。

iOS 工程与 Android 共用 `lib/` 的界面、同步、队列、目标和下载代码，CI 验证模拟器构建。真机安装、TestFlight / App Store 发布仍需维护者配置 Apple 开发者签名；iOS 更新走苹果分发渠道。

本地构建：Flutter **3.50.0**（框架提交 `ab2912035e160d9cad6306df307576da6128ebdb`）、JDK 21、Android SDK 36 / NDK 28.2.13676358；iOS 需 macOS 和 Xcode。

```sh
flutter pub get --enforce-lockfile
flutter analyze
flutter test
flutter build apk --debug
flutter build ios --simulator --no-codesign
```

正式 APK 使用长期签名密钥，通过 `AIREMOTE_KEYSTORE`、`AIREMOTE_KEYSTORE_PASSWORD`、`AIREMOTE_KEY_ALIAS`、`AIREMOTE_KEY_PASSWORD` 提供，再运行 `flutter build apk --release`。不要丢失签名密钥，否则原应用无法直接升级。

## 开发与发布

```sh
python3 -m unittest discover -s poc -p 'test_*.py'
python3 -m unittest discover -s relay -p 'test_*.py'
python3 -m unittest discover -s deploy -p 'test_*.py'
npm --prefix web ci
npm --prefix web test
npm --prefix web run build
```

真实写入验证脚本必须显式提供授权聊天 ID；单元测试使用隔离合成数据。不要将聊天数据库、截图、日志或测试产物加入 Git。

版本号在 `VERSION`，同步 `pubspec.yaml` 与网页 package 文件；Android versionCode 使用 `major * 1000000 + minor * 1000 + patch`。GitHub Actions 执行回归与构建。签名私钥仅放在维护者私有目录和 Actions Secrets。

常规 CI 和签名发布使用固定的更新响应测试版本解析、下载和 SHA-256 校验。需要核实 GitHub 上已发布的更新时，在 **Build and test** 工作流手动启用 **Check live update feed**，或在本机执行 `flutter test test_live/github_update_test.dart`。

推送 `v<VERSION>` 标签会执行正式发布工作流：测试通过后构建签名 APK、通用 Mac 应用和包含网页的中继包，同时验证 iOS 模拟器构建，统一生成 `SHA256SUMS`，最后发布完整的 GitHub Release。Android 签名通过仓库 Secrets `ANDROID_KEYSTORE_BASE64`、`ANDROID_KEYSTORE_PASSWORD`、`ANDROID_KEY_ALIAS`、`ANDROID_KEY_PASSWORD` 配置；前三者中的 alias 应与 keystore 一致。只在受信任的发布标签中使用这些 Secrets，fork 需配置自己的签名。

```sh
python3 macos/build_app.py --zip dist/AIRemote-macos.zip
python3 tools/package_server.py
git tag "v$(cat VERSION)"
git push origin "v$(cat VERSION)"
```

下载文件和 `SHA256SUMS` 后，Linux 可用 `sha256sum -c SHA256SUMS`，Mac 可用 `shasum -a 256 -c SHA256SUMS`。Mac / 服务端的信任基础是维护者的 GitHub Releases 和 HTTPS；Android 还会要求更新包与原安装包签名一致。自动检查默认开启，Android 安装仍需用户在系统界面确认。

## 范围与限制

已验证 Codex 桌面 `26.1103.60933`、`26.1106.51428`、`26.1111.21308` 和 `26.1117.31558`，以及 DeepSeek Harness `0.2.2-rc.1`。Codex 未提供兼容写入通道时，可继续读取本地历史。

消息按需轮询，不承诺零延迟逐字流式。Mac 休眠或断网会显示离线，不会误判为任务完成。中继不是端到端加密，请保护自己的服务器和配置备份。

## 许可与参考

原创代码采用 [MIT](LICENSE)。依赖与品牌标识见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

- [GitHub Releases API](https://docs.github.com/en/rest/releases/releases)
- [Android PackageManager](https://developer.android.com/reference/android/content/pm/PackageManager)
- [Android FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider)
