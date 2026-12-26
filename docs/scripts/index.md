# 脚本文档

这里包含了所有脚本的详细文档，包括用途、使用方法和示例。

## 可用脚本

- [kill_app.sh](./kill_app.md) - 快速结束Linux系统程序的脚本
- [linux_limit.sh](./linux_limit.md) - 目录大小限制相关的脚本
- [get_ip.sh](./get_ip.md) - 在termux中获取本机IP地址的脚本
- [uninstall_docker.sh](./uninstall_docker.md) - Docker卸载脚本
- [disable_docker.sh](./disable_docker.md) - 彻底禁用Docker并防止重新安装
- [enable_docker.sh](./enable_docker.md) - 重新启用Docker
- [fix_env.sh](./fix_env.md) - 将环境变量永久固定到shell配置文件
- [upload_to_box.sh](./upload_to_box.md) - 上传文件到文件快递柜的脚本
- [port_forward.sh](./port_forward.md) - IPsec VPN端口转发管理工具
- [download_cbz_interactive.py](./download_cbz_interactive.md) - cloudme.one漫画章节下载工具
- [cbz2pdf.py](./cbz2pdf.md) - CBZ漫画档案转PDF转换工具
- [win_monitor](./win_monitor.md) - Windows 游戏性能监控

## 如何使用这些脚本

脚本类型不同，运行方式也不同：

### Shell 脚本（.sh）

```bash
# CNB
wget https://cnb.cool/SDCOM/shit/-/git/raw/main/script/script_name.sh && sudo chmod +x ./script_name.sh && sudo ./script_name.sh

# Github
wget https://github.com/SDCOM-0415/shit/raw/refs/heads/main/script/script_name.sh && sudo chmod +x ./script_name.sh && sudo ./script_name.sh
```

### Python 脚本（.py）

```bash
# CNB
wget https://cnb.cool/SDCOM/shit/-/git/raw/main/script/script_name.py && python script_name.py

# Github
wget https://github.com/SDCOM-0415/shit/raw/refs/heads/main/script/script_name.py && python script_name.py
```

具体的使用方法和参数请参考各个脚本的详细文档。

## 项目仓库

CNB：https://cnb.cool/SDCOM/shit/

Github：https://github.com/SDCOM-0415/shit/

## © 作者

SDCOM