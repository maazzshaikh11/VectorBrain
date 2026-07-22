<template>
  <header class="header-bar">
    <div class="logo-section">
      <div class="logo-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 2a10 10 0 0 1 10 10c0 5.523-4.477 10-10 10S2 17.523 2 12 6.477 2 12 2z"></path>
          <path d="M12 6a6 6 0 0 1 6 6c0 3.314-2.686 6-6 6s-6-2.686-6-6 2.686-6 6-6z"></path>
          <circle cx="12" cy="12" r="2"></circle>
        </svg>
      </div>
      <h1 class="logo-text">Vector Brain</h1>
    </div>

    <!-- Notebook Switcher and Creator -->
    <div class="notebook-controls">
      <div class="select-wrapper" v-if="notebooks.length > 0">
        <select 
          :value="currentNotebookId" 
          @change="$emit('select-notebook', Number($event.target.value))"
          aria-label="Select notebook"
          class="notebook-select"
        >
          <option v-for="nb in notebooks" :key="nb.id" :value="nb.id">
            {{ nb.name }}
          </option>
        </select>
      </div>

      <button 
        class="create-nb-btn" 
        @click="promptCreateNotebook"
        aria-label="Create notebook"
      >
        <span class="plus-icon">+</span> Create notebook
      </button>
    </div>
  </header>
</template>

<script setup>
defineProps({
  notebooks: {
    type: Array,
    required: true,
  },
  currentNotebookId: {
    type: [Number, null],
    required: true,
  },
});

const emit = defineEmits(['select-notebook', 'create-notebook']);

function promptCreateNotebook() {
  const name = prompt('Enter a name for the new notebook:');
  if (name && name.trim()) {
    emit('create-notebook', name.trim());
  }
}
</script>

<style scoped>
.header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-4) var(--space-8);
  background-color: var(--color-surface-base);
  border-bottom: 1px solid var(--color-surface-raised);
  height: 56px;
  flex-shrink: 0;
}

.logo-section {
  display: flex;
  align-items: center;
  gap: var(--space-4);
}

.logo-icon {
  width: 32px;
  height: 32px;
  border-radius: var(--radius-pill);
  background: linear-gradient(135deg, #4285f4, #34a853);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
}

.logo-text {
  margin: 0;
  font-size: var(--font-size-2xl);
  font-weight: 600;
  color: var(--color-text-secondary);
}

.notebook-controls {
  display: flex;
  align-items: center;
  gap: var(--space-6);
}

.select-wrapper {
  position: relative;
}

.notebook-select {
  background-color: var(--color-surface-raised);
  color: var(--color-text-secondary);
  border: 1px solid var(--color-surface-raised);
  border-radius: var(--radius-pill);
  padding: var(--space-3) var(--space-8) var(--space-3) var(--space-6);
  font-family: inherit;
  font-size: var(--font-size-sm);
  cursor: pointer;
  appearance: none;
  min-width: 160px;
  outline: none;
}

.select-wrapper::after {
  content: "▼";
  font-size: 8px;
  color: var(--color-text-inverse);
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  pointer-events: none;
}

.notebook-select:focus-visible {
  outline: 2px solid var(--color-text-secondary);
}

.create-nb-btn {
  background-color: var(--color-text-secondary);
  color: var(--color-surface-base);
  border: none;
  border-radius: var(--radius-pill);
  padding: var(--space-4) var(--space-8);
  font-family: inherit;
  font-size: var(--font-size-sm);
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: var(--space-2);
  transition: opacity var(--motion-fast) ease;
}

.create-nb-btn:hover {
  opacity: 0.9;
}

.create-nb-btn:focus-visible {
  outline: 2px solid var(--color-text-secondary);
  outline-offset: 2px;
}

.plus-icon {
  font-size: 16px;
  line-height: 1;
}
</style>
