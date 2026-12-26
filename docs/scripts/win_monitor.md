# Windows 游戏性能监控

在 Windows 上监控本机时，安装 Python 3.9 或更高版本，保留整个 `script/win_monitor/` 文件夹，双击 `start.bat` 即可打开本机面板。无需 SSH。运行 `start.bat --no-open` 可跳过自动打开浏览器。按 **Ctrl+C** 停止，不设置开机启动。

在 Mac 或 Linux 上通过 SSH 读取 Windows 性能计数器，边玩游戏边在另一台电脑的浏览器里查看负载。工具手动运行，无需在 Windows 上安装服务或设置自启动。

## 准备与启动

- 监控端需要 Python 3.9+ 和 OpenSSH 客户端，仅用 Python 标准库。
- Windows 端需要已启用的 SSH 服务、Windows PowerShell 5.1 和可读取的性能计数器。先在监控端配置 SSH 别名 `win`，核实主机指纹并完成密钥登录。
- 保留整个 `script/win_monitor/` 目录。`monitor.py` 会读取同目录的 `sample.ps1` 和 `index.html`。

在仓库根目录执行以下命令。第一条应直接显示 Windows 用户名。

```sh
ssh -o BatchMode=yes win whoami
python3 script/win_monitor/monitor.py --open
```

macOS 也可双击目录里的 `启动监控.command`。省略 `--open` 时手动访问 [本机面板](http://127.0.0.1:18765/)。浏览器连接监控端的回环地址，Windows 端只需 SSH。

## 观察与导出

进入实际游戏场景，切换 1、3、5 分钟窗口对比峰值与持续负载。约每 2 秒采样一次，短暂卡顿可能落在两次采样之间。

| 指标 | 读数含义 |
| --- | --- |
| CPU | 各逻辑处理器的忙碌时间及平均值 |
| GPU | 汇总各进程在同一引擎的时间，再取最忙引擎的占用率。采样时刻会影响与任务管理器的差异 |
| 内存与显存 | 系统可见内存和独立显存用量。显存总量读取 Radeon 注册表项，多卡时按独立显存用量选择适配器 |
| 网络 | 已连接物理网卡的下载和上传速度合计，包含局域网流量。CSV 使用字节/秒 |
| 磁盘 | 面板预设 C、E、D 三个盘符，显示物理盘活动时间及读写速率。同盘多分区只显示首个匹配盘符 |

如需保留数据，停止前点击「导出 CSV」。导出包含内存中最近 7200 条样本，时间为 UTC。关闭网页仍会采集，在启动终端按 **Control+C** 停止并清空历史。

## 排查问题

- **无法连接**　先检查上面的 SSH 测试是否成功。若本机端口 18765 已占用，检查是否已启动另一个实例。
- **读数为横线**　检查 GPU 驱动、性能计数器权限和物理网卡连接。网页不采集游戏 FPS 或温度，负载提示仅供参考。

## 三台设备共用面板

在 Windows 服务器上运行 `hub.py`。它在本机采集 WinServer，通过 SSH 别名 `win` 读取游戏电脑，并通过服务器回环端口 18766 接收 Mac 主动发来的数据。以下命令都在各自的 `script/win_monitor` 目录执行。

1. 在服务器配置好到游戏电脑的 SSH 密钥登录。默认执行 `python hub.py`，面板仅在本机开放。若需局域网访问，按实际网卡和受信任网段替换示例地址。自定义 SSH 配置可追加 `--ssh-config ssh_config`。

   ```powershell
   python hub.py --bind 192.168.1.20 --allow 192.168.1.0/24
   ```

2. 在 Mac 上配置 SSH 别名 `winserver` 并核实主机指纹。服务器需允许 SSH 转发至自身的 `127.0.0.1:18766`。Mac 无需开启远程登录。

   ```sh
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements-mac.txt
   ./mac.command
   ```

3. 用浏览器访问服务器地址的 18765 端口，点击 Win、WinServer 或 Mac。每台各保留最近 7200 条记录，CSV 只导出当前设备。超过 12 秒未收到样本显示离线，仍可查看上次数据。停止前请先导出，普通重启会清空记录。

面板使用明文 HTTP，允许网段内的设备无需登录即可读取数据。请仅在可信局域网使用，不要向公网映射端口。Mac 端按 Control+C 停止，服务器继续监控两台 Windows。Mac 采用 en 系列网卡合计和全盘读写速率，GPU 依赖 IOAccelerator 提供的数据，不支持的指标显示横线。

如需隐藏终端，在同一目录执行一次 `python3 build_mac_apps.py`，再双击「启动Mac采集.app」或「停止Mac采集.app」。请保留应用与脚本的相对位置。两个应用均不添加登录项。
