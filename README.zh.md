# niche-radar

**用免费数据挖掘被忽视的 App 市场缝隙 —— 专为非英语市场打造。**

[English](./README.md)

niche-radar 从**免费公开数据源**采集**需求信号**(人们在搜什么)和**供给信号**(已有哪些 App、
做得好不好),再给两者之间的**缝隙**打分。缝隙大 = 真实需求但现有 App 服务得差。

和以英语为中心的创意库不同,niche-radar 把**非英语市场当一等公民**:新增一个市场
(波兰、土耳其、越南……)是**加一个配置文件,不是改代码**。

> ⚠️ Alpha 阶段。1.0 之前 API 和打分模型可能变动。

## 安装

niche-radar 以 **agent skill** 形态发布 —— 说人话就行,宿主模型替你驱动 CLI、挑出少数值得探测的
搜索词(因此很快)、读打分输出、写出**可读、带引用**的简报。**不用任何 LLM key** —— 综述由宿主
模型完成。

**Claude Code**(推荐):
```
/plugin marketplace add xinqiguo1/niche-radar
/plugin install niche-radar
```

**其他 Agent-Skills 宿主**(Codex、Cursor、Copilot、Gemini CLI……)经由开放的
[Skills CLI](https://github.com/vercel-labs/skills):
```bash
npx skills add xinqiguo1/niche-radar -g
```

然后直接问:*"日本市场里语言学习类 App 有哪些没人做好的缝隙?"*

装 skill 拿到的是**指令**;首次使用时,skill 会直接从本仓库装 Python **引擎** —— **不走 PyPI**、
无需手动 clone:
```bash
pip install "niche-radar @ git+https://github.com/xinqiguo1/niche-radar"
```
skill 规范在 [`skills/niche-radar/SKILL.md`](./skills/niche-radar/SKILL.md),是模型如何调用它的
唯一真相源。

> 想用原始 CLI?它暴露的六个命令和 skill **完全一致** —— 见下方[快速开始](#快速开始)。

## 差异化

- **多渠道,全免费。** Google 自动补全(需求)、Apple 榜单 + iTunes 搜索(供给)、
  App Store / Google Play 差评(抱怨)、Reddit(英语需求)。核心流程无需任何付费 API key。
- **非英语优先。** Locale 即数据文件。市场是 `(国家 → 语言)`,一个语言文件可服务多个市场
  (如 `es` 同时驱动西班牙和墨西哥)。
- **对网络诚实。** 部分免费源会因你的网络/地区被阻断或限流(Apple SNI 阻断、欧盟 GDPR 墙、
  Reddit 403)。源会**优雅降级**,CLI 会明确告诉你哪些渠道是活的。

## 快速开始

niche-radar 是**自包含**的 —— clone 仓库后本地安装即可,**无需 PyPI**。

```bash
git clone https://github.com/xinqiguo1/niche-radar && cd niche-radar
pip install -e .                 # 核心流程 —— 装好 `niche-radar` 命令
pip install -e '.[play]'         # + Google Play 差评文本(可选,较重)
# 完全不想安装?直接从源码跑:
#   PYTHONPATH=src python -m niche_radar markets

niche-radar markets              # 列出可用市场

# 聚焦扫描(推荐)—— 给个主题,只探十几个词(~1 分钟):
niche-radar scan --markets jp --query "language learning" \
  --sources google_suggest,apple_charts,itunes_supply,apple_reviews \
  --max-phrases 12 --review-top-n 5 --char-limit 8 --skip-genres

# 全市场扫描(不给主题)—— 全面但慢(要探几百个词):
niche-radar scan --markets jp
```

scan 会把原始数据和 `report.md` 写到 `./niche-radar-data/` 下。

> **为什么要 `--query`?** 供给侧对每个需求词都要查一次 App Store,而那个接口被限流到 ~3.2s/次。
> 聚焦主题 = 十几次探测(快);全市场 = 几百次(几分钟)。少而精,别贪广。

### 命令

| 命令 | 作用 |
|---|---|
| `markets` | 列出可用市场 |
| `collect` | 按依赖顺序为指定市场跑采集源 |
| `analyze` | 缝隙分数 + 需求聚类 + 差评主题 + 跨市场对比 |
| `report` | 从已有分析重新渲染缝隙报告 |
| `scan` | `collect` → `analyze` 一条龙 |
| `rivals` | 对你给的查询深扒真实竞品集 |

```bash
# 某个选题看起来有戏后,深扒它的真实竞品:
niche-radar rivals --market it --queries "quiz patente,patente b,esame patente"

# 也可拆开:采集一次,之后反复重算/重渲染而不重新抓取:
niche-radar collect --markets jp --query "language learning" --out ./nr-data
niche-radar analyze --markets jp --out ./nr-data    # 缝隙分数 + 二级摘要
niche-radar report  --markets jp --out ./nr-data    # 仅重新渲染 report.md
```

每个命令都接受 `--out`(工作区根)、`--day`(日期目录覆盖)、`--locales-dir`(额外 locale 叠加)。
跑 `niche-radar <命令> --help` 看完整 flag。**CLI 和 Claude skill 暴露完全相同的六个命令** ——
用哪个都不少功能。

## 工作原理

```
需求  (google_suggest, reddit)     ─┐
                                     ├─►  缝隙 = 需求 × 供给弱度 × 竞品数甜点
供给  (apple_charts, itunes,        ─┘
       apple_reviews, play_reviews)
```

- **需求**:补全 rank × 深度权重(种子直接弹出的短语,比靠字符扩展撬出来的更值钱)。
- **供给弱度**:`1 − supply_quality`,supply_quality 融合竞品均分、评分量、更新新鲜度、
  本地化率(各占 25%)。
- **竞品数甜点**:3–25 个竞品得分最高(真品类 + 有空间);0–2 多为噪声,40+ 是饱和红海。

## 新增一个市场(核心卖点)

1. 参照 `src/niche_radar/data/locales/_schema.md`。
2. 把一个 `pl.toml`(seeds、stop words、抱怨词表)放进某个目录。
3. 在同目录的 `_markets.toml` 里加一个 `pl` 块。
4. 跑起来 —— 不改任何 Python:

```bash
niche-radar markets --locales-dir ./mylocales        # pl 已列出
niche-radar scan --markets pl --locales-dir ./mylocales
```

`$NICHE_RADAR_LOCALES` 环境变量是同样效果的全局版。

## 已知限制(免费数据很糙)

- Google 补全是**语言级而非国家级** —— 它忽略 `gl` 地理参数,所以 `es` 和 `mx` 返回几乎相同的
  短语。国家级区分仍靠 App Store 的 `country` 参数在供给侧实现。
- Google 补全必须带 `oe=utf-8`,否则非拉丁文字返回乱码(已内部处理)。
- 泰语(及其他无空格文字)从补全分词不可靠;相关聚类需谨慎看待。
- Apple 域名(`itunes.apple.com`、`apps.apple.com`)在部分网络会间歇性被 SNI 阻断;
  这些源会带原因自动跳过,而不是崩溃。
- Google Play 搜索在欧盟国家撞 GDPR 同意墙;那里的差评文本回退到(更薄的)iOS 侧。

## 许可证

Apache-2.0。见 [LICENSE](./LICENSE)。
