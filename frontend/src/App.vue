<template>
  <div class="app-container">
    <HeaderBar
      :notebooks="notebooks"
      :currentNotebookId="currentNotebookId"
      @select-notebook="handleSelectNotebook"
      @create-notebook="handleCreateNotebook"
    />

    <div class="app-layout" ref="appRef">
      <aside class="sidebar" :class="{ 'is-collapsed': sidebarCollapsed }">
        <DocumentManager
          :documents="documents"
          v-model:selectedIds="selectedDocumentIds"
          :collapsed="sidebarCollapsed"
          :notebookId="currentNotebookId"
          @document-added="handleDocumentAdded"
          @delete-document="handleDelete"
          @toggle-collapse="sidebarCollapsed = !sidebarCollapsed"
        />
      </aside>
      <main class="chat-main">
        <ChatInterface
          :messages="messages"
          :selectedIds="selectedDocumentIds"
          :notebookId="currentNotebookId"
          @message-added="handleMessageAdded"
          @message-resolved="handleMessageResolved"
          @remove-message="handleRemoveMessage"
        />
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue';
import HeaderBar from './components/HeaderBar.vue';
import DocumentManager from './components/DocumentManager.vue';
import ChatInterface from './components/ChatInterface.vue';
import { 
  fetchNotebooks, 
  createNotebook, 
  fetchDocuments, 
  fetchMessages 
} from './services/api.js';

const appRef = ref(null);
const sidebarCollapsed = ref(false);

// State
const notebooks = ref([]);
const currentNotebookId = ref(null);
const documents = ref([]);
const messages = ref([]);
const selectedDocumentIds = ref([]);

// Keyboard focus trap
function handleKeydown(e) {
  if (e.key === 'Tab' && appRef.value) {
    const focusableElements = appRef.value.querySelectorAll(
      'a[href], button, textarea, input, select, [tabindex]:not([tabindex="-1"])'
    );
    if (focusableElements.length === 0) return;
    
    const first = focusableElements[0];
    const last = focusableElements[focusableElements.length - 1];

    if (e.shiftKey) {
      if (document.activeElement === first) {
        last.focus();
        e.preventDefault();
      }
    } else {
      if (document.activeElement === last) {
        first.focus();
        e.preventDefault();
      }
    }
  }
}

// Lifecycle
onMounted(async () => {
  document.addEventListener('keydown', handleKeydown);
  await loadNotebooks();
});

onUnmounted(() => {
  document.removeEventListener('keydown', handleKeydown);
});

// Load Notebooks & Bootstrap
async function loadNotebooks() {
  try {
    const nbs = await fetchNotebooks();
    notebooks.value = nbs;
    if (nbs.length === 0) {
      // Auto-create a default notebook if none exist
      const defaultNb = await createNotebook('My Notebook');
      notebooks.value = [defaultNb];
      currentNotebookId.value = defaultNb.id;
    } else {
      currentNotebookId.value = nbs[0].id;
    }
  } catch (err) {
    console.error('Error loading notebooks:', err);
  }
}

// Watch current notebook changes to hydrate state
watch(currentNotebookId, async (newId) => {
  if (newId !== null) {
    await hydrateNotebook(newId);
  }
});

async function hydrateNotebook(notebookId) {
  try {
    const docs = await fetchDocuments(notebookId);
    documents.value = docs;
    // Auto-select all documents on initial load
    selectedDocumentIds.value = docs.map(d => d.id);

    const msgs = await fetchMessages(notebookId);
    messages.value = msgs.map(m => ({
      id: m.id,
      role: m.role,
      content: m.content,
      citations: m.sources.map(s => `${s.filename}, p.${s.page}`),
      isLoading: false,
      isError: false
    }));
  } catch (err) {
    console.error('Error hydrating notebook:', err);
  }
}

// Handlers
async function handleSelectNotebook(id) {
  currentNotebookId.value = id;
}

async function handleCreateNotebook(name) {
  try {
    const newNb = await createNotebook(name);
    notebooks.value.push(newNb);
    currentNotebookId.value = newNb.id;
  } catch (err) {
    alert('Failed to create notebook: ' + err.message);
  }
}

function handleDocumentAdded(doc) {
  documents.value.push(doc);
}

function handleDelete(id) {
  documents.value = documents.value.filter((d) => d.id !== id);
}

function handleMessageAdded(msg) {
  messages.value.push(msg);
}

function handleMessageResolved(update) {
  const msg = messages.value.find((m) => m.id === update.id);
  if (!msg) return;
  Object.assign(msg, update);
}

function handleRemoveMessage(id) {
  messages.value = messages.value.filter((m) => m.id !== id);
}
</script>

<style scoped>
.app-container {
  display: flex;
  flex-direction: column;
  height: 100%;   /* fill #app which is already 100vh via html/body */
  width: 100%;    /* never 100vw — that excludes scrollbar width and can overflow */
  overflow: hidden;
  background-color: var(--color-surface-base);
}

.app-layout {
  display: flex;
  flex: 1;
  min-height: 0; /* Ensures inner flex items scroll correctly */
  width: 100%;
}

.sidebar {
  width: 280px;
  flex-shrink: 0;
  border-right: 1px solid var(--color-surface-raised);
  background-color: var(--color-surface-base);
  transition: width var(--motion-normal) ease;
  overflow: hidden;
}

.sidebar.is-collapsed {
  width: 56px;
}

.chat-main {
  flex-grow: 1;
  background-color: var(--color-surface-base);
  display: flex;
  flex-direction: column;
  position: relative;
  min-width: 0;
}
</style>
