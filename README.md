# 软著登记，一屏一步

第一次给小程序、网站或 App 办中国大陆软件著作权登记，可以从这里开始。我从你现在看到的页面接手，每次说明点哪里、填什么、看到什么算完成。

**只看教程**，打开[官网操作卡](skills/software-copyright-registration/references/portal-guide.md)。**用 AI 带做**，复制下面这句。已有草稿时，从最后一个看得懂的页面接着走。

> 请用软件著作权登记技能带我办 R11。先查我已有的资料和申请状态。需要我操作时，一次只给当前一屏，写清官网链接、点什么、这一栏从哪里取值、看到什么就停。

## 从哪里开始

| 你现在的情况 | 打开哪一页 |
| --- | --- |
| 第一次办，还没登录 | [从入口和实名认证开始](skills/software-copyright-registration/references/portal-guide.md) |
| 已经有草稿或手头有旧材料 | [从当前页接续的提示词](skills/software-copyright-registration/references/prompts.md) |
| 分不清开发方式、发表日期和权利取得 | [术语与字段准备表](skills/software-copyright-registration/references/field-prep.md) |
| 想知道全程还有几步 | [首次登记路线图](skills/software-copyright-registration/references/flow.md) |
| 准备上传、签章或补正 | [三轮验收与本地命令](skills/software-copyright-registration/references/workflow.md) |
| 先不登录，或有几款软件需要一起准备 | [分案整理现有材料与交叉查重](skills/software-copyright-registration/references/offline-preparation.md) |

```mermaid
flowchart LR
    A["找对申请主体"] --> B["打开 R11 或继续原草稿"]
    B --> C["核对版本与签章承诺"]
    C --> D["核对表单、源码和说明书"]
    D --> E["签章与提交"]
    E --> F["保存回执<br/>跟进补正或证书"]
```

新版申请表的公开信息提示签章承诺可能涉及 AI 参与开发、撰写文档及生成登记材料。走到签章时，对照**本案系统原文和真实情况**。不知道规则或发现冲突时，可以清点材料、核对来源和做只读预检，也可以先向受理机构核实。[官方来源与签章核验](skills/software-copyright-registration/references/official-rules.md)

## 在 AI 里用

- **支持 Agent Skills**，把 [skills/software-copyright-registration](skills/software-copyright-registration/) 整个目录导入你的工具。使用 Codex 时，发送「用 `$skill-installer` 安装下面链接里的软著技能」，附上[公开技能目录](https://github.com/suhao1314/software-copyright-registration/tree/main/skills/software-copyright-registration)。重新加载后用 `$software-copyright-registration` 调用。[Codex Skills 文档](https://developers.openai.com/codex/skills/)
- **普通聊天工具**，把 [SKILL.md](skills/software-copyright-registration/SKILL.md) 和本阶段的参考文件给它，或从[提示词卡](skills/software-copyright-registration/references/prompts.md)复制对应段落。提示词里的演练示例只用于学习。

身份材料、回执、源码和签章只保存在私有工作目录。应用截图带有真实信息时，遮住姓名、证件号、联系方式、二维码、印章和申请号，再把涉及本步的局部拿来问。

## 本地预检

四个脚本均在本地运行。用 Python 3.10 或更新版本，核对 Git 基线时需有 Git。PDF 预检需要单独安装 PyMuPDF 1.24 至 1.x，导入名为 `pymupdf`。只看教程和提示词时可直接打开 Markdown。

| 脚本 | 用途 |
| --- | --- |
| [case_status.py](skills/software-copyright-registration/scripts/case_status.py) | 建申报记录、指出缺项、检查材料和验收摘要 |
| [check_baseline.py](skills/software-copyright-registration/scripts/check_baseline.py) | 将按顺序选择的源码与冻结的 Git 提交比较 |
| [audit_materials.py](skills/software-copyright-registration/scripts/audit_materials.py) | 检查实际 PDF 页数、页眉、连续页码和正文行数，可与 DOCX 交叉校验 |
| [compare_inventories.py](skills/software-copyright-registration/scripts/compare_inventories.py) | 比较多份私有源码清单的完整文件字节，按清单序号返回匹配，便于检查共用模板和业务实现 |

在仓库根目录试一下离线入口。

```bash
python skills/software-copyright-registration/scripts/case_status.py --help
python skills/software-copyright-registration/scripts/check_baseline.py --help
python skills/software-copyright-registration/scripts/audit_materials.py --help
```

具体用法见[工作流](skills/software-copyright-registration/references/workflow.md)。脚本结果反映本地材料的检查情况，正式申报状态以系统回执和通知为准。

## 贡献与许可

安装 PyMuPDF 后，可以运行 `python -m unittest discover -s tests -v`，用虚构材料复查链接、空白申报状态、Git 基线和 PDF 行数。GitHub 的 Offline checks 也运行这组测试。

发现官网变化时，可以提交 Issue，说明核对日期、公开来源和受影响的步骤。使用虚构示例或脱敏截图。公开指南和脚本采用 [MIT 许可证](LICENSE)。参考项目与采用的方法列在[实测经验](skills/software-copyright-registration/references/field-lessons.md)。
