/**
 * 全局站点信息（站点名称等）
 * - 启动时从 /api/auth/options（免鉴权）拉取一次
 * - 保存系统配置后可调用 refreshSiteInfo() 重新刷新
 * - 顶部标题、侧栏 Logo、登录页页脚、document.title 统一消费此处
 */
import { ref } from 'vue';
import { getAuthOptions } from '@/api/login';

const DEFAULT_SITE_NAME = '测试用例规则生成系统';

const siteName = ref(DEFAULT_SITE_NAME);

function applySiteName(name) {
  const finalName = (name && String(name).trim()) || DEFAULT_SITE_NAME;
  siteName.value = finalName;
  if (typeof document !== 'undefined') {
    document.title = finalName;
  }
}

export async function initSiteInfo() {
  try {
    const opts = await getAuthOptions();
    applySiteName(opts?.site_name);
  } catch (e) {
    console.warn('获取站点信息失败，使用默认名称', e);
    applySiteName(DEFAULT_SITE_NAME);
  }
}

export const refreshSiteInfo = initSiteInfo;

export function useSiteInfo() {
  return { siteName };
}
