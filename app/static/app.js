const screens = [...document.querySelectorAll("[data-screen]")];
const stepDots = [...document.querySelectorAll("[data-step-dot]")];
const categoryOptions = [...document.querySelectorAll("[data-category]")];
const spreadOptions = [...document.querySelectorAll("[data-spread]")];
const shuffleButton = document.querySelector("#shuffle-button");
const revealButton = document.querySelector("#reveal-button");
const choiceRow = document.querySelector("#choice-row");
const selectionCount = document.querySelector("#selection-count");
const errorMessage = document.querySelector("#reading-error");
const interpretationCard = document.querySelector("#interpretation-card");
const readingProgress = document.querySelector("#reading-progress");
const actionFeedback = document.querySelector("#action-feedback");
const diaryDialog = document.querySelector("#diary-dialog");
const diaryList = document.querySelector("#diary-list");
const sessionLayout = document.querySelector(".session-layout");
const apiFields = JSON.parse(sessionLayout.dataset.apiFields);
const readingCopy = JSON.parse(sessionLayout.dataset.readingCopy);
const diaryKey = `fire-glass-reading-diary:${sessionLayout.dataset.userId}`;
const reading = {
  category: sessionLayout.dataset.defaultCategory,
  spread: spreadOptions[0].dataset.spread,
  spreadLabel: spreadOptions[0].querySelector("strong").textContent,
  cardCount: Number(spreadOptions[0].dataset.cardCount),
  categoryFocus: "",
  question: "",
  cards: [],
  selected: new Set(),
  currentCard: 0,
};

const romanNumerals = ["I", "II", "III"];
let touchStartX = null;
let accessToken = null;
const sectionTrackingId =
  sessionStorage.getItem("fire-glass-analytics-session") || crypto.randomUUID();
sessionStorage.setItem("fire-glass-analytics-session", sectionTrackingId);
let activeTrackedSection = null;
let analyticsQueue = Promise.resolve();

function trackSection(section) {
  analyticsQueue = analyticsQueue
    .then(async () => {
      const response = await fetch("/api/analytics/section", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          [apiFields.sessionId]: sectionTrackingId,
          [apiFields.section]: section,
        }),
        keepalive: true,
      });
      if (!response.ok) {
        console.error(`Analytics tracking failed with status ${response.status}.`);
      }
    })
    .catch((error) => {
      console.error("Could not send section analytics.", error);
    });
}

async function getAccessToken() {
  if (accessToken) return accessToken;

  const response = await fetch("/auth/session-token", { method: "POST" });
  if (response.status === 401) {
    window.location.assign("/login");
    throw new Error(readingCopy.session_expired);
  }
  if (!response.ok) {
    throw new Error(readingCopy.session_validation_error);
  }

  const result = await response.json();
  accessToken = result[apiFields.accessToken];
  return accessToken;
}

async function authenticatedFetch(url, options) {
  let token = await getAccessToken();
  let response = await fetch(url, {
    ...options,
    headers: { ...options.headers, Authorization: `Bearer ${token}` },
  });

  if (response.status === 401) {
    accessToken = null;
    token = await getAccessToken();
    response = await fetch(url, {
      ...options,
      headers: { ...options.headers, Authorization: `Bearer ${token}` },
    });
  }
  if (response.status === 401) {
    window.location.assign("/login");
  }
  return response;
}

function getSavedReadings() {
  const savedReadings = JSON.parse(localStorage.getItem(diaryKey) || "[]");
  if (!Array.isArray(savedReadings)) {
    throw new Error(readingCopy.diary_format_error);
  }
  return savedReadings;
}

function updateDiaryCount() {
  const count = document.querySelector("#diary-count");
  try {
    count.textContent = String(getSavedReadings().length);
    count.removeAttribute("title");
  } catch (error) {
    count.textContent = "!";
    count.title =
      error instanceof Error ? error.message : readingCopy.diary_read_error;
  }
}

