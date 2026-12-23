# chrome-bookmark-atlas · Chrome 书签整理：分类、查死链、清理收藏夹

> 给你的 Chrome 收藏夹做一次全面占星与清理，生成知识图谱和星图。
>
> 存了就是看了，看了就是会了。

我的 Chrome 里攒了 14 年、一千两百多个书签。让 AI 一个个去敲门之后发现：八成我再也没点开过，两成已经打不开了。吉他谱存了近百条，基本是存下那一刻就算练过了。

这个 skill 做三件事：把所有书签整理成一页能看的档案（知识图谱、时间星图、每个网址是死是活）。知识图谱是一张 ontology 视图，大类、小类、网站、书签之间的关系一眼看清；星图按收藏的年份排开，哪年迷上了什么都在上面；让 AI 给你的收藏习惯写一份诊断；把书签栏清到只剩你真在用的。可以隔一段时间重做一次。

## 安装

装法见[合集首页](../../README.md#安装)。装好后对你的编程助手说一句「整理我的书签」。

## 它会碰什么

先跑这条，只列出会读什么、写什么，不做任何事：

```bash
python3 scripts/sync.py --preflight
```

- **读**：Chrome 的书签文件和访问记录（只取每个网址的访问次数和最近访问时间）。
- **写**：只写你的数据目录，默认 `~/chrome-bookmark-atlas-data`。
- **联网**：对每个书签网址发一次请求，看它还活着没有。不上传任何关于你的东西。
- **改 Chrome**：脚本从不改。只有那个小扩展会改书签，而且只在你自己点了按钮之后。它先建好新的、核对数量，才删旧的。
- **AI 看到什么**：你的助手会读到书签的标题、网址、文件夹和是否用过。内网地址只给它文件夹名，网址里像令牌的参数会先去掉。

## 它由两半组成

- **程序**（这个目录）：读 Chrome 书签和访问记录、测每个网址还活着没有、生成页面、通过一个小扩展把整理结果写回 Chrome。
- **AI**（你自己的编程助手，Claude Code、Codex、DeepSeek Harness 都行）：给你的书签设计分类、逐条归类、写页面底部的诊断。做法写在 [SKILL.md](SKILL.md) 里。

没有 AI 也能跑，只是所有书签会落在一个「未分类」里。

## 你的数据不在这个仓库里

所有个人内容放在一个单独的数据目录，默认是 `~/chrome-bookmark-atlas-data`，也可以用 `--data 目录` 或环境变量 `BOOKMARK_ATLAS_DATA` 指定。

| 文件 | 内容 |
|---|---|
| `library.json` | 档案本体，按网址做主键。条目只归档不删除 |
| `taxonomy.json` | 你的分类体系，由 AI 生成，纯数据 |
| `my_rules.py` | 可选，手写的归类规则、默认保留规则、公开版要隐去什么 |
| `guide.json` | 页面标题、副标题和底部的诊断文字，每次更新重写 |
| `backups/` | 每次运行前的 Chrome 书签原件 |
| `index.html` | 生成的完整页面 |
| `chrome-apply/` | 清理用的 Chrome 扩展，带着这一轮的方案 |
| `public/index.html` | 生成的脱敏页面，可以公开 |

数据目录里有你的内网地址和浏览习惯，要托管就放私有仓库。

## 用法

在这个 skill 的目录里运行：

```bash
python3 scripts/sync.py --preflight  # 只说会读写什么，不动任何东西
python3 scripts/sync.py            # 读 Chrome，归类新书签，测新网址，生成页面
python3 scripts/sync.py --check    # 同上，并把所有网址重新测一遍
python3 scripts/sync.py --build    # 只重新生成页面
python3 scripts/sync.py --public   # 额外生成脱敏的公开页面
python3 scripts/sync.py --patch 文件  # 合并在页面上做的决定（保留、分类、文件夹）
python3 scripts/sync.py --build --ai-export        # 导出给 AI 看的书签清单 ai-request.md
python3 scripts/sync.py --build --ai-import 文件…  # 导入 AI 给的分类和诊断
python3 scripts/chrome_apply.py --write -v   # 把保留清单变成扩展要执行的方案
```

需要 Python 3 和 `curl`，没有第三方依赖。Chrome 用户默认是 `Default`，其他用户用环境变量 `BOOKMARK_ATLAS_PROFILE` 指定。

## 整理一轮的流程

1. `python3 scripts/sync.py --check`。此时 Chrome 里书签的位置和顺序是起点。
2. 在数据目录起一个本地网页服务，用 Chrome 打开 `index.html`，在页面上决定留哪些、放哪个文件夹、怎么排。
3. 点「导出保留清单」，然后 `python3 scripts/sync.py --patch 导出的文件`。
4. `python3 scripts/chrome_apply.py --write -v`，看一遍输出的结构。
5. 在 `chrome://extensions` 打开开发者模式，「加载未打包的扩展程序」选数据目录里的 `chrome-apply/`。第二次起只需点工具栏上它的图标。
6. 在打开的页面上核对「这次从 Chrome 移走的」，点「开始整理」。
7. 再跑一次 `python3 scripts/sync.py`，被移走的书签在档案里标为已归档。

## 扩展为什么是必须的

开着书签同步时，直接改 Chrome 的书签文件会被云端合并回来；macOS 上用系统脚本新建书签文件夹会让 Chrome 崩溃（Chrome 159 实测）。`chrome.bookmarks` 接口是唯一稳妥的写入方式。

扩展的安全顺序：先在临时文件夹里建好新结构并核对数量，通过后才删旧的。它在三种情况下拒绝执行：Chrome 里有档案没见过的书签（方案过期）、上次中断留下了临时文件夹、书签栏已经和方案一致。

## 不想用编程助手

`--ai-export` 生成的 `ai-request.md` 自带提示词，可以整个上传给任何聊天 AI，把它回复的 JSON 存成文件再 `--ai-import`。注意这等于把书签清单交给那家服务；文件里内网条目只保留了文件夹名，网址里的令牌参数已去掉。这条路只用模拟数据测过，没有拿真实的聊天产品试过。

## 限制

- 页面的配色按最多 8 个大类设计，大类编号用 A 到 H。
- 页面文字是中文。
- 只在 macOS 的 Chrome 上实际用过；Windows 和 Linux 的书签路径写了但没有验证。
