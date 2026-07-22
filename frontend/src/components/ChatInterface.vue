<template>
  <div class="chat-interface">
    <!-- Messages List -->
    <div class="message-list" ref="messageListRef">
      <!-- Empty State -->
      <div v-if="messages.length === 0" class="empty-state">
        <div class="empty-state-card">
          <h3>Chat with your sources</h3>
          <p>Ask questions, summarize key highlights, or find connections across your selected documents.</p>
        </div>
      </div>

      <div
        v-for="msg in messages"
        :key="msg.id"
        class="message-wrapper"
        :class="msg.role === 'user' ? 'is-user' : 'is-assistant'"
      >
        <!-- Loading / typing indicator -->
        <div v-if="msg.isLoading" class="message-content">
          <div class="typing-indicator" aria-label="Assistant is typing">
            <span></span><span></span><span></span>
          </div>
        </div>

        <!-- Error bubble -->
        <div v-else-if="msg.isError" class="message-content">
          <div class="message-bubble error-bubble">
            <span>{{ msg.content }}</span>
            <button
              class="retry-btn"
              @click="retry(msg)"
              aria-label="Retry this question"
            >↩ Retry</button>
          </div>
        </div>

        <!-- Normal bubble -->
        <div v-else class="message-content">
          <!-- Render HTML content for assistant (markdown) and plain text for user -->
          <div 
            v-if="msg.role === 'assistant'" 
            class="message-bubble assistant-markdown" 
            v-html="renderMarkdown(msg.content)"
          ></div>
          <div v-else class="message-bubble">{{ msg.content }}</div>

          <!-- Citation chips -->
          <div v-if="msg.role === 'assistant' && msg.citations?.length" class="citations">
            <span
              v-for="(cite, i) in msg.citations"
              :key="i"
              class="citation-chip"
            >{{ cite }}</span>
          </div>

          <!-- Semantic Cache Indicator -->
          <div v-if="msg.role === 'assistant' && msg.cached" class="cached-badge">
            ⚡ Semantic Cache Hit
          </div>
        </div>
      </div>
    </div>

    <!-- Input Bar -->
    <div class="input-bar">
      <div class="input-container">
        <textarea
          id="chat-input"
          v-model="inputText"
          class="chat-input"
          placeholder="Start typing..."
          rows="1"
          :disabled="isSending"
          @keydown="handleKeydown"
          @keydown.esc="inputText = ''"
          @input="autoResize"
          ref="textareaRef"
        ></textarea>
        
        <div class="input-controls">
          <span class="sources-indicator">
            {{ selectedIds.length }} {{ selectedIds.length === 1 ? 'source' : 'sources' }}
          </span>
          <button
            id="send-btn"
            class="send-btn"
            :class="{ 'is-loading': isSending }"
            :disabled="isSending || inputText.trim() === ''"
            @click="sendMessage()"
            aria-label="Send message"
          >
            <span v-if="isSending" class="spinner" aria-hidden="true"></span>
            <svg v-else viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round">
              <line x1="22" y1="2" x2="11" y2="13"></line>
              <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
            </svg>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick, onMounted } from 'vue';
import { sendMessageStream } from '../services/api.js';
import MarkdownIt from 'markdown-it';

const md = new MarkdownIt({
  html: false,    // disable raw HTML in source (XSS safety)
  breaks: true,   // convert \n to <br> inside paragraphs
  linkify: true,  // auto-link URLs
});

const props = defineProps({
  messages: {
    type: Array,
    required: true,
  },
  selectedIds: {
    type: Array,
    required: true,
  },
  notebookId: {
    type: [Number, null],
    default: null,
  },
});

const emit = defineEmits(['message-added', 'message-resolved', 'remove-message']);

const inputText = ref('');
const isSending = ref(false);
const messageListRef = ref(null);
const textareaRef = ref(null);

onMounted(() => {
  textareaRef.value?.focus();
});

function handleKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
}

function autoResize() {
  const el = textareaRef.value;
  if (!el) return;
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 150) + 'px';
}

async function scrollToBottom() {
  await nextTick();
  const list = messageListRef.value;
  if (list) list.scrollTop = list.scrollHeight;
}

function renderMarkdown(text) {
  if (!text) return '';
  return md.render(text);
}