function renderDiary() {
  const savedReadings = getSavedReadings();
  if (savedReadings.length === 0) {
    const empty = document.createElement("p");
    empty.className = "diary-empty";
    empty.textContent =
      readingCopy.diary_empty;
    diaryList.replaceChildren(empty);
    return;
  }

  diaryList.replaceChildren(
    ...savedReadings.map((savedReading) => {
      const entry = document.createElement("article");
      entry.className = "diary-entry";
      const heading = document.createElement("div");
      heading.className = "diary-entry-heading";
      const category = document.createElement("span");
      category.className = "diary-entry-category";
      category.textContent =
        savedReading.categoryLabel || savedReading.category || readingCopy.diary_default_category;
      const spread = document.createElement("span");
      spread.className = "diary-entry-spread";
      spread.textContent = savedReading.spreadLabel || readingCopy.diary_default_spread;
      const date = document.createElement("time");
      const parsedDate = new Date(savedReading.date);
      date.textContent = Number.isNaN(parsedDate.getTime())
        ? readingCopy.diary_unknown_date
        : new Intl.DateTimeFormat("es", {
            dateStyle: "medium",
            timeStyle: "short",
          }).format(parsedDate);
      heading.append(category, spread, date);
      entry.append(heading);

      if (savedReading.question) {
        const question = document.createElement("p");
        question.className = "diary-question";
        question.textContent = `“${savedReading.question}”`;
        entry.append(question);
      }
      if (savedReading.categoryFocus) {
        const focus = document.createElement("p");
        focus.className = "diary-focus";
        focus.textContent = savedReading.categoryFocus;
        entry.append(focus);
      }

      const cards = document.createElement("div");
      cards.className = "diary-cards";
      savedReading.cards.forEach((card) => {
        const item = document.createElement("section");
        item.className = "diary-card-entry";
        const title = document.createElement("h3");
        title.textContent = `${card.position} · ${card.name}`;
        const keywords = document.createElement("p");
        keywords.className = "diary-keywords";
        keywords.textContent = Array.isArray(card.keywords)
          ? card.keywords.join(" · ")
          : "";
        const interpretation = document.createElement("p");
        interpretation.className = "diary-interpretation";
        interpretation.textContent = card.interpretation || "";
        item.append(title, keywords, interpretation);
        cards.append(item);
      });
      entry.append(cards);
      return entry;
    }),
  );
}

document.querySelector("#open-diary").addEventListener("click", () => {
  try {
    renderDiary();
  } catch (error) {
    const message = document.createElement("p");
    message.className = "diary-error";
    message.textContent =
      error instanceof Error ?       error.message : readingCopy.diary_open_error;
    diaryList.replaceChildren(message);
  }
  diaryDialog.showModal();
});
document.querySelector("#close-diary").addEventListener("click", () => {
  diaryDialog.close();
});

document.querySelector("#download-reading").addEventListener("click", async (event) => {
  const downloadButton = event.currentTarget;
  downloadButton.disabled = true;
  downloadButton.textContent = readingCopy.download_loading;
  actionFeedback.textContent = "";
  try {
    const response = await authenticatedFetch("/api/reading/download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        [apiFields.category]: reading.category,
        [apiFields.spread]: reading.spread,
        [apiFields.cards]: reading.cards.map((card) => ({
          [apiFields.position]: card.position,
          [apiFields.name]: card.name,
        })),
      }),
    });
    if (!response.ok) {
      const result = await response.json();
      throw new Error(
        typeof result[apiFields.detail] === "string"
          ? result[apiFields.detail]
          : readingCopy.download_generic_error,
      );
    }

    const downloadUrl = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = downloadUrl;
    link.download = readingCopy.download_filename;
    document.body.append(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(downloadUrl), 1000);
    actionFeedback.textContent = readingCopy.download_success;
  } catch (error) {
    actionFeedback.textContent =
      error instanceof TypeError
        ? readingCopy.network_error
        : error instanceof Error
          ? error.message
          : readingCopy.download_error;
  } finally {
    downloadButton.disabled = false;
    downloadButton.innerHTML =
      `${readingCopy.download_reading} <span aria-hidden="true">↓</span>`;
  }
});

