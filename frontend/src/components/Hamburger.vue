<template>
  <div class="hamburger-container" @click="toggleClick">
    <el-icon :class="{ 'is-active': isActive }" class="hamburger">
      <Expand v-if="!isActive" />
      <Fold v-else />
    </el-icon>
  </div>
</template>

<script setup>
import { Expand, Fold } from '@element-plus/icons-vue';

defineProps({
  isActive: {
    type: Boolean,
    default: false,
  },
});

const emit = defineEmits(['toggleClick']);

function toggleClick() {
  emit('toggleClick');
}
</script>

<style scoped>
.hamburger-container {
  padding: 0 15px;
  line-height: 50px;
  cursor: pointer;
  transition: background 0.3s;
}

.hamburger-container:hover {
  background: rgba(0, 0, 0, 0.025);
}

.hamburger {
  display: inline-block;
  vertical-align: middle;
  font-size: 20px;
  transition: transform 0.2s;
}

.hamburger.is-active {
  transform: rotate(180deg);
}
</style>
