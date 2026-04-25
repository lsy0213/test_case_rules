import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import path from 'path';

// Vite config: dev server proxies API requests to Flask backend on :5000
// Monaco Worker：见 src/monacoSetup.js（勿再用 vite-plugin-monaco-editor 与 0.52 的 module worker 混用）
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
      // texmath 内含 require('katex')；公式由 MathJax 渲染，用桩模块占位
      katex: path.resolve(__dirname, 'src/shims/katex-stub.js'),
    },
  },
  server: {
    port: 5173,
    proxy: {
      // 使用 127.0.0.1 避免 localhost 解析到 IPv6 (::1) 导致代理到错误地址
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: 'dist',
  },
});