function showScreen(screenNumber) {
  const section = screenNumber < screens.length ? screenNumber + 1 : null;
  if (section !== activeTrackedSection) {
    activeTrackedSection = section;
    trackSection(section);
  }
  screens.forEach((screen) => {
    const active = Number(screen.dataset.screen) === screenNumber;
    screen.hidden = !active;
    screen.classList.toggle("is-active", active);
  });
  stepDots.forEach((dot) => {
    const active = Number(dot.dataset.stepDot) === screenNumber;
    dot.classList.toggle("is-current", active);
    dot.classList.toggle("is-complete", Number(dot.dataset.stepDot) < screenNumber);
    if (active) dot.setAttribute("aria-current", "step");
    else dot.removeAttribute("aria-current");
  });
  window.scrollTo({ top: 0, behavior: "smooth" });
}

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden") {
    trackSection(null);
  } else {
    trackSection(activeTrackedSection);
  }
});
window.addEventListener("pagehide", () => trackSection(null));

document.querySelectorAll(".flow-next, .flow-back").forEach((button) => {
  button.addEventListener("click", () => {
    showScreen(Number(button.dataset.go));
  });
});

function waitingForCardsMessage(count) {
  const message =
    count === 1
      ? readingCopy.selection_waiting_singular
      : readingCopy.selection_waiting_plural;
  return message.replace("{count}", String(count));
}

function resetDraw() {
  reading.cards = [];
  reading.selected.clear();
  reading.currentCard = 0;
  choiceRow.hidden = true;
  choiceRow.replaceChildren();
  document.querySelector("#shuffle-deck").hidden = false;
  shuffleButton.hidden = false;
  revealButton.hidden = true;
  revealButton.disabled = true;
  selectionCount.textContent = waitingForCardsMessage(reading.cardCount);
  document.querySelector("#shuffle-instruction").textContent =
    readingCopy.shuffle_instruction;
  errorMessage.hidden = true;
}

categoryOptions.forEach((option) => {
  option.addEventListener("click", () => {
    if (reading.category !== option.dataset.category) resetDraw();
    reading.category = option.dataset.category;
    categoryOptions.forEach((item) => {
      const selected = item === option;
      item.classList.toggle("is-selected", selected);
      item.setAttribute("aria-pressed", String(selected));
    });
  });
});

spreadOptions.forEach((option) => {
  option.addEventListener("click", () => {
    if (reading.spread !== option.dataset.spread) resetDraw();
    reading.spread = option.dataset.spread;
    reading.cardCount = Number(option.dataset.cardCount);
    reading.spreadLabel = option.querySelector("strong").textContent;
    selectionCount.textContent = waitingForCardsMessage(reading.cardCount);
    spreadOptions.forEach((item) => {
      const selected = item === option;
      item.classList.toggle("is-selected", selected);
      item.setAttribute("aria-pressed", String(selected));
    });
  });
});

document.querySelector("#reading-question").addEventListener("input", resetDraw);

function updateSelection() {
  const count = reading.selected.size;
  const required = reading.cards.length;
  selectionCount.textContent =
    count === required
      ? readingCopy.selection_complete
      : readingCopy.selection_progress
          .replace("{count}", String(count))
          .replace("{required}", String(required));
  revealButton.disabled = count !== required;
}

function renderChoices() {
  choiceRow.replaceChildren(
    ...reading.cards.map((card, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "choice-card";
      button.setAttribute(
        "aria-label",
        readingCopy.choice_aria_label
          .replace("{number}", String(index + 1))
          .replace("{position}", card.position),
      );
      button.setAttribute("aria-pressed", "false");
      const indexLabel = document.createElement("span");
      indexLabel.className = "choice-index";
      indexLabel.textContent = romanNumerals[index];
      const symbol = document.createElement("span");
      symbol.className = "choice-symbol";
      symbol.textContent = "✳";
      const position = document.createElement("span");
      position.className = "choice-position";
      position.textContent = card.position;
      const status = document.createElement("span");
      status.className = "choice-status";
      status.textContent = readingCopy.choice_prompt;
      button.append(indexLabel, symbol, position, status);
      button.addEventListener("click", () => {
        if (reading.selected.has(index)) {
          reading.selected.delete(index);
          button.classList.remove("is-picked");
          button.setAttribute("aria-pressed", "false");
          status.textContent = readingCopy.choice_prompt;
        } else {
          reading.selected.add(index);
          button.classList.add("is-picked");
          button.setAttribute("aria-pressed", "true");
          status.textContent = readingCopy.choice_selected;
        }
        updateSelection();
      });
      return button;
    }),
  );
}

