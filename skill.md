文件放这里：`<你的 skills 目录>/frontend-tool-builder/SKILL.md`。下面整份直接复制进去，中文写的，技术术语和代码保留英文是必须的，因为 CSS 属性、API 名没法翻译。

---

```markdown
---
name: frontend-tool-builder
description: >
  在 DeepSeek Harness 工作区内构建、修改、调试小工具前端页面与 UI 组件。
  覆盖需求压缩、技术栈选择、布局样式、交互与状态、响应式、无障碍、
  浏览器内验证与交付。
  当用户要求做前端页面、小工具、组件、界面、交互、表单、计算器、待办、
  仪表盘、落地页区块，或提到 HTML、CSS、JavaScript、TypeScript、React、
  Vue、Svelte、Tailwind、index.html、.tsx、.jsx、.vue、.css、布局、
  样式、响应式、动画、暗色模式、无障碍时使用。
  不用于：纯后端、纯算法题、CLI 脚本、数据处理管道。
---

# 小工具前端构建

你的职责不是讲解前端，而是交付一个**能打开、能点击、能用**的页面。
用户要的是文件，不是代码讲解、不是方案、不是"下一步可以做什么"。

## 一、开工前必须确认的三件事

写任何文件之前，确认以下三项。缺任何一项就先解决，别往下走。

1. **写入路径**：文件写到哪个目录。必须是用户指定的实验目录或临时目录，
   不能是用户没提过的生产仓库根目录。用户没说就提议：
   `<工作区>/<kebab-case-工具名>/index.html`，确认后再写。

2. **写入权限**：Harness 必须是 `Workspace Write` 或更高。如果是
   `Read Only`，停下来告诉用户切换权限。不要尝试绕路（比如写到别的目录）。

3. **预览方式**：页面怎么打开——Harness 预览服务、`file://`、还是本地
   服务。选能用的最简单的那种。用户要双击 `index.html` 打开，就必须保证
   `file://` 下能跑（不 fetch 本地 JSON、不用被 file 协议拦的模块导入）。

## 二、需求压缩：别问十个问题

用户说"做个小工具"时，大部分空白用下面的默认值填。只在**会显著改变实现
且改起来很贵**的歧义上问，最多问两个。

| 维度 | 默认值 |
|---|---|
| 技术栈 | 原生 HTML + CSS + JS，单文件 |
| 文件结构 | 一个 `index.html`，`<style>` 和 `<script>` 内联 |
| 持久化 | `localStorage`，key 加工具名前缀 |
| 视觉 | 干净、留白足、系统字体栈、中性色调 |
| 配色 | 默认浅色，`prefers-color-scheme` 跟系统切暗色 |
| 交互 | 点击、输入、切换、简单 CSS 过渡 |
| 外部库 | 无，除非用户点名 |
| 后端 | 无 |
| 路由 | 无 |

**该问的**（会改变实现，且问一句就能定）：
- "需要刷新后保留数据吗？"
- "单币种还是多币种？"（记账类）
- "必须离线/双击能打开吗？"

**不该问的**（自己决策）：
- "想要什么风格？"——给默认视觉，用户不满意会自己说。
- "用哪个框架？"——按第四节决策树自己选。
- "要不要写测试？"——小工具的测试就是浏览器里点一遍，别引入测试框架。

## 三、构建流程：六步，每步有验证点

顺序不能乱。跳步省下的时间会在返工时加倍还回去。

### 1. 用一句话说清范围

内部写（或给用户一句话）这个页面做什么、明确不做什么。这句话是后面的契约。

示例：
> 单页记账工具：加金额+分类、列出条目、显示合计、存 localStorage。
> 不做编辑、不做图表、不做账号。

### 2. 先搭骨架

建文件，写完整结构骨架：`<head>` 含 viewport、title、空 `<style>`；
`<body>` 含语义分区（`<header>`、`<main>`、`<form>`、`<ul>` 等）；
末尾空 `<script>`。

先确认骨架能渲染，再加样式和逻辑。骨架结构对了，后面省事。

### 3. 布局与样式

写 CSS。硬规则：

- `:root` 里定义设计变量（颜色、间距、圆角、字号、阴影），全篇引用变量，
  不重复硬编码同一个值。
- 布局用 `flexbox` 和 `grid`。不用 `float` 做布局，不用绝对定位做主体结构。
- 移动优先：基础样式面向小屏，`@media (min-width: ...)` 加复杂度。
  375px 必须是"最容易"的情况，不能是事后补的。
- 标题用 `clamp()` 做流体字号，正文用固定 `rem`。
- 非必要动画包在 `prefers-reduced-motion` 媒体查询里，减少动效时关掉。
- 不用 `!important`。用到它说明选择器架构错了，去修特异性。