async function sendMessage(questionOverride = null) {
  const question = questionOverride ?? inputText.value.trim();
  if (!question || isSending.value) return;

  if (!questionOverride) {
    inputText.value = '';
    if (textareaRef.value) textareaRef.value.style.height = 'auto';
  }

  // 1. Push user message
  const userMsgId = Date.now();
  emit('message-added', { id: userMsgId, role: 'user', content: question });

  // 2. Push loading assistant placeholder
  const aiMsgId = Date.now() + 1;
  emit('message-added', { id: aiMsgId, role: 'assistant', content: '', isLoading: true });

  isSending.value = true;
  await scrollToBottom();

  try {
    let fullContent = '';
    let isFirstToken = true;
    let isCachedHit = false;

    await sendMessageStream(
      question,
      props.notebookId,
      props.selectedIds,
      (token) => {
        fullContent += token;
        emit('message-resolved', {
          id: aiMsgId,
          content: fullContent,
          citations: [],
          isLoading: false,
          isError: false,
          cached: isCachedHit,
        });
        
        if (isFirstToken) {
          isFirstToken = false;
          scrollToBottom();
        }
      },
      (sources) => {
        const citations = sources.map(
          (s) => `${s.filename}, p.${s.page}`
        );
        emit('message-resolved', {
          id: aiMsgId,
          content: fullContent,
          citations,
          isLoading: false,
          isError: false,
          cached: isCachedHit,
        });
      },
      (cachedVal) => {
        isCachedHit = cachedVal;
      }
    );
  } catch (err) {
    emit('message-resolved', {
      id: aiMsgId,
      content: err.message ?? 'Something went wrong. Please try again.',
      citations: [],
      isLoading: false,
      isError: true,
      question,
    });
  } finally {
    isSending.value = false;
    await scrollToBottom();
  }
}

function retry(msg) {
  emit('remove-message', msg.id);
  sendMessage(msg.question);
}
</script>

<style scoped>
.chat-interface {
  display: flex;
  flex-direction: column;
  height: 100%;
  width: 100%;
  min-height: 0; /* Allows container shrinking without forcing scrollbar */
  background-color: var(--color-surface-base);
}

/* ── Message List ─────────────────────────────────────────────────────── */
.message-list {
  flex-grow: 1;
  overflow-y: auto;
  min-height: 0;
  padding: var(--space-8);
  display: flex;
  flex-direction: column;
  gap: var(--space-8);
}

/* No phantom scrollbar on initial empty state */
.empty-state {
  margin: auto;
  color: var(--color-text-primary);
  text-align: center;
  max-width: 480px;
  padding: var(--space-8);
}

.empty-state-card {
  background: var(--color-surface-muted);
  border: 1px solid var(--color-surface-raised);
  border-radius: var(--radius-lg);
  padding: var(--space-8);
}

.empty-state-card h3 {
  margin-top: 0;
  font-size: var(--font-size-2xl);
  color: var(--color-text-secondary);
  font-weight: 600;
}

.empty-state-card p {
  color: var(--color-text-inverse);
  font-size: var(--font-size-sm);
  line-height: 1.5;
  margin-bottom: 0;
}

.message-wrapper {
  display: flex;
  width: 100%;
}

.message-wrapper.is-user  { justify-content: flex-end; }
.message-wrapper.is-assistant { justify-content: flex-start; }

.message-content {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  max-width: 85%;
}

/* ── Bubbles ────────────────────────────────────────────────────────── */
.message-bubble {
  padding: var(--space-5) var(--space-7);
  border-radius: var(--radius-lg);
  font-size: var(--font-size-md);
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
  transition: opacity var(--motion-normal) ease;
}

.is-user .message-bubble {
  background: var(--color-surface-raised);
  color: var(--color-text-secondary);
  border-bottom-right-radius: var(--radius-xs);
  text-align: left;
}

/* Left-aligned assistant bubble with markdown-like styling */
.is-assistant .message-bubble {
  background: transparent;
  color: var(--color-text-primary);
  border-bottom-left-radius: var(--radius-xs);
  padding-left: 0; /* Matches NotebookLM left aligned response alignment */
  text-align: left;
  white-space: normal; /* Override pre-wrap for structured HTML parsing */
}

/* ── markdown-it rendered output styles ──────────────────────────────── */
/* These target the actual HTML tags that markdown-it generates.          */
.assistant-markdown :deep(h1),
.assistant-markdown :deep(h2),
.assistant-markdown :deep(h3),
.assistant-markdown :deep(h4) {
  margin: 18px 0 10px 0;
  color: var(--color-text-secondary);
  font-weight: 700;
  line-height: 1.3;
  text-align: left;
}
.assistant-markdown :deep(h1) { font-size: var(--font-size-3xl); }
.assistant-markdown :deep(h2) { font-size: var(--font-size-2xl); }
.assistant-markdown :deep(h3) { font-size: 18px; }
.assistant-markdown :deep(h4) { font-size: var(--font-size-xl); }

.assistant-markdown :deep(p) {
  margin: 0 0 12px 0;
  text-align: left;
  line-height: 1.7;
}

.assistant-markdown :deep(ul),
.assistant-markdown :deep(ol) {
  margin: 0 0 12px 0;
  padding-left: 20px;
  text-align: left;
}

.assistant-markdown :deep(li) {
  margin-bottom: 6px;
  line-height: 1.6;
}

/* Nested lists */
.assistant-markdown :deep(li > ul),
.assistant-markdown :deep(li > ol) {
  margin: 4px 0 0 0;
}

.assistant-markdown :deep(strong) {
  color: var(--color-text-secondary);
  font-weight: 700;
}

.assistant-markdown :deep(em) {
  font-style: italic;
}

.assistant-markdown :deep(code) {
  background: var(--color-surface-raised);
  padding: 0.15em 0.4em;
  border-radius: 4px;
  font-size: 0.88em;
  font-family: 'SF Mono', 'Fira Code', monospace;
}

.assistant-markdown :deep(pre) {
  background: var(--color-surface-raised);
  border-radius: var(--radius-xs);
  padding: 12px 16px;
  overflow-x: auto;
  margin: 0 0 12px 0;
}

.assistant-markdown :deep(pre code) {
  background: none;
  padding: 0;
  font-size: 0.85em;
}

/* Error bubble */
.error-bubble {
  background: var(--color-surface-raised);
  color: var(--color-text-inverse);
  border: 1px solid var(--color-text-inverse);
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

/* Retry Button */
.retry-btn {
  align-self: flex-start;
  background: transparent;
  color: var(--color-text-primary);
  border: 1px solid var(--color-text-inverse);
  border-radius: var(--radius-pill);
  padding: var(--space-2) var(--space-6);
  font-family: inherit;
  font-size: var(--font-size-xs);
  cursor: pointer;
  transition: background var(--motion-fast) ease, color var(--motion-fast) ease;
}

.retry-btn:hover {
  background: var(--color-surface-muted);
  color: var(--color-text-secondary);
}

/* ── Citations ──────────────────────────────────────────────────────── */
.citations {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  padding-left: 0;
}

.citation-chip {
  background: var(--color-surface-raised);
  color: var(--color-text-inverse);
  font-size: var(--font-size-xs);
  padding: var(--space-2) var(--space-5);
  border-radius: var(--radius-pill);
}

.cached-badge {
  display: inline-flex;
  align-items: center;
  align-self: flex-start;
  gap: var(--space-2);
  background: rgba(170, 59, 255, 0.1);
  border: 1px solid rgba(170, 59, 255, 0.3);
  color: var(--accent);
  font-size: var(--font-size-xs);
  padding: var(--space-2) var(--space-5);
  border-radius: var(--radius-pill);
  font-weight: 600;
  margin-top: var(--space-1);
}

/* ── Typing Indicator ───────────────────────────────────────────────── */
.typing-indicator {
  background: var(--color-surface-muted);
  border-radius: var(--radius-lg);
  border-bottom-left-radius: var(--radius-xs);
  padding: var(--space-5) var(--space-7);
  display: flex;
  align-items: center;
  gap: var(--space-3);
}

.typing-indicator span {
  display: block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--color-text-inverse);
  animation: bounce var(--motion-normal) infinite alternate;
}

.typing-indicator span:nth-child(1) { animation-delay: 0ms; }
.typing-indicator span:nth-child(2) { animation-delay: 100ms; }
.typing-indicator span:nth-child(3) { animation-delay: 200ms; }

@keyframes bounce {
  0% { transform: translateY(0); opacity: 0.5; }
  100% { transform: translateY(-5px); opacity: 1; }
}

/* ── Input Bar ──────────────────────────────────────────────────────── */
.input-bar {
  padding: var(--space-8);
  background-color: var(--color-surface-base);
  border-top: 1px solid var(--color-surface-raised);
  flex-shrink: 0;
}

.input-container {
  display: flex;
  flex-direction: column;
  background-color: var(--color-surface-muted);
  border: 1px solid var(--color-surface-raised);
  border-radius: var(--radius-lg);
  padding: var(--space-4) var(--space-6);
}

.chat-input {
  background: transparent;
  border: none;
  color: var(--color-text-primary);
  font-family: inherit;
  font-size: var(--font-size-md);
  resize: none;
  outline: none;
  line-height: 1.5;
  min-height: 24px;
  max-height: 150px;
  overflow-y: auto;
  width: 100%;
}

.chat-input::placeholder {
  color: var(--color-text-inverse);
}

.input-controls {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: var(--space-3);
  border-top: 1px solid rgba(255, 255, 255, 0.05);
  padding-top: var(--space-3);
}

.sources-indicator {
  font-size: var(--font-size-xs);
  color: var(--color-text-inverse);
  background-color: var(--color-surface-raised);
  padding: var(--space-2) var(--space-5);
  border-radius: var(--radius-pill);
}

/* Send Button */
.send-btn {
  background: var(--color-surface-raised);
  color: var(--color-text-secondary);
  border: none;
  border-radius: var(--radius-pill);
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background var(--motion-fast) ease, transform var(--motion-fast) ease;
  flex-shrink: 0;
}

.send-btn:hover:not(:disabled) {
  background: var(--color-surface-base);
}

.send-btn:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}

.send-btn.is-loading {
  color: transparent;
}

.spinner {
  position: absolute;
  width: 14px;
  height: 14px;
  border: 2px solid var(--color-text-tertiary);
  border-top-color: transparent;
  border-radius: 50%;
  animation: spin var(--motion-normal) linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