shuffleButton.addEventListener("click", async () => {
  shuffleButton.disabled = true;
  shuffleButton.classList.add("is-loading");
  errorMessage.hidden = true;
  document.querySelector("#shuffle-instruction").textContent =
    readingCopy.shuffle_loading;
  document.querySelector("#shuffle-deck").classList.add("is-shuffling");

  try {
    const response = await authenticatedFetch("/api/reading", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        [apiFields.category]: reading.category,
        [apiFields.spread]: reading.spread,
        [apiFields.question]: document.querySelector("#reading-question").value.trim(),
      }),
    });
    if (response.status === 401) {
      window.location.assign("/login");
      return;
    }
    if (!response.ok) {
      throw new Error(readingCopy.shuffle_error);
    }

    const result = await response.json();
    reading.category = result[apiFields.category];
    reading.categoryFocus = result[apiFields.categoryFocus];
    reading.spread = result[apiFields.spread];
    reading.spreadLabel = result[apiFields.spreadLabel];
    reading.question = result[apiFields.question];
    reading.cards = result[apiFields.cards].map((card) => ({
      position: card[apiFields.position],
      position_label: card[apiFields.positionLabel],
      name: card[apiFields.name],
      keywords: card[apiFields.keywords],
      interpretation: card[apiFields.interpretation],
    }));
    reading.cardCount = reading.cards.length;
    reading.selected.clear();
    renderChoices();
    document.querySelector("#shuffle-deck").hidden = true;
    choiceRow.hidden = false;
    shuffleButton.hidden = true;
    revealButton.hidden = false;
    document.querySelector("#shuffle-instruction").textContent =
      readingCopy.shuffle_choose_cards.replace(
        "{count}",
        String(reading.cards.length),
      );
    selectionCount.textContent = waitingForCardsMessage(reading.cards.length);
    updateSelection();
  } catch (error) {
    errorMessage.textContent =
      error instanceof TypeError
        ? readingCopy.shuffle_network_error
        : error instanceof Error
          ? error.message
          : readingCopy.generic_error;
    errorMessage.hidden = false;
    document.querySelector("#shuffle-instruction").textContent =
      readingCopy.shuffle_ready;
  } finally {
    shuffleButton.disabled = false;
    shuffleButton.classList.remove("is-loading");
    document.querySelector("#shuffle-deck").classList.remove("is-shuffling");
  }
});

function renderCard() {
  const card = reading.cards[reading.currentCard];
  if (!card) return;

  interpretationCard.classList.remove("card-flipping");
  void interpretationCard.offsetWidth;
  interpretationCard.classList.add("card-flipping");
  document.querySelector("#interpretation-index").textContent =
    romanNumerals[reading.currentCard];
  document.querySelector("#interpretation-position").textContent =
    card.position.toUpperCase();
  document.querySelector("#interpretation-name").textContent = card.name;
  document.querySelector("#position-heading").textContent =
    `${card.position} · ${card.position_label}`;
  document.querySelector("#meaning-title").textContent = card.name;
  document.querySelector("#interpretation-text").textContent =
    card.interpretation;
  document.querySelector("#category-focus").textContent =
    reading.categoryFocus;
  document.querySelector("#keyword-list").replaceChildren(
    ...card.keywords.map((keyword) => {
      const tag = document.createElement("span");
      tag.className = "keyword-tag";
      tag.textContent = keyword;
      return tag;
    }),
  );

  readingProgress.replaceChildren(
    ...reading.cards.map((_, index) => {
      const dot = document.createElement("button");
      dot.type = "button";
      dot.className = `progress-dot${index === reading.currentCard ? " is-active" : ""}`;
      dot.setAttribute(
        "aria-label",
        readingCopy.card_progress_aria_label
          .replace("{number}", String(index + 1))
          .replace("{position}", reading.cards[index].position),
      );
      dot.setAttribute("aria-current", index === reading.currentCard ? "step" : "false");
      dot.addEventListener("click", () => {
        reading.currentCard = index;
        renderCard();
      });
      return dot;
    }),
  );

  const atStart = reading.currentCard === 0;
  const atEnd = reading.currentCard === reading.cards.length - 1;
  document.querySelector("#previous-card").disabled = atStart;
  document.querySelector("#next-card").disabled = atEnd;
  document.querySelector("#reading-next").hidden = atEnd;
  document.querySelector("#reading-finish").hidden = !atEnd;
}

