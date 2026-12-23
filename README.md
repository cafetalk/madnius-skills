# bookmark-atlas

把攒了很多年的 Chrome 书签整理成一页可以看的档案，再把书签栏清到只剩在用的。可以每隔一段时间重做一次。

它由两半组成：

- **程序**（这个仓库）：读 Chrome 书签和访问记录、测每个网址还活着没有、生成页面、通过一个小扩展把整理结果写回 Chrome。
- **AI**（你自己的编程助手，Claude Code、Codex、DeepSeek Harness 都行）：给你的书签设计分类、逐条归类、写页面底部的诊断。做法写在 [AGENTS.md](AGENTS.md) 里，在这个文件夹里打开你的助手，说「整理我的书签」。

没有 AI 也能跑，只是所有书签会落在一个「未分类」里。

## 你的数据不在这个仓库里

所有个人内容放在一个单独的数据目录，默认是和本仓库同级的 `bookmark-atlas-data/`，也可以用 `--data 目录` 或环境变量 `BOOKMARK_ATLAS_DATA` 指定。

| 文件 | 内容 |
|---|---|
| `library.json` | 档案本体，按网址做主键。条目只归档不删除 |
| `taxonomy.json` | 你的分类体系，由 AI 生成，纯数据 |
| `my_rules.py` | 可选，手写的归类规则、默认保留规则、公开版要隐去什么 |
| `guide.json` | 页面标题、副标题和底部的诊断文字，每次更新重写 |
| `backups/` | 每次运行前的 Chrome 书签原件 |
| `index.html` | 生成的完整页面 |
| `public/index.html` | 生成的脱敏页面，可以公开 |

数据目录里有你的内网地址和浏览习惯，要托管就放私有仓库。

## 用法

```bash
python3 sync.py            # 读 Chrome，归类新书签，测新网址，生成页面
python3 sync.py --check    # 同上，并把所有网址重新测一遍
python3 sync.py --build    # 只重新生成页面
python3 sync.py --public   # 额外生成脱敏的公开页面
python3 sync.py --patch 文件  # 合并在页面上做的决定（保留、分类、文件夹）
python3 sync.py --build --ai-export        # 导出给 AI 看的书签清单 ai-request.md
python3 sync.py --build --ai-import 文件…  # 导入 AI 给的分类和诊断
python3 chrome_apply.py --write -v   # 把保留清单变成扩展要执行的方案
```

需要 Python 3 和 `curl`，没有第三方依赖。Chrome 用户默认是 `Default`，其他用户用环境变量 `BOOKMARK_ATLAS_PROFILE` 指定。

## 整理一轮的流程

1. `python3 sync.py --check`。此时 Chrome 里书签的位置和顺序是起点。
2. 在数据目录起一个本地网页服务，用 Chrome 打开 `index.html`，在页面上决定留哪些、放哪个文件夹、怎么排。
3. 点「导出保留清单」，然后 `python3 sync.py --patch 导出的文件`。
4. `python3 chrome_apply.py --write -v`，看一遍输出的结构。
5. 在 `chrome://extensions` 打开开发者模式，「加载未打包的扩展程序」选本仓库的 `chrome-apply/`。第二次起只需点工具栏上它的图标。
6. 在打开的页面上核对「这次从 Chrome 移走的」，点「开始整理」。
7. 再跑一次 `python3 sync.py`，被移走的书签在档案里标为已归档。

## 扩展为什么是必须的

开着书签同步时，直接改 Chrome 的书签文件会被云端合并回来；macOS 上用系统脚本新建书签文件夹会让 Chrome 崩溃（Chrome 159 实测）。`chrome.bookmarks` 接口是唯一稳妥的写入方式。

扩展的安全顺序：先在临时文件夹里建好新结构并核对数量，通过后才删旧的。它在三种情况下拒绝执行：Chrome 里有档案没见过的书签（方案过期）、上次中断留下了临时文件夹、书签栏已经和方案一致。

## 不想用编程助手

`--ai-export` 生成的 `ai-request.md` 自带提示词，可以整个上传给任何聊天 AI，把它回复的 JSON 存成文件再 `--ai-import`。注意这等于把书签清单交给那家服务；文件里内网条目只保留了文件夹名，网址里的令牌参数已去掉。这条路只用模拟数据测过，没有拿真实的聊天产品试过。

## 限制

- 页面的配色按最多 8 个大类设计，大类编号用 A 到 H。
- 页面文字是中文。
- 只在 macOS 的 Chrome 上实际用过；Windows 和 Linux 的书签路径写了但没有验证。
