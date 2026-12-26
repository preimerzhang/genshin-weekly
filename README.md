# 原神周记

Windows 本地周计划工具。可以导入 Markdown 任务、勾选完成情况、结转未完成的任务并撤回结转，记录科研阅读、生成周报草稿。支持托盘提醒、课表免打扰、点击音效和 13 套角色主题。

公开版内置 13 套配色和本地绘制的星空山景，无需联网或另找插画。

## 在 Windows 上运行

已在 Python 3.11 和 PyQt5 5.15.7 环境测试。打开项目目录，在 PowerShell 运行以下命令。

```powershell
python -m pip install -r requirements.txt
python main.pyw
```

在「导入计划」里粘贴清单，核对日期后点「合并选中任务」。示例如下，使用时改成当周日期。

```markdown
- [ ] 2026-12-21 【必做】整理本周计划
- [ ] 2026-12-22 【弹性】阅读一篇论文
```

用 Ctrl + N 新建任务，Ctrl + F 搜索，Ctrl + T 回到今天。关闭窗口后可从系统托盘重新打开或退出。

任务、阅读记录、周报草稿和课表存在 `%LOCALAPPDATA%\GanyuWeek`。仓库只保存程序和运行资源。换设备时需另行备份和迁移个人数据。

## 可选的 Windows 启动器

登录自启需要同目录的 `原神周记.exe`。本仓库提供启动器源码。它默认使用 `G:\anaconda\pythonw.exe`，若安装位置不同，先修改 [启动器.cs](启动器.cs) 中的解释器及 PATH 路径，再在项目根目录编译。

```powershell
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /codepage:65001 /target:winexe /win32icon:journal.ico /out:原神周记.exe 启动器.cs
```

## 检查

```powershell
python -m unittest discover -s tests
python main.pyw --check
python tests/ui_smoke.py
python tests/gallery_ui.py
```

## 可选的本地主题图

本项目为非官方个人工具。仓库不含角色原图。用户可以在 main.pyw 旁新建 `fanart` 文件夹，放入自己有权使用的图片，重启程序即可。文件缺失或无法解码时自动使用内置山景。建议横图宽高比为 1.86，竖图会被居中裁剪。依次查找 png、jpg、jpeg 三种扩展名。该文件夹默认不提交到 Git。

| 主题 | 文件名示例 |
| --- | --- |
| 甘雨 | ganyu.png |
| 芙宁娜 | furina.png |
| 宵宫 | yoimiya.png |
| 至冬女皇 | tsaritsa.png |
| 纳西妲 | nahida.png |
| 雷电将军 | raiden.png |
| 八重神子 | yae.png |
| 神里绫华 | ayaka.png |
| 胡桃 | hutao.png |
| 刻晴 | keqing.png |
| 凝光 | ningguang.png |
| 妮露 | nilou.png |
| 娜维娅 | navia.png |
