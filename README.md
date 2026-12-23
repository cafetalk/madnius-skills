# madnius-skills · 疯言疯语的二哥

视频里做过的东西和一些奇思怪想，做成了可以直接装进 AI 编程助手的 skill。

| skill | 一句话 | 对助手说 |
|---|---|---|
| [chrome-bookmark-atlas](skills/chrome-bookmark-atlas/) | 给 14 年的收藏夹看个病：整理成档案页，清掉再也不会点开的 | 「整理我的书签」 |

## 安装

**Codex、DeepSeek Harness、Cursor、Gemini CLI 等支持 [Agent Skills](https://agentskills.io) 的助手：**

```bash
npx skills add cafetalk/madnius-skills -g
```

**Claude Code：**

```
/plugin marketplace add cafetalk/madnius-skills
/plugin install madnius-skills
```

**不想装任何东西：** 把仓库下载下来，在 `skills/` 下对应的文件夹里打开你的助手，让它先读 `SKILL.md`。

装好后重启助手，照上表说那句话。

## 说明

- 每个 skill 自己的文件夹里有 README，写了它会读什么、写什么、联不联网。
- 你的数据只留在你自己的电脑上，不在这个仓库里。
- MIT 协议。
