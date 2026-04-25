// 必须在任何 `import * as monaco from 'monaco-editor'` 之前执行。
// Monaco 0.52 以 { type: 'module' } 创建 Worker；vite-plugin-monaco-editor 打成 IIFE，易与 module worker 不兼容 → 无分词、无 diff。
// 使用 Vite `?worker` 由 Rollup 打成可执行 chunk（与官方 Vite 示例一致）。
import 'monaco-editor/min/vs/editor/editor.main.css';
import EditorWorker from 'monaco-editor/esm/vs/editor/editor.worker.js?worker';
import JsonWorker from 'monaco-editor/esm/vs/language/json/json.worker.js?worker';

const env = {
  getWorker(_moduleId, label) {
    if (label === 'json') return new JsonWorker();
    // editorWorkerService、typescript、javascript 等均走 editor worker
    return new EditorWorker();
  },
};

globalThis.MonacoEnvironment = env;
if (typeof self !== 'undefined') {
  self.MonacoEnvironment = env;
}
