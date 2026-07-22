<template>
  <div class="document-manager" :class="{ 'is-collapsed': collapsed }">
    <!-- Header -->
    <div class="header">
      <h2 v-if="!collapsed">Sources</h2>
      <button 
        class="collapse-btn" 
        @click="$emit('toggle-collapse')" 
        :aria-label="collapsed ? 'Expand panel' : 'Collapse panel'"
      >
        <!-- Split panel toggle icon -->
        <svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
          <line x1="9" y1="3" x2="9" y2="21"></line>
        </svg>
      </button>
    </div>

    <!-- Upload Button -->
    <button
      v-if="!collapsed"
      id="upload-btn"
      class="upload-btn"
      :class="{ 'is-loading': isUploading }"
      :disabled="isUploading"
      @click="fileInputRef.click()"
    >
      <span>+ Add sources</span>
    </button>
    <!-- Small upload button when collapsed -->
    <button
      v-else
      class="upload-btn-collapsed"
      :disabled="isUploading"
      @click="fileInputRef.click()"
      aria-label="Add sources"
    >
      <span>+</span>
    </button>

    <!-- Hidden native file input supporting multiple files -->
    <input
      ref="fileInputRef"
      type="file"
      accept=".pdf"
      multiple
      style="display: none"
      @change="onFileSelected"
    />

    <!-- Inline error banner -->
    <div v-if="errorMsg && !collapsed" class="error-card" role="alert">
      <span>{{ errorMsg }}</span>
    </div>

    <!-- Select All Checkbox -->
    <div v-if="documents.length > 0 && !collapsed" class="select-all-row">
      <span class="select-all-label">Select all</span>
      <input 
        type="checkbox" 
        :checked="isAllSelected" 
        @change="toggleSelectAll"
        class="custom-checkbox"
        aria-label="Select all sources"
      />
    </div>

    <!-- Empty State -->
    <div
      v-if="documents.length === 0 && pendingUploads.length === 0 && !collapsed"
      class="empty-state"
      aria-label="No documents uploaded yet"
    >
      <p>Upload a PDF to get started</p>
    </div>

    <!-- Document List -->
    <div v-if="documents.length > 0 || pendingUploads.length > 0" class="document-list">
      <!-- Pending uploads -->
      <div v-for="pending in pendingUploads" :key="pending.id" class="document-card pending-card">
        <div v-if="!collapsed" class="pending-info">
          <span class="doc-name">{{ pending.name }}</span>
          <span class="uploading-text">Uploading...</span>
        </div>
        <div class="skeleton-shimmer"></div>
      </div>

      <!-- Real documents -->
      <div
        v-for="doc in documents"
        :key="doc.id"
        class="document-card"
        :class="{ 'is-selected': selectedIds.includes(doc.id) }"
        tabindex="0"
      >
        <!-- Icon section -->
        <div class="doc-icon-wrapper" :title="doc.filename">
          <svg viewBox="0 0 24 24" width="20" height="20" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" class="pdf-icon">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
            <polyline points="14 2 14 8 20 8"></polyline>
            <line x1="16" y1="13" x2="8" y2="13"></line>
            <line x1="16" y1="17" x2="8" y2="17"></line>
            <polyline points="10 9 9 9 8 9"></polyline>
          </svg>
        </div>

        <div v-if="!collapsed" class="doc-info">
          <div class="doc-name" :title="doc.filename">{{ doc.filename }}</div>
          <div class="doc-meta">{{ doc.total_pages }} pages • {{ formatSize(doc.file_size_kb) }}</div>
        </div>

        <div v-if="!collapsed" class="card-controls">
          <button
            class="delete-btn"
            aria-label="Delete document"
            :disabled="deletingIds.includes(doc.id)"
            @click.stop="onDeleteDoc(doc.id)"
          >
            <span v-if="deletingIds.includes(doc.id)" class="mini-spinner"></span>
            <svg v-else viewBox="0 0 24 24" width="14" height="14" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="3 6 5 6 21 6"></polyline>
              <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
            </svg>
          </button>

          <input 
            type="checkbox" 
            :checked="selectedIds.includes(doc.id)" 
            @change="toggleSelect(doc.id)"
            class="custom-checkbox"
            aria-label="Select source"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue';
