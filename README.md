# madnius-skills · 疯言疯语的二哥

视频里做过的东西和一些奇思怪想，做成了可以直接装进 AI 编程助手的 skill。

| skill | 一句话 | 对助手说 |
|---|---|---|
| [chrome-bookmark-atlas](skills/chrome-bookmark-atlas/) | Chrome 书签整理：分类、查死链、清理收藏夹，生成知识图谱和星图。给收藏夹做一次全面占星与清理 | 「整理我的书签」 |

## 安装

**一条命令，Claude Code、Codex、Cursor、Gemini CLI 等几十种助手通用：**

```bash
npx skills add cafetalk/madnius-skills -g
```

它把 skill 放进 `~/.agents/skills/`，再链接给你电脑上装了的助手。需要 Node.js。安装器是 Vercel 的开源项目 [skills](https://github.com/vercel-labs/skills)。

**DeepSeek Harness 等不在安装器名单里的助手：** 同一条命令装完后，让助手读 `~/.agents/skills/chrome-bookmark-atlas/SKILL.md`。

**Claude Code 也可以当插件装：**

```
/plugin marketplace add cafetalk/madnius-skills
/plugin install madnius-skills@madnius-skills
```

**不想装任何东西：** 把仓库下载下来，在 `skills/` 下对应的文件夹里打开你的助手，让它先读 `SKILL.md`。

装好后重启助手，照上表说那句话。

## 说明

- 每个 skill 自己的文件夹里有 README，写了它会读什么、写什么、联不联网。
- 你的数据只留在你自己的电脑上，不在这个仓库里。
- MIT 协议。
