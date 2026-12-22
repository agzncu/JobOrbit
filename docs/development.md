# 本地开发与验证

只想使用桌面版时，请按[下载与启动](../README.md#下载与启动)操作。以下步骤适用于 Windows x64 源码开发。建议在较短的英文目录中克隆项目，确保 `python`、`node`、`npm.cmd` 在 PATH 中可用。当前验证环境为 Python 3.14、Node.js 24 和 PowerShell。安装依赖需要联网。

## 启动两个前端

从仓库根目录运行以下命令。

```powershell
.\scripts\setup.ps1
.\scripts\start.ps1
```

访问 [本地工作台](http://127.0.0.1:18010/) 和 [简历工作台](http://127.0.0.1:18010/resume-studio/)。端口冲突时可使用 `.\scripts\start.ps1 -Port 18020`。按 Ctrl+C 结束预览。

首次安装会在项目内创建 Python 虚拟环境，按两份锁文件安装 npm 依赖，构建 Vue 和 Electron。为避免重复下载 Electron，安装命令关闭了 npm 生命周期脚本。完整桌面程序由下方的 Windows 打包流程生成。

预览使用临时目录和进程内 SQLite，默认关闭模型、邮箱与自动任务，退出后清空。它适合页面和 API 联调。PostgreSQL、桌面浏览器、真实采集、邮箱和模型连接需在隔离的桌面环境另行验收。请勿在预览中输入真实凭据。需要单独开发后端时可参考 [环境变量示例](../.env.example)，预览命令不会加载个人配置。

## 改动后的测试

编辑主工作台静态文件后刷新页面即可。改动 Vue 或 TypeScript 后运行构建，重新加载工作台。后端代码变更后重启预览。

```powershell
.\scripts\build.ps1
npm.cmd --prefix desktop test
Push-Location backend
..\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
Pop-Location
```

桌面测试覆盖导航与进程间通信规则。后端测试使用构造数据验证实习匹配、ATS、两个页面和关键路由，不访问真实邮箱或模型。各模块间的依赖见[技术架构](architecture.md)。

## 从源码生成 Windows 测试包

此流程复用 v0.0.1 的 Windows 原生运行组件。先从 [Releases](https://github.com/agzncu/JobOrbit/releases) 取得原始 ZIP，保持压缩状态。脚本检查固定的 SHA-256，拒绝其他文件。请选择新的输出文件名，并预留至少 4 GB 可用空间。

```powershell
.\scripts\package.ps1 -BaseZip D:\Downloads\JobOrbit-v0.0.1-Windows-x64.zip -OutputZip D:\Build\JobOrbit-local.zip
```

脚本重新编译前端与 Electron 主进程，从源码装配后端，以原包提供 Electron 可执行文件、Python、PostgreSQL、Chromium、Node.js 和 Codex 等依赖。构建过程将工作台还原到运行时预期的 `app/apps/web/` 路径，重算资源清单，执行启动前检查并生成新的 ZIP 和 SHA-256。构建产物与原 ZIP 的校验值会不同。

- 原生运行组件依赖原版 ZIP。变更这些组件时需单独更新构建流程并重新验收。
- [打包脚本](../scripts/package.py) 默认沿用已验证的文件清单。新增后端或工作台文件时将其加入清单，避免只在开发环境生效。新增桌面资源时同步检查 [Electron 打包脚本](../desktop/packaging/bundle.cjs)。
- 运行时使用的脚本在 `backend/scripts/`，开发和打包入口在顶层 `scripts/`。简历构建结果、个人配置、数据库、依赖和桌面压缩包不随源代码提交。
- 完成打包后，使用新的可写目录手动检查首次启动、简历切换、岗位刷新、托盘退出和重启。预检不覆盖真实联网业务。
