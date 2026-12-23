/* MELTS events calendar. Used by the app's Events & News page and the public events.html.
   MELTSCalendar.mount(root, events, { addUrl })
   events: [{ title, description, date: "YYYY-MM-DD", time: "HH:MM" or "", location }] */
(() => {
  const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const pad = (n) => String(n).padStart(2, "0");
  const key = (y, m, d) => `${y}-${pad(m + 1)}-${pad(d)}`;
  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  };
  const niceTime = (time) => {
    if (!/^\d{2}:\d{2}$/.test(time || "")) return "";
    const [h, m] = time.split(":").map(Number);
    return `${((h + 11) % 12) + 1}:${pad(m)} ${h < 12 ? "AM" : "PM"}`;
  };
  const niceDate = (iso) => new Date(iso + "T12:00:00").toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric", year: "numeric" });

  function mount(root, events, options = {}) {
    if (!root) return;
    const byDay = new Map();
    (events || []).forEach((event) => {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(event.date || "")) return;
      if (!byDay.has(event.date)) byDay.set(event.date, []);
      byDay.get(event.date).push(event);
    });
    byDay.forEach((list) => list.sort((a, b) => (a.time || "99").localeCompare(b.time || "99")));

    const now = new Date();
    const todayKey = key(now.getFullYear(), now.getMonth(), now.getDate());
    const wanted = new URLSearchParams(window.location.search).get("month") || "";
    let year = now.getFullYear();
    let month = now.getMonth();
    if (/^\d{4}-\d{2}$/.test(wanted)) {
      year = Number(wanted.slice(0, 4));
      month = Math.min(11, Math.max(0, Number(wanted.slice(5, 7)) - 1));
    }
    let selected = "";

    const head = el("div", "cal-head");
    const prev = el("button", "cal-nav", "\u2039");
    prev.type = "button";
    prev.setAttribute("aria-label", "Previous month");
    const next = el("button", "cal-nav", "\u203a");
    next.type = "button";
    next.setAttribute("aria-label", "Next month");
    const title = el("h3", "cal-title");
    title.setAttribute("aria-live", "polite");
    const today = el("button", "cal-today", "Today");
    today.type = "button";
    head.append(prev, title, next, today);

    const grid = el("div", "cal-grid");
    grid.setAttribute("role", "grid");
    const detail = el("div", "cal-detail");
    detail.setAttribute("aria-live", "polite");
    const monthList = el("div", "cal-month-list");
    root.replaceChildren(head, grid, detail, monthList);

    function eventBlock(event, withDate) {
      const item = el("article", event.audience ? "cal-event is-private" : "cal-event");
      item.append(el("strong", "", event.title));
      if (event.audience) item.append(el("span", "event-lock", "\uD83D\uDD12 " + event.audience));
      const when = [withDate ? niceDate(event.date) : "", niceTime(event.time), event.location].filter(Boolean).join(" \u00b7 ");
      if (when) item.append(el("small", "", when));
      if (event.description) item.append(el("p", "", event.description));
      if (options.editBase && event.id) {
        const edit = el("a", "event-edit-btn", "\u270E Edit");
        edit.href = `${options.editBase}${encodeURIComponent(event.id)}/edit`;
        item.append(edit);
      }
      return item;
    }

    function showDay(dayKey) {
      selected = dayKey;
      grid.querySelectorAll(".cal-day").forEach((cell) => cell.setAttribute("aria-pressed", cell.dataset.day === dayKey ? "true" : "false"));
      const list = byDay.get(dayKey) || [];
      detail.replaceChildren();
      const heading = el("h4", "", niceDate(dayKey));
      detail.append(heading);
      if (list.length) list.forEach((event) => detail.append(eventBlock(event, false)));
      else detail.append(el("p", "cal-empty", "No events on this day."));
      if (options.addUrl) {
        const add = el("a", "button button-secondary cal-add", "+ Add an event on this day");
        add.href = `${options.addUrl}?date=${dayKey}`;
        detail.append(add);
      }
    }

    function render() {
      title.textContent = `${MONTHS[month]} ${year}`;
      grid.replaceChildren();
      const headRow = el("div", "cal-row cal-weekdays");
      headRow.setAttribute("role", "row");
      DAYS.forEach((day) => {
        const cell = el("div", "cal-weekday", day);
        cell.setAttribute("role", "columnheader");
        headRow.append(cell);
      });
      grid.append(headRow);
      const first = new Date(year, month, 1).getDay();
      const days = new Date(year, month + 1, 0).getDate();
      let row;
      for (let i = 0; i < first + days; i += 1) {
        if (i % 7 === 0) {
          row = el("div", "cal-row");
          row.setAttribute("role", "row");
          grid.append(row);
        }
        if (i < first) {
          const blank = el("div", "cal-blank");
          blank.setAttribute("role", "gridcell");
          row.append(blank);
          continue;
        }
        const day = i - first + 1;
        const dayKey = key(year, month, day);
        const list = byDay.get(dayKey) || [];
        const cell = el("button", "cal-day");
        cell.type = "button";
        cell.dataset.day = dayKey;
        cell.setAttribute("role", "gridcell");
        cell.setAttribute("aria-pressed", dayKey === selected ? "true" : "false");
        cell.setAttribute("aria-label", `${MONTHS[month]} ${day}${list.length ? `, ${list.length} event${list.length === 1 ? "" : "s"}` : ""}`);
        if (dayKey === todayKey) cell.classList.add("is-today");
        if (list.length) cell.classList.add("has-events");
        cell.append(el("span", "cal-num", String(day)));
        list.slice(0, 2).forEach((event) => cell.append(el("span", event.audience ? "cal-chip is-private" : "cal-chip", `${event.audience ? "\uD83D\uDD12 " : ""}${niceTime(event.time) ? niceTime(event.time) + " " : ""}${event.title}`)));
        if (list.length > 2) cell.append(el("span", "cal-more", `+${list.length - 2} more`));
        cell.addEventListener("click", () => showDay(dayKey));
        row.append(cell);
      }
      const remaining = (7 - ((first + days) % 7)) % 7;
      for (let i = 0; i < remaining; i += 1) {
        const blank = el("div", "cal-blank");
        blank.setAttribute("role", "gridcell");
        row.append(blank);
      }

      // A plain list of this month's events (easy to read on phones and screen readers).
      monthList.replaceChildren();
      const prefix = `${year}-${pad(month + 1)}-`;
      const inMonth = [...byDay.entries()].filter(([dayKey]) => dayKey.startsWith(prefix)).sort(([a], [b]) => a.localeCompare(b));
      monthList.append(el("h4", "", `Events in ${MONTHS[month]}`));
      if (!inMonth.length) monthList.append(el("p", "cal-empty", "No events this month yet."));
      inMonth.forEach(([, list]) => list.forEach((event) => monthList.append(eventBlock(event, true))));
      detail.replaceChildren();
      if (selected.startsWith(prefix)) showDay(selected);
    }

    prev.addEventListener("click", () => { month -= 1; if (month < 0) { month = 11; year -= 1; } render(); });
    next.addEventListener("click", () => { month += 1; if (month > 11) { month = 0; year += 1; } render(); });
    today.addEventListener("click", () => { year = now.getFullYear(); month = now.getMonth(); render(); showDay(todayKey); });
    render();
  }

  window.MELTSCalendar = { mount };
})();
