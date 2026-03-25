<template>
  <div
    v-if="source && String(source).trim()"
    ref="rootEl"
    class="markdown-body"
    v-html="html"
  />
  <span v-else-if="showPlaceholder" class="markdown-body markdown-body--empty">{{ emptyText }}</span>
</template>

<script setup>
import { computed, ref, watch, onMounted, nextTick } from 'vue';
import { renderMarkdownToHtml } from '@/utils/markdown';

const props = defineProps({
  /** 原始题目描述（Markdown + 可选 $$ LaTeX $$） */
  source: {
    type: String,
    default: '',
  },
  showPlaceholder: {
    type: Boolean,
    default: false,
  },
  emptyText: {
    type: String,
    default: '——',
  },
});

const rootEl = ref(null);

const html = computed(() => renderMarkdownToHtml(props.source || ''));

async function whenMathJaxReady() {
  if (typeof window === 'undefined') return;
  if (window.MathJax?.startup?.promise) {
    try {
      await window.MathJax.startup.promise;
    } catch {
      /* ignore */
    }
    return;
  }
  await new Promise((resolve) => {
    let n = 0;
    const t = setInterval(() => {
      n += 1;
      if (window.MathJax?.typesetPromise || window.__MATHJAX_READY__) {
        clearInterval(t);
        resolve();
      } else if (n > 200) {
        clearInterval(t);
        resolve();
      }
    }, 50);
  });
}

async function typesetMath() {
  await nextTick();
  const el = rootEl.value;
  if (!el || !props.source?.trim()) return;
  await whenMathJaxReady();
  const MJ = window.MathJax;
  if (!MJ?.typesetPromise) return;
  try {
    if (typeof MJ.typesetClear === 'function') {
      await MJ.typesetClear([el]);
    }
    await MJ.typesetPromise([el]);
  } catch (e) {
    console.warn('MathJax typeset:', e);
  }
}

watch(
  () => props.source,
  () => {
    typesetMath();
  },
  { flush: 'post' }
);

onMounted(() => {
  typesetMath();
});
</script>

<style scoped lang="scss">
.markdown-body {
  font-size: 14px;
  line-height: 1.65;
  color: #303133;
  word-break: break-word;

  :deep(h1),
  :deep(h2),
  :deep(h3),
  :deep(h4),
  :deep(h5),
  :deep(h6) {
    margin: 0.75em 0 0.4em;
    font-weight: 600;
    line-height: 1.35;
    color: #303133;
  }
  :deep(h4) {
    font-size: 15px;
  }
  :deep(h5),
  :deep(h6) {
    font-size: 14px;
  }
  :deep(p) {
    margin: 0.35em 0;
  }
  :deep(ul),
  :deep(ol) {
    margin: 0.35em 0;
    padding-left: 1.4em;
  }
  :deep(li) {
    margin: 0.2em 0;
  }
  :deep(code) {
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New',
      monospace;
    font-size: 0.9em;
    padding: 0.15em 0.4em;
    background: #f5f7fa;
    border-radius: 4px;
    color: #476582;
  }
  :deep(pre) {
    margin: 0.5em 0;
    padding: 10px 12px;
    overflow-x: auto;
    background: #f6f8fa;
    border-radius: 6px;
    border: 1px solid #ebeef5;
  }
  :deep(pre code) {
    padding: 0;
    background: transparent;
    border-radius: 0;
    font-size: 13px;
    color: #303133;
  }
  :deep(blockquote) {
    margin: 0.5em 0;
    padding: 0 0 0 12px;
    border-left: 3px solid var(--el-color-primary-light-5);
    color: #606266;
  }
  :deep(a) {
    color: var(--el-color-primary);
    text-decoration: none;
  }
  :deep(a:hover) {
    text-decoration: underline;
  }

  /* markdown-it-texmath 用 <section><eqn> 包裹公式，默认 section 为块级会强制换行 */
  :deep(section) {
    display: inline;
    margin: 0;
    padding: 0;
    vertical-align: baseline;
  }
  :deep(eqn) {
    display: inline;
  }
  :deep(eq) {
    display: inline;
  }

  /* MathJax 3 (SVG)：行内公式与正文同一行
   * 勿对 mjx-container 设 overflow-x:auto + max-width，否则 Windows 下易出现滚动条，
   * 滚动条两端上/下箭头会被误认为「公式旁的上下箭头」。 */
  :deep(mjx-container) {
    display: inline-block;
    margin: 0 0.06em;
    vertical-align: -0.15em;
    overflow: visible;
  }
  /* 仅多行 / \\begin 等块级公式居中（由 \\[...\\] 产生） */
  :deep(mjx-container[display='true']) {
    display: block;
    margin: 0.65em 0;
    text-align: center;
    max-width: 100%;
    overflow-x: auto;
    overflow-y: hidden;
    scrollbar-width: none;
    -ms-overflow-style: none;
  }
  :deep(mjx-container[display='true']::-webkit-scrollbar) {
    height: 6px;
  }
  :deep(mjx-container[display='true']::-webkit-scrollbar-button) {
    display: none;
    width: 0;
    height: 0;
  }

  &--empty {
    color: #909399;
  }
}
</style>