revealButton.addEventListener("click", () => {
  if (reading.selected.size !== reading.cards.length) return;
  reading.currentCard = 0;
  const saveButton = document.querySelector("#save-reading");
  saveButton.disabled = false;
  saveButton.innerHTML =
    `${readingCopy.save_reading} <span aria-hidden="true">↗</span>`;
  const selectedCategory = categoryOptions.find(
    (option) => option.dataset.category === reading.category,
  );
  document.querySelector("#reading-category").textContent = selectedCategory
    ? readingCopy.category_prefix.replace(
        "{category}",
        selectedCategory.querySelector("strong").textContent,
      )
    : "";
  const questionDisplay = document.querySelector("#reading-question-display");
  questionDisplay.hidden = !reading.question;
  questionDisplay.textContent = reading.question
    ? readingCopy.question_display.replace("{question}", reading.question)
    : "";
  document.querySelector("#reading-title").textContent = reading.spreadLabel;
  renderCard();
  showScreen(4);
});

function moveCard(direction) {
  const next = reading.currentCard + direction;
  if (next < 0 || next >= reading.cards.length) return;
  reading.currentCard = next;
  renderCard();
}

document.querySelector("#previous-card").addEventListener("click", () => moveCard(-1));
document.querySelector("#next-card").addEventListener("click", () => moveCard(1));
document.querySelector("#reading-next").addEventListener("click", () => moveCard(1));
document.querySelector("#reading-finish").addEventListener("click", () => {
  const summary = document.querySelector("#closing-summary");
  summary.replaceChildren(
    ...reading.cards.map((card) => {
      const item = document.createElement("span");
      item.textContent = `${card.position} · ${card.name}`;
      return item;
    }),
  );
  const spreadLabel = document.createElement("p");
  spreadLabel.className = "closing-spread-label";
  spreadLabel.textContent = reading.spreadLabel;
  summary.prepend(spreadLabel);
  actionFeedback.textContent = "";
  showScreen(5);
});

const interpretationLayout = document.querySelector("#interpretation-layout");
interpretationLayout.addEventListener("pointerdown", (event) => {
  touchStartX = event.clientX;
});
interpretationLayout.addEventListener("pointerup", (event) => {
  if (touchStartX === null) return;
  const delta = event.clientX - touchStartX;
  touchStartX = null;
  if (Math.abs(delta) > 45) moveCard(delta < 0 ? 1 : -1);
});
interpretationLayout.addEventListener("pointercancel", () => {
  touchStartX = null;
});
document.addEventListener("keydown", (event) => {
  if (Number(document.querySelector(".flow-screen.is-active")?.dataset.screen) !== 4) return;
  if (event.key === "ArrowRight") moveCard(1);
  if (event.key === "ArrowLeft") moveCard(-1);
});

document.querySelector("#save-reading").addEventListener("click", () => {
  try {
    const savedReadings = getSavedReadings();
    savedReadings.unshift({
      date: new Date().toISOString(),
      spread: reading.spread,
      spreadLabel: reading.spreadLabel,
      category: reading.category,
      categoryFocus: reading.categoryFocus,
      categoryLabel:
        categoryOptions.find((option) => option.dataset.category === reading.category)
          ?.querySelector("strong")
          .textContent ?? reading.category,
      question: reading.question,
      cards: reading.cards.map((card) => ({
        name: card.name,
        position: card.position,
        keywords: card.keywords,
        interpretation: card.interpretation,
      })),
    });
    localStorage.setItem(diaryKey, JSON.stringify(savedReadings.slice(0, 100)));
    document.querySelector("#save-reading").disabled = true;
    document.querySelector("#save-reading").textContent = readingCopy.saved_button;
    updateDiaryCount();
    actionFeedback.textContent =
      readingCopy.save_success;
  } catch (error) {
    actionFeedback.textContent =
      error instanceof Error
        ? readingCopy.save_error_prefix.replace("{error}", error.message)
        : readingCopy.save_generic_error;
  }
});

document.querySelector("#finish-session").addEventListener("click", () => {
  reading.cards = [];
  resetDraw();
  reading.question = "";
  reading.categoryFocus = "";
  document.querySelector("#reading-question").value = "";
  updateDiaryCount();
  selectionCount.textContent = waitingForCardsMessage(reading.cardCount);
  showScreen(0);
});

