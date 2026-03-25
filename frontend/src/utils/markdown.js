/**
 * 将题目描述（含 Markdown、LaTeX $$...$$）渲染为安全 HTML。
 *
 * 数据层应对 problems.description 原样存库；本模块仅做 Markdown 解析并输出 MathJax 可识别的 \\(...\\)/\\[...\\]，
 * 由浏览器端 MathJax 3 排版（与 Typora/Obsidian 等「展示端公式」思路一致）。
 */
import MarkdownIt from 'markdown-it';
import texmath from 'markdown-it-texmath';
import DOMPurify from 'dompurify';

/**
 * 不调用 KaTeX；输出 MathJax 3 可识别的分隔符，由 MathJax.typeset 渲染。
 * 对 tex 中可能打断 HTML 的 `<` 做转义（MathJax 从 DOM 读回时仍为正确 LaTeX）。
 *
 * OJ 题面里大量用 $$N$$、$$A$$ 表示行内符号；若按块级 \\[...\\] 会独占一行、居中、间距大。
 * 默认一律按行内 \\(...\\)；仅多行或含 \\begin{ 等环境时用块级 \\[...\\]。
 */
function renderTexForMathJax(tex, displayMode) {
  const raw = String(tex ?? '');
  const t = raw.trim();
  if (!t) return '';
  const safe = t.replace(/</g, '&lt;');
  const multiline = /\n/.test(raw);
  const blockEnv = /\\begin\s*\{/.test(t);
  if (multiline || blockEnv) {
    return `\\[${safe}\\]`;
  }
  return `\\(${safe}\\)`;
}

texmath.render = renderTexForMathJax;

/**
 * OJ / 爬虫常把公式写在 Markdown 反引号里：`` `$$N$$` ``，看起来像「代码」。
 * 若保留反引号，会渲染成 &lt;code&gt;$$N$$&lt;/code&gt;，MathJax 默认跳过 code/pre，公式会原样显示成「乱码」。
 * 在解析前去掉「仅包裹整段 $$...$$」的外层反引号，使公式回到正文再交给 texmath + MathJax。
 *
 * @param {string} text
 * @returns {string}
 */
export function unwrapInlineMathBackticks(text) {
  if (!text) return text;
  let s = String(text);
  // 行内 `` `$$...$$` ``（内容不含反引号）；勿对单 `$` 解包，以免 `` `$100` `` 等被误当成公式
  s = s.replace(/`(\$\$[^`]*\$\$)`/g, '$1');
  return s;
}

const md = new MarkdownIt({
  html: false,
  linkify: true,
  breaks: true,
}).use(texmath, {
  // 传入空对象，避免 texmath 在打包时拉取 katex；实际渲染走上面的 texmath.render
  engine: {},
  delimiters: 'dollars',
});

/**
 * OJ 爬虫常把一行公式拆成多段：$$F_{0}$$ $$=$$ $$0$$
 * 合并为一段 $$F_{0} = 0$$，减少解析歧义。
 *
 * @param {string} text
 * @returns {string}
 */
export function mergeAdjacentDollarMath(text) {
  if (!text) return text;
  let s = String(text);
  let changed = true;
  let guard = 0;
  while (changed && guard < 200) {
    guard += 1;
    changed = false;
    const next = s.replace(
      /(\$\$[^$]+\$\$)([ \t\r\n]+)(\$\$[^$]+\$\$)/,
      (m, a, sp, b) => {
        changed = true;
        const innerA = a.slice(2, -2).trim();
        const innerB = b.slice(2, -2).trim();
        return `$$${innerA} ${innerB}$$`;
      }
    );
    s = next;
  }
  return s;
}

/**
 * @param {string} source
 * @returns {string}
 */
export function renderMarkdownToHtml(source) {
  if (source == null || String(source).trim() === '') {
    return '';
  }
  const rawText = String(source);
  const unwrapped = unwrapInlineMathBackticks(rawText);
  const normalized = mergeAdjacentDollarMath(unwrapped);
  const raw = md.render(normalized);
  return DOMPurify.sanitize(raw, {
    ADD_ATTR: [
      'style',
      'class',
      'aria-hidden',
      'aria-label',
      'role',
      'tabindex',
      'xmlns',
      'xmlns:xlink',
      'width',
      'height',
      'viewBox',
      'preserveAspectRatio',
      'focusable',
      'stroke',
      'fill',
      'd',
      'transform',
      'x',
      'y',
      'x1',
      'y1',
      'x2',
      'y2',
      'stroke-width',
      'stroke-linecap',
      'stroke-linejoin',
      'display',
    ],
    ADD_TAGS: [
      'section',
      'eq',
      'eqn',
      'math',
      'semantics',
      'mrow',
      'mi',
      'mo',
      'mn',
      'msup',
      'msub',
      'mfrac',
      'mtable',
      'mtr',
      'mtd',
      'annotation',
      'svg',
      'path',
      'line',
      'g',
      'defs',
      'pattern',
      'use',
      'rect',
      'foreignObject',
      // MathJax 3 排版后可能写入的节点（避免二次 sanitize 时若用到）
      'mjx-container',
      'mjx-assistive-mml',
      'mjx-math',
      'mjx-mrow',
      'mjx-mi',
      'mjx-mo',
      'mjx-mn',
      'mjx-msup',
      'mjx-msub',
      'mjx-mfrac',
      'mjx-mtable',
      'mjx-mtr',
      'mjx-mtd',
    ],
  });
}

/**
 * 列表/表格中一行预览：去掉 Markdown/LaTeX 标记，避免整段 raw 挤在一行。
 * @param {string} text
 * @param {number} maxLen
 * @returns {string}
 */
export function plainTextPreview(text, maxLen = 120) {
  if (text == null || text === '') return '';
  let s = String(text)
    .replace(/\r\n/g, '\n')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`[^`\n]+`/g, ' ')
    .replace(/#{1,6}\s*/g, '')
    .replace(/\$\$([^$]*)\$\$/g, '$1')
    .replace(/\$([^$\n]+)\$/g, '$1')
    .replace(/\n+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  if (s.length <= maxLen) return s;
  return `${s.slice(0, maxLen)}…`;
}