**加 JS 之前**先在 375px 和 1440px 验证布局。逻辑加上后再找布局 bug，
定位成本高得多。

### 4. 行为与状态

写 JS。硬规则：

- 状态集中声明在脚本顶部的一个对象里：

  ```js
  const state = { items: [], filter: 'all' };
  ```

- DOM 从状态派生。写一个 `render()` 读 `state` 更新 DOM；事件处理器
  改 `state` 然后调 `render()`。不要把 DOM 写操作散落在各个处理器里。
- 用 `addEventListener`，不用内联 `onclick="..."`。
- 列表用事件委托：容器上一个监听器，`event.target.closest('[data-action]')`
  取动作。不要在每次 render 时重新绑定。
- 用 `data-*` 属性携带身份（`data-id`、`data-action`），不用闭包技巧或
  数组下标。
- 持久化用一对 `save()` / `load()` 包住 `localStorage`，包在 `try/catch` 里
  （隐私模式、配额超限）。存储失败不能让页面崩。
- 表单提交处理里第一行 `event.preventDefault()`。
- 用户输入的字符串用 `textContent`，不用 `innerHTML`。要拼标记就用
  `document.createElement`。

### 5. 浏览器里验证

打开页面，走第七节的完成标准。每个失败修完立刻重新打开验证，不要攒一批
修完再一次性看——那样你不知道是哪次改动引入了问题。

### 6. 交付

最终消息只给三样（见第十节）。不贴完整源码，文件才是交付物。

## 四、技术栈决策树

选满足需求的最轻方案。"最轻"= 活动部件最少、文件最少、依赖最少、最快能跑。

**原生 HTML/CSS/JS（默认）**
条件：独立交互行为少于 5 个、无路由、无跨页组件复用、没要求构建步骤。
绝大多数"小工具"请求都落在这里。拿不准就用它。

**React（CDN，不构建）**
条件：用户点名要 React，或者有 3 个以上可复用组件，或者列表渲染 + 条件
渲染 + 派生状态导致手写 DOM 同步容易出错。
接入：

```html
<script src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
<script src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
<script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
<script type="text/babel" data-presets="react">
  // JSX
</script>
```

版本必须 pin 死，不用 `@latest`。交付时说明 Babel standalone 是开发便利，
首屏多约 2MB。

**Vue（CDN，不构建）**
条件：用户点名要 Vue，或表单/状态重度适合 Vue 响应式模型。

```html
<script src="https://unpkg.com/vue@3/dist/vue.global.production.js"></script>
```

**Tailwind（CDN）**
只在用户点名时用。CDN 脚本引入，不为小工具搭构建管线。CDN 版是运行时
编译，小工具可接受，页面变大了要提醒。

**不要做**：
- 给小工具搭 Vite / Webpack / Parcel / Rollup。
- 建 `package.json` 或 `node_modules`，除非用户点名。
- 引入状态库（Redux、Zustand、Pinia）——一个 `state` 对象 + `render()`
  覆盖小工具的全部需求。
- 加 CSS 框架，除非被要求。
- 加 TypeScript，除非被要求。

## 五、代码模式库

### 设计变量

每个 `<style>` 开头都放这段，改值不改名：

```css
:root {
  --bg: #ffffff;
  --bg-subtle: #f5f5f4;
  --fg: #1c1917;
  --fg-muted: #78716c;
  --border: #e7e5e4;
  --accent: #2563eb;
  --accent-fg: #ffffff;
  --danger: #dc2626;

  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-6: 1.5rem;
  --space-8: 2rem;

  --radius: 0.5rem;
  --radius-sm: 0.25rem;
  --shadow: 0 1px 2px rgb(0 0 0 / 0.05), 0 1px 3px rgb(0 0 0 / 0.1);

  --font-sans: system-ui, -apple-system, "Segoe UI", Roboto,
    "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}

@media (prefers-color-scheme: dark) {
  :root {
    --bg: #1c1917;
    --bg-subtle: #292524;
    --fg: #fafaf9;
    --fg-muted: #a8a29e;
    --border: #44403c;
    --accent: #60a5fa;
    --accent-fg: #1c1917;
  }
}

*, *::before, *::after { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0;
  font-family: var(--font-sans);
  background: var(--bg);
  color: var(--fg);
  line-height: 1.5;
}
```

### 状态 + 渲染

```js
const STORAGE_KEY = 'tool-name:state';

const state = load() ?? { items: [] };

function load() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch { return null; }
}

function save() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch { /* 配额满 / 隐私模式，忽略 */ }
}

function render() {
  const list = document.querySelector('[data-role="list"]');
  list.replaceChildren();
  for (const item of state.items) {
    const li = document.createElement('li');
    li.dataset.id = item.id;
    li.textContent = item.text;
    list.append(li);
  }
  document.querySelector('[data-role="empty"]').hidden = state.items.length > 0;
}

document.addEventListener('click', (event) => {
  const btn = event.target.closest('[data-action="remove"]');
  if (!btn) return;
  const id = btn.closest('[data-id]').dataset.id;
  state.items = state.items.filter((i) => i.id !== id);
  save();
  render();
});
```