const chatToggle = document.querySelector("#tarot-chat-toggle");
const chatDrawer = document.querySelector("#tarot-chat-drawer");
const chatClose = document.querySelector("#tarot-chat-close");
const chatForm = document.querySelector("#tarot-chat-form");
const chatInput = document.querySelector("#tarot-chat-input");
const chatSend = document.querySelector("#tarot-chat-send");
const chatMessages = document.querySelector("#tarot-chat-messages");
const chatPrompts = document.querySelector("#tarot-chat-prompts");
const chatStatus = document.querySelector("#tarot-chat-status");
const chatHistory = [];
let chatBusy = false;

function appendChatMessage(role, content, extraClass = "") {
  const message = document.createElement("article");
  message.className = `chat-message chat-message-${role}${extraClass ? ` ${extraClass}` : ""}`;
  const name = document.createElement("span");
  name.className = "chat-message-name";
  name.textContent = role === "user" ? "TÚ" : "GUÍA DE TAROT";
  const text = document.createElement("p");
  text.textContent = content;
  message.append(name, text);
  chatMessages.append(message);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return message;
}

function setChatOpen(open) {
  chatDrawer.classList.toggle("is-open", open);
  chatToggle.classList.toggle("is-open", open);
  chatToggle.setAttribute("aria-expanded", String(open));
  chatToggle.setAttribute(
    "aria-label",
    open ? "Guía de tarot abierta" : "Abrir guía de tarot",
  );
  chatDrawer.setAttribute("aria-hidden", String(!open));
  chatDrawer.inert = !open;
  if (open) chatInput.focus();
  else chatToggle.focus();
}

chatToggle.addEventListener("click", () => {
  setChatOpen(!chatDrawer.classList.contains("is-open"));
});
chatClose.addEventListener("click", () => setChatOpen(false));
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && chatDrawer.classList.contains("is-open")) {
    setChatOpen(false);
  }
});

async function sendChatMessage(rawMessage) {
  const content = rawMessage.trim();
  if (!content || chatBusy) return;

  chatBusy = true;
  chatStatus.textContent = "";
  chatPrompts.hidden = true;
  appendChatMessage("user", content);
  chatHistory.push({ role: "user", content });
  const pendingMessage = appendChatMessage(
    "assistant",
    "Estoy consultando la guía…",
    "chat-message-pending",
  );
  chatInput.value = "";
  chatInput.style.height = "auto";
  chatInput.disabled = true;
  chatSend.disabled = true;

  try {
    const response = await authenticatedFetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: chatHistory.slice(-12) }),
    });
    const result = await response.json();
    if (!response.ok) {
      throw new Error(
        typeof result.detail === "string"
          ? result.detail
          : "No se pudo enviar tu pregunta. Inténtalo de nuevo.",
      );
    }
    if (typeof result.reply !== "string" || !result.reply.trim()) {
      throw new Error("El chat no devolvió una respuesta válida.");
    }

    pendingMessage.remove();
    chatHistory.push({ role: "assistant", content: result.reply });
    appendChatMessage("assistant", result.reply);
  } catch (error) {
    pendingMessage.remove();
    if (chatHistory[chatHistory.length - 1]?.role === "user") chatHistory.pop();
    chatStatus.textContent =
      error instanceof TypeError
        ? "No pudimos conectar con Fire glass. Comprueba que el servidor siga activo."
        : error instanceof Error
          ? error.message
          : "No se pudo enviar tu pregunta.";
  } finally {
    chatBusy = false;
    chatInput.disabled = false;
    chatSend.disabled = false;
    if (chatDrawer.classList.contains("is-open")) chatInput.focus();
  }
}

chatForm.addEventListener("submit", (event) => {
  event.preventDefault();
  sendChatMessage(chatInput.value);
});
chatInput.addEventListener("input", () => {
  chatInput.style.height = "auto";
  chatInput.style.height = `${Math.min(chatInput.scrollHeight, 120)}px`;
});
chatInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    chatForm.requestSubmit();
  }
});
chatPrompts.querySelectorAll("[data-chat-prompt]").forEach((prompt) => {
  prompt.addEventListener("click", () => {
    sendChatMessage(prompt.dataset.chatPrompt);
  });
});

showScreen(0);
