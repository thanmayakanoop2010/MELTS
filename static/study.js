/* MELTS Study: tabs, copy-code button and the practice session. */
(() => {
  // Tabs (Careers / SAT on the Study page, and the class page sections).
  document.querySelectorAll("[role=tablist]").forEach((list) => {
    const tabs = [...list.querySelectorAll("[data-study-tab]")];
    const show = (tab) => {
      tabs.forEach((other) => {
        const on = other === tab;
        other.setAttribute("aria-selected", on ? "true" : "false");
        other.tabIndex = on ? 0 : -1;
        const panel = document.getElementById(other.dataset.studyTab);
        if (panel) panel.hidden = !on;
      });
    };
    tabs.forEach((tab, index) => {
      tab.tabIndex = tab.getAttribute("aria-selected") === "true" ? 0 : -1;
      tab.addEventListener("click", () => show(tab));
      tab.addEventListener("keydown", (event) => {
        const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
        if (!step) return;
        const next = tabs[(index + step + tabs.length) % tabs.length];
        next.focus();
        show(next);
      });
    });
  });

  document.querySelectorAll("[data-copy]").forEach((button) => {
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(button.dataset.copy);
        button.textContent = "Copied!";
      } catch (error) {
        button.textContent = button.dataset.copy;
      }
      setTimeout(() => { button.textContent = "Copy"; }, 1800);
    });
  });

  const dataTag = document.getElementById("practice-data");
  const card = document.getElementById("practice-card");
  if (!dataTag || !card) return;

  const all = JSON.parse(dataTag.textContent || "[]");
  const $ = (id) => document.getElementById(id);
  const shuffle = (items) => {
    const copy = items.slice();
    for (let i = copy.length - 1; i > 0; i -= 1) {
      const j = Math.floor(Math.random() * (i + 1));
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    return copy;
  };

  async function postJSON(url, body) {
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body || {}),
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(payload.error || "That didn't work. Please try again.");
    return payload;
  }

  let order = [];
  let index = 0;
  let right = 0;
  let busy = false;

  function start() {
    order = shuffle(all);
    index = 0;
    right = 0;
    $("practice-done").hidden = true;
    card.hidden = false;
    render();
  }

  function render() {
    const question = order[index];
    $("practice-count").textContent = `Question ${index + 1} of ${order.length}`;
    $("practice-progress").style.width = `${(index / order.length) * 100}%`;
    const tag = $("q-subject");
    tag.textContent = question.subject;
    tag.style.setProperty("--deck", question.color);
    $("q-topic").textContent = question.topic || "";
    const save = $("q-save");
    save.setAttribute("aria-pressed", question.saved ? "true" : "false");
    save.innerHTML = question.saved ? "&#128278; Saved" : "&#128278; Save";

    const prompt = $("q-prompt");
    prompt.replaceChildren();
    question.prompt.split(/\n\n+/).forEach((part) => {
      const p = document.createElement("p");
      p.textContent = part;
      prompt.append(p);
    });

    const answers = $("q-answers");
    answers.replaceChildren();
    question.choices.forEach((choice, choiceIndex) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "study-answer";
      const letter = document.createElement("span");
      letter.className = "study-letter";
      letter.textContent = "ABCD"[choiceIndex] || String(choiceIndex + 1);
      const label = document.createElement("span");
      label.textContent = choice;
      button.append(letter, label);
      button.addEventListener("click", () => answer(choiceIndex));
      answers.append(button);
    });
    $("q-feedback").hidden = true;
    $("q-next").hidden = true;
    answers.querySelector("button")?.focus({ preventScroll: true });
  }

  async function answer(choiceIndex) {
    if (busy) return;
    busy = true;
    const question = order[index];
    const buttons = [...$("q-answers").querySelectorAll("button")];
    buttons.forEach((button) => { button.disabled = true; });
    const feedback = $("q-feedback");
    try {
      const result = await postJSON("/study/answer", { question_id: question.id, choice: choiceIndex });
      if (result.correct) right += 1;
      buttons[result.answer]?.classList.add("is-right");
      if (!result.correct) buttons[choiceIndex]?.classList.add("is-wrong");
      feedback.className = `study-feedback ${result.correct ? "is-right" : "is-wrong"}`;
      feedback.replaceChildren();
      const head = document.createElement("strong");
      head.textContent = result.correct ? "Correct! " : `Not quite. The answer is ${"ABCD"[result.answer]}. `;
      feedback.append(head);
      if (result.explanation) feedback.append(document.createTextNode(result.explanation));
      feedback.hidden = false;
      const next = $("q-next");
      next.textContent = index + 1 < order.length ? "Next question \u2192" : "See my score";
      next.hidden = false;
      next.focus({ preventScroll: true });
    } catch (error) {
      buttons.forEach((button) => { button.disabled = false; });
      feedback.className = "study-feedback is-wrong";
      feedback.textContent = error.message;
      feedback.hidden = false;
    } finally {
      busy = false;
    }
  }

  $("q-next").addEventListener("click", () => {
    index += 1;
    if (index < order.length) { render(); return; }
    card.hidden = true;
    $("practice-progress").style.width = "100%";
    $("practice-count").textContent = "All done";
    $("done-score").textContent = `You got ${right} of ${order.length} right (${Math.round((right / order.length) * 100)}%).`;
    $("practice-done").hidden = false;
    $("done-again").focus();
  });
  $("done-again").addEventListener("click", start);

  $("q-save").addEventListener("click", async () => {
    const question = order[index];
    try {
      const result = await postJSON(`/study/save/${question.id}`);
      question.saved = result.saved;
      const save = $("q-save");
      save.setAttribute("aria-pressed", result.saved ? "true" : "false");
      save.innerHTML = result.saved ? "&#128278; Saved" : "&#128278; Save";
    } catch (error) {
      window.alert(error.message);
    }
  });

  start();
})();
