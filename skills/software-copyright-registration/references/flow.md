# 软著首次登记路线图

绿色是我能帮你整理和复核的步骤，蓝色是系统操作，橙色是需要按实际页面判断的分支。路线图是办理示意。具体界面按[官网操作卡](portal-guide.md)逐屏走。

```mermaid
flowchart TD
    Start["从真实软件开始<br/>查已有草稿、回执和补正通知"] --> Existing{"已经有案子？"}
    Existing -->|"尚未开始或继续旧草稿"| Identity["登录并完成实名<br/>软件登记 → R11"]
    Existing -->|"有回执或通知"| Track["打开原申请<br/>读当期状态或补正通知"]
    Identity --> Facts["核对名称、版本、权属和日期<br/>确定那一版源码"]
    Facts --> Rules["查看本案签章原文<br/>核对实际开发与材料来源"]
    Rules --> Match{"承诺与事实相容？"}
    Match -->|"未知或冲突"| Ask["留在草稿或预览<br/>向受理渠道核实"]
    Ask --> Rules
    Match -->|"已经核实"| Materials["整理鉴别和证明材料<br/>验事实，验 PDF"]
    Materials --> Fill["在原草稿填报、上传<br/>从系统下载签章页"]
    Fill --> Sign["申请人按系统要求签章<br/>回传并核对当次材料"]
    Sign --> Submit["核准后提交<br/>保存提交凭据"]
    Submit --> Track
    Track --> State{"系统显示什么状态？"}
    State -->|"受理或审查中"| Track
    State -->|"要求补正"| Fix["按通知和期限改当前件<br/>复验，按要求重签或上传"]
    Fix --> Track
    State -->|"已登记"| Archive["下载并核对证书<br/>和提交件一起留档"]
    classDef work fill:#e2f3e8,stroke:#448568,color:#132d20
    classDef system fill:#e6efff,stroke:#517dc1,color:#14294a
    classDef decision fill:#fff1d9,stroke:#a86e23,color:#3b250d
    class Start,Facts,Materials,Fix,Archive work
    class Identity,Rules,Fill,Sign,Submit,Track system
    class Existing,Match,Ask,State decision
```

我会从你实际所在的位置接着做。看不懂字段时查[字段准备表](field-prep.md)，想让 AI 从当前屏开始时用[提示词卡](prompts.md)。
