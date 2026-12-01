# 实测经验

## 2026-12-01 接手旧材料包

- 同名的解压件与 ZIP 中的上传件、可编辑源件先以 SHA-256 逐份比对，确认相同后沿用已有本地副本检查。证照、续办信息、源码和时间戳附件留在项目私有目录。
- PDF 的实际页数、逐页文本行和 DOCX 中的 XML 段落节点是三种计量。源码和说明书分别保留实际文件名、度量方法和结果，DOCX 缓存页数与旧验收汇报只用于线索。
- 从 Windows 导出的快照与 Git blob 字节不同时，先分开计量精确一致、仅 CRLF 换行差异和实质差异。可对旧项目脚本只复算选取顺序，并在内存对照 DOCX 段落及 PDF 抽取结果。发现 PDF 个别字符缺失时回看对应页与字体，保留差异。打印行数检查不能代替源内容保真检查。
- 核对全量源码先分页后截取的页段。当末页不足整页时，从文件末尾直接取固定行数可能导致后 30 页的边界错位。保留全量页号、每张交存页的原页号和内容哈希。
- 材料包缺回执时把申请状态记录为待核对。旧的填报卡、文件日期和打包记录表示当时准备过材料。经办人当前看到的签章原文、申请状态和补正通知需要单独核证。
- 旧材料若曾由 AI 协助制作，标明参与范围和证据。签章原文未确认时先做只读检查。收到与实际情况不符的承诺时向受理渠道核实处理路径，保留原始记录。
- 经办人要取得系统材料时，用「官网链接、点击路径、识别标志、停留状态、证据获取方式」带做。获取签章原文时从原草稿找预览，顺手核对界面可见动作。试办中逐件记录旧假设被证实或修正的地方。

## 开源对照

[neuralsun 的 MIT 项目](https://github.com/neuralsun/software-copyright-material-generator-skill)给出了冻结源码、功能与证据对照、Office 实测分页和哈希绑定的完整做法。[Fokkyp 的生成流程](https://github.com/Fokkyp/SoftwareCopyright-Skill)用于对照资料清点和代码片段生成的步骤。本技能脚本为独立实现。

## 2026-12-02 跨领域对照

| 来源 | 借鉴的方法 | 适用方式 |
| --- | --- | --- |
| [GOV.UK 分步导航](https://design-system.service.gov.uk/patterns/step-by-step-navigation/) | 顺序清晰，每步有办理动作和入口 | 当前页定位后给单步，保留总路线 |
| [Diátaxis 教程](https://diataxis.fr/tutorials/) | 让第一次使用的人按操作学习 | 文字写页面所见和成功反馈，术语进字段表 |
| [Agent Skills](https://agentskills.io/specification) | 短入口，按需载入资料和脚本 | 详细路径、例子、政策和本地检查放参考文件 |
| [copyright-forge-skill](https://github.com/Rodert/copyright-forge-skill) | 单一事实表，功能声明可追到代码 | 事实、来源和状态逐项检查，冲突字段留空 |
| [ruanzhu-kit](https://github.com/CatCatUncle/ruanzhu-kit) | 用实际渲染文件回读分页和版式 | 校验 PDF 页码、行数和抽取文字 |
| [MongoDB review-skill](https://github.com/mongodb/agent-skills/blob/main/tools/review-skill/SKILL.md) | 结构、内容和验收分阶段 | 三轮分别留下事实、渲染和提交交接的结果 |
