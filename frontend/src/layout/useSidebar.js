import { inject } from 'vue';

export function useSidebar() {
  const sidebar = inject('sidebar');
  if (!sidebar) {
    throw new Error('useSidebar must be used within Layout');
  }
  return sidebar;
}