import { uploadDocument, deleteDocument } from '../services/api.js';

const props = defineProps({
  documents: {
    type: Array,
    required: true,
  },
  selectedIds: {
    type: Array,
    required: true,
  },
  collapsed: {
    type: Boolean,
    default: false,
  },
  notebookId: {
    type: [Number, null],
    default: null,
  },
});

const emit = defineEmits([
  'document-added',
  'delete-document',
  'update:selectedIds',
  'toggle-collapse'
]);

const fileInputRef = ref(null);
const pendingUploads = ref([]);
const deletingIds = ref([]);
const errorMsg = ref('');
let errorTimer = null;

const isUploading = computed(() => pendingUploads.value.length > 0);

const isAllSelected = computed(() => {
  if (props.documents.length === 0) return false;
  return props.documents.every(doc => props.selectedIds.includes(doc.id));
});

function formatSize(kb) {
  if (!kb) return '0 KB';
  if (kb >= 1024) {
    return `${(kb / 1024).toFixed(1)} MB`;
  }
  return `${kb} KB`;
}

function showError(msg) {
  errorMsg.value = msg;
  clearTimeout(errorTimer);
  errorTimer = setTimeout(() => {
    errorMsg.value = '';
  }, 5000);
}

async function onFileSelected(event) {
  const files = Array.from(event.target.files || []);
  event.target.value = ''; // Reset
  if (files.length === 0) return;

  const uploadTasks = files.map(async (file) => {
    const tempId = 'pending-' + Math.random().toString(36).substr(2, 9);
    pendingUploads.value.push({ id: tempId, name: file.name });

    try {
      const result = await uploadDocument(file, props.notebookId);
      emit('document-added', result);
      
      // Auto-select newly uploaded documents
      const newSelected = [...props.selectedIds, result.id];
      emit('update:selectedIds', newSelected);
    } catch (err) {
      showError(err.message || `Upload failed for ${file.name}`);
    } finally {
      pendingUploads.value = pendingUploads.value.filter(p => p.id !== tempId);
    }
  });

  await Promise.allSettled(uploadTasks);
}

async function onDeleteDoc(docId) {
  deletingIds.value.push(docId);
  try {
    await deleteDocument(docId);
    emit('delete-document', docId);
    // Remove from selected list if it was selected
    const newSelected = props.selectedIds.filter(id => id !== docId);
    emit('update:selectedIds', newSelected);
  } catch (err) {
    showError(err.message || 'Delete failed');
  } finally {
    deletingIds.value = deletingIds.value.filter(id => id !== docId);
  }
}

function toggleSelect(docId) {
  const newSelected = props.selectedIds.includes(docId)
    ? props.selectedIds.filter(id => id !== docId)
    : [...props.selectedIds, docId];
  emit('update:selectedIds', newSelected);
}

function toggleSelectAll() {
  if (isAllSelected.value) {
    emit('update:selectedIds', []);
  } else {
    emit('update:selectedIds', props.documents.map(d => d.id));
  }
}
</script>

<style scoped>
.document-manager {
  display: flex;
  flex-direction: column;
  gap: var(--space-6);
  padding: var(--space-8);
  height: 100%;
  overflow: hidden;
  transition: padding var(--motion-normal) ease;
}

.document-manager.is-collapsed {
  padding: var(--space-8) var(--space-4);
  align-items: center;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  flex-shrink: 0;
}

.header h2 {
  margin: 0;
  font-size: var(--font-size-xl);
  color: var(--color-text-secondary);
  font-weight: 600;
}

.collapse-btn {
  background: transparent;
  color: var(--color-text-inverse);
  border: none;
  cursor: pointer;
  padding: var(--space-2);
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background var(--motion-fast) ease, color var(--motion-fast) ease;
}