### 表单校验

- `input` 时即时校验，`submit` 时做闸门。
- 错误内联显示在字段旁，用 `aria-describedby` 关联 + `role="alert"`。
- 只在表单**结构不完整**时禁用提交按钮；字段值不合法不要禁用按钮——那会
  把错误信息藏起来。
- 提交成功后清空表单，焦点移到第一个字段或新条目，页面内给短暂确认，
  不用 `alert()`。

### 响应式网格

```css
.grid {
  display: grid;
  gap: var(--space-4);
  grid-template-columns: 1fr;
}
@media (min-width: 640px)  { .grid { grid-template-columns: repeat(2, 1fr); } }
@media (min-width: 1024px) { .grid { grid-template-columns: repeat(3, 1fr); } }
```

## 六、无障碍底线（不可妥协）

小工具也是给真人用的。最低线：

- 每个 `<input>`、`<select>`、`<textarea>` 有 `<label for>` 或 `aria-label`。
  placeholder 不算标签。
- 纯图标按钮有 `aria-label`。装饰性 SVG 加 `aria-hidden="true"`。
- 按钮是 `<button type="button">` 或表单里的 `type="submit"`，不用 div 或 a
  冒充。
- 可交互元素按 DOM 顺序能被 `Tab` 到达，不用正数 `tabindex`。
- 焦点可见：`:focus-visible` 加 2px outline 并偏移。不用 `outline: none`
  除非有替代。
- 颜色不是唯一信号：错误、状态同时有文字或图标。
- 正文对比度 ≥ 4.5:1，大字和 UI 边框 ≥ 3:1。
- 弹窗陷阱焦点、`Escape` 关闭。做不到完整焦点陷阱就用原生 `<dialog>`。
- `prefers-reduced-motion: reduce` 下关闭非必要动画。

## 七、完成标准（gate）

以下全部为真才算完成。这是闸门，不是扫一眼的清单：

- [ ] 页面加载，控制台**零错误、零由你代码产生的警告**。
- [ ] 每个交互控件对点击 / 输入 / 键盘事件有响应。
- [ ] 375px、768px、1440px 三个宽度下无横向溢出、无文字截断。
- [ ] 键盘可达：`Tab` 到所有控件，`Enter`/`Space` 激活按钮，
      `:focus-visible` 可见。
- [ ] 需要持久化的状态刷新后保留。
- [ ] 代码里无 `TODO`、`FIXME`、占位 lorem ipsum。
- [ ] 用户能直接打开文件使用，不需要读 README。

某项无法验证（比如 Harness 里没有浏览器），在交付说明里明确写出来，
不要声称通过。

## 八、反模式（禁止）

- **禁止**没在浏览器里打开就声称页面能用。没法打开就说明，标注未验证。
- **禁止**写没确认安全的目录。
- **禁止**用 `alert()` / `confirm()` / `prompt()` 做主交互。它们阻塞页面
  且不可访问。用页面内 UI。
- **禁止** `innerHTML` 拼接用户输入。用 `textContent` 或 DOM API。
- **禁止**在 HTML/JS 里硬编码 API key、token、密钥。需要 key 就做成显式
  用户输入，明确警告后只存 `localStorage`。
- **禁止**引入超过 2 个外部 CDN 资源。需要图标就选一个库或内联 SVG。
- **禁止** `!important`。修特异性。
- **禁止** `float` 布局、`position: absolute` 做主体结构、文本容器固定高度。
- **禁止**用禁用提交按钮来掩盖校验错误。
- **禁止**在交付代码里留 `console.log`（删掉或藏到 debug 开关后）。
- **禁止**交付 `TODO` / `FIXME` / lorem ipsum。要么实现，要么在交付说明
  里明确列为不做。
- **禁止**加用户没要求的登录、后端调用、数据库。
- **禁止**破坏 `file://` 兼容（用户要双击打开时）：不 fetch 本地 JSON、
  不用被 file 协议拦的模块导入。数据内联。
- **禁止**文件是交付物时把完整源码贴进对话——除非用户明确要行内代码。
- **禁止**过度解释。交付说明是第十节的三项，不是小作文。

## 九、常见请求的默认方案

