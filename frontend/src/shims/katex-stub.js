/**
 * markdown-it-texmath 在打包时会引用 katex；本项目公式由 MathJax 3 排版，
 * 实际渲染走 texmath.render 覆盖逻辑，此处仅占位避免构建/运行时解析失败。
 */
export default {
  renderToString() {
    return '';
  },
};