.collapse-btn:hover {
  background: var(--color-surface-raised);
  color: var(--color-text-secondary);
}

/* Upload Button */
.upload-btn {
  background: var(--color-surface-raised);
  color: var(--color-text-secondary);
  border: 1px solid var(--color-text-inverse);
  border-radius: var(--radius-pill);
  padding: var(--space-4) var(--space-8);
  font-family: inherit;
  font-size: var(--font-size-sm);
  font-weight: 500;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  flex-shrink: 0;
  transition: background var(--motion-fast) ease;
}

.upload-btn:hover {
  background: var(--color-surface-muted);
}

.upload-btn-collapsed {
  width: 32px;
  height: 32px;
  border-radius: var(--radius-pill);
  background: var(--color-surface-raised);
  color: var(--color-text-secondary);
  border: 1px stroke var(--color-text-inverse);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--font-size-2xl);
  flex-shrink: 0;
}

.upload-btn-collapsed:hover {
  background: var(--color-surface-muted);
}

/* Select All Row */
.select-all-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 var(--space-2);
  color: var(--color-text-inverse);
  font-size: var(--font-size-sm);
  flex-shrink: 0;
}

.custom-checkbox {
  width: 16px;
  height: 16px;
  accent-color: var(--color-text-secondary);
  cursor: pointer;
}

/* Document List */
.document-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  overflow-y: auto;
  flex: 1;
  width: 100%;
}

.document-card {
  background: var(--color-surface-raised);
  border-radius: var(--radius-md);
  padding: var(--space-6);
  display: flex;
  align-items: center;
  gap: var(--space-4);
  position: relative;
  transition: background var(--motion-fast) ease;
  min-height: 56px;
}

.document-card:hover {
  background: var(--color-surface-muted);
}

.document-card.is-selected {
  border-left: 3px solid var(--color-text-secondary);
}

.doc-icon-wrapper {
  color: #4285f4; /* PDF Icon color */
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.doc-info {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  min-width: 0;
  flex-grow: 1;
}

.doc-name {
  font-size: var(--font-size-md);
  color: var(--color-text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.doc-meta {
  font-size: var(--font-size-xs);
  color: var(--color-text-tertiary);
}

.card-controls {
  display: flex;
  align-items: center;
  gap: var(--space-4);
}

.delete-btn {
  background: transparent;
  color: var(--color-text-inverse);
  border: none;
  cursor: pointer;
  padding: var(--space-2);
  border-radius: var(--radius-sm);
  opacity: 0;
  transition: opacity var(--motion-fast) ease, color var(--motion-fast) ease;
  display: flex;
  align-items: center;
  justify-content: center;
}

.document-card:hover .delete-btn,
.delete-btn:focus-visible {
  opacity: 1;
}

.delete-btn:hover {
  color: #ea4335; /* Red delete hover */
}

/* Skeleton/Pending Cards */
.pending-card {
  position: relative;
  overflow: hidden;
}

.pending-info {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  flex-grow: 1;
}

.uploading-text {
  font-size: var(--font-size-xs);
  color: var(--color-text-inverse);
  animation: pulse 1.5s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 0.6; }
  50% { opacity: 1; }
}

.skeleton-shimmer {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: linear-gradient(
    90deg,
    transparent 25%,
    rgba(255, 255, 255, 0.05) 50%,
    transparent 75%
  );
  background-size: 200% 100%;
  animation: shimmer var(--motion-normal) infinite;
  pointer-events: none;
}

@keyframes shimmer {
  0%   { background-position: -200% 0; }
  100% { background-position:  200% 0; }
}

.mini-spinner {
  width: 12px;
  height: 12px;
  border: 2px solid var(--color-text-tertiary);
  border-top-color: transparent;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.error-card {
  background: rgba(234, 67, 53, 0.1);
  border: 1px solid #ea4335;
  border-radius: var(--radius-md);
  padding: var(--space-4) var(--space-6);
  font-size: var(--font-size-sm);
  color: #ea4335;
}
</style>