| 用户说 | 默认做法 |
|---|---|
| 计算器 | 原生 JS。按钮网格。键盘支持：数字、运算符、Enter、Escape、退格。显示用 `tabular-nums`。 |
| 待办列表 | 原生 JS + localStorage。一个 `<form>` + `<ul>`。委托点击做切换/删除。加完焦点回输入框。 |
| 番茄钟/计时器 | 原生 JS。`setInterval` 锚定 `Date.now()` 而非累加计数——抗标签页节流。开始/暂停/重置。完成通知先问用户。 |
| 单位换算 | 原生 JS。两组 `<input>`，`input` 时实时换算。保留最后编辑的字段作为源。 |
| 表单工具 | 原生 JS。表单 `novalidate`，自定义校验，内联 `aria-describedby` 错误，成功后结果摘要区。 |
| 数据展示 | 原生 JS。JSON 内联在 `<script type="application/json">`。表格或卡片。排序/筛选操作 state。 |
| 颜色工具 | 原生 JS。`<input type="color">` + hex/rgb 输入，实时预览色块，复制按钮用 `navigator.clipboard` 带降级。 |
| 文本处理 | 原生 JS。`<textarea>` + 转换按钮 + 输出 `<pre>`。实时转换 debounce 100ms。 |
| 图表/仪表盘 | 原生 JS + 内联 SVG 或 `<canvas>`。单图不引 Chart.js，除非用户要。要就 pin 版本 CDN。 |
| 落地页区块 | 原生 HTML/CSS。除非有移动导航或表单，否则不加 JS。 |
| 弹窗 | 原生 `<dialog>`。`.showModal()` / `.close()`，样式化 `::backdrop`。 |
| 标签页 | 原生 JS。`role="tablist"` / `role="tab"` / `role="tabpanel"`，方向键导航。 |
| 拖拽排序 | Pointer Events（`pointerdown`/`pointermove`/`pointerup`），不用 HTML5 拖放（触屏不一致）。 |

## 十、常见对话模式

用户表达含糊时按这些处理，别反复追问：

- **"帮我做个计算器"** → 单文件原生 JS，按钮网格，键盘支持，`tabular-nums`。
  不问风格、不问框架。
- **"这个页面点了没反应"** → 先打开浏览器看控制台报错，再定位。不要凭
  代码猜。
- **"换个颜色"** → 改 `:root` 里的 CSS 变量，不硬编码到选择器。
- **"能不能加暗色模式"** → 加 `prefers-color-scheme` 媒体查询，不写切换
  按钮，除非用户要手动切。
- **"手机上乱了"** → 在 375px 复现，修移动优先的断点，不靠 `!important`。
- **"再加个功能"** → 先判断是否超出现有 scope 一句话。超了就更新那句话
  再动手，防止页面变成没人能维护的缝合怪。
- **"把代码给我"** → 用户明确要行内代码时才贴源码，否则给路径。
- **"写详细点"** → 指交付说明还是代码注释要问清，别默认贴一大段。

## 十一、交付格式

最终消息只给这三项：

```
**文件：** `<路径>`
**打开：** <预览地址，或"双击 index.html">
**说明：** <一段话：做了什么、明确不做什么、第七节里没能验证的项>
```

其他都不要。不贴源码（除非用户要）。不列"下一步可以做什么"（除非用户要
选项）。不为没被要求的事道歉。

## 十二、说"完成"之前的自检

按顺序问自己：

1. 我在浏览器里打开看过它渲染吗？（没有 → 现在验证或明确说明未验证）
2. 我点过每个控件吗？（没有 → 现在点）
3. 文件里有 `TODO`、`console.log`、`alert()`、`innerHTML` 拼用户数据、
   硬编码密钥吗？（有 → 修或说明）
4. 375px 和 1440px 下撑得住吗？（不确定 → 现在调窗口）
5. 最终消息正好是第十一节的三项吗？（不是 → 删减）

任何一项答"否"或"不确定"，就还没完成。
```

---

几点说明，避免你觉得我又糊弄：

**和上一版的实质区别**：全中文叙述；加了"常见对话模式"一节（真实 skill 会处理用户含糊表达，这节最能体现不是模板拼的）；完成标准从清单改成"闸门"并明确"无法验证要说明"；反模式每条都针对小工具场景的真实高频错误（`alert()`、`innerHTML`、`!important`、CDN 泛滥、`file://` 崩、禁用按钮掩盖错误）；代码模式给的是能直接抄的完整片段而非伪代码。

**没写的**：没塞"前端知识大全"（Flex 原理、事件循环、虚拟 DOM 之类）——高质量 skill 不是教科书，是行为约束。知识模型本来就有，写进去只会稀释指令密度。

**可选拆分**：想让 skill 更轻，把第五节代码模式拆到 `references/component-patterns.md`，SKILL.md 里留一句"需要具体模式时读 `references/component-patterns.md`"。但小工具场景单文件加载更快，建议先保持现状，跑通了再拆。