const thread = document.querySelector("#thread");
const empty = document.querySelector("#empty");
const form = document.querySelector("#composer");
const question = document.querySelector("#question");
const send = document.querySelector("#send");
const recents = document.querySelector("#recents");
const keyDialog = document.querySelector("#key-dialog");
const keyInput = document.querySelector("#api-key");
const keyButton = document.querySelector("#key-button");

const STORAGE = "knowledge-chats";
let chats = loadChats();
let currentId = chats[0]?.id ?? null;

function loadChats() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE)) ?? [];
  } catch {
    return [];
  }
}

function saveChats() {
  localStorage.setItem(STORAGE, JSON.stringify(chats));
}

function key() {
  return sessionStorage.getItem("rag_api_key") ?? "";
}

function current() {
  return chats.find((chat) => chat.id === currentId) ?? null;
}

function renderRecents() {
  recents.replaceChildren();
  for (const chat of chats) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "recent";
    button.textContent = chat.title;
    if (chat.id === currentId) button.setAttribute("aria-current", "true");
    button.addEventListener("click", () => {
      currentId = chat.id;
      render();
    });
    item.append(button);
    recents.append(item);
  }
  keyButton.textContent = key() ? "API key saved" : "Set API key";
}

function renderThread() {
  const chat = current();
  thread.querySelectorAll(".message, .message-list").forEach((node) => node.remove());
  if (!chat || chat.messages.length === 0) {
    empty.hidden = false;
    return;
  }
  empty.hidden = true;
  const list = document.createElement("div");
  list.className = "message-list";
  for (const message of chat.messages) list.append(renderMessage(message));
  thread.append(list);
  thread.scrollTop = thread.scrollHeight;
}

function renderMessage(message) {
  const block = document.createElement("article");
  block.className = `message ${message.role}`;
  if (message.role === "user") {
    const text = document.createElement("p");
    text.textContent = message.content;
    block.append(text);
    return block;
  }
  const body = document.createElement("p");
  body.className = message.pending ? "body pending" : message.error ? "body error" : "body";
  body.textContent = message.content;
  block.append(body);
  if (message.citations?.length) {
    const sources = document.createElement("div");
    sources.className = "sources";
    for (const citation of message.citations) {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "source";
      const title = document.createElement("strong");
      title.textContent = `[${citation.n}] ${citation.file}`;
      const section = document.createElement("span");
      section.textContent = citation.section || "Section";
      const excerpt = document.createElement("p");
      excerpt.textContent = citation.text;
      card.append(title, section, excerpt);
      card.addEventListener("click", () => card.classList.toggle("open"));
      sources.append(card);
    }
    block.append(sources);
  }
  return block;
}

function render() {
  renderRecents();
  renderThread();
}

function startChat() {
  currentId = crypto.randomUUID();
  chats.unshift({ id: currentId, title: "New chat", messages: [] });
  saveChats();
  render();
  question.focus();
}

async function ask(text) {
  const chat = current() ?? startAndReturn();
  if (chat.messages.length === 0) chat.title = text.slice(0, 42);
  chat.messages.push({ role: "user", content: text });
  const pending = { role: "assistant", content: "Looking through the documents…", pending: true, citations: [] };
  chat.messages.push(pending);
  saveChats();
  render();
  send.disabled = true;
  try {
    const response = await fetch("/ask", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${key()}`,
      },
      body: JSON.stringify({ query: text }),
    });
    if (response.status === 401) {
      pending.content = "That API key was rejected. Set a valid key and try again.";
      pending.error = true;
      sessionStorage.removeItem("rag_api_key");
    } else if (!response.ok) {
      pending.content = "The request failed. Check that the server and Ollama are running.";
      pending.error = true;
    } else {
      const payload = await response.json();
      pending.content = payload.answer;
      pending.citations = payload.citations ?? [];
    }
  } catch {
    pending.content = "Could not reach the server.";
    pending.error = true;
  }
  pending.pending = false;
  send.disabled = false;
  saveChats();
  render();
}

function startAndReturn() {
  startChat();
  return current();
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = question.value.trim();
  if (!text || send.disabled) return;
  if (!key()) {
    keyDialog.showModal();
    return;
  }
  question.value = "";
  question.style.height = "auto";
  ask(text);
});

question.addEventListener("input", () => {
  question.style.height = "auto";
  question.style.height = `${question.scrollHeight}px`;
});

question.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

document.querySelector("#new-chat").addEventListener("click", startChat);
keyButton.addEventListener("click", () => keyDialog.showModal());
document.querySelector("#key-cancel").addEventListener("click", () => keyDialog.close());
document.querySelector("#key-form").addEventListener("submit", () => {
  const value = keyInput.value.trim();
  if (value) sessionStorage.setItem("rag_api_key", value);
  keyInput.value = "";
  renderRecents();
});

if (!currentId) startChat();
else render();
if (!key()) keyDialog.showModal();
