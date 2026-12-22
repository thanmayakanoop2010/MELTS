// MELTS team chat: group rooms and direct messages, refreshed every few seconds.
(() => {
  const dataTag = document.getElementById("chat-data");
  if (!dataTag) return;
  const data = JSON.parse(dataTag.textContent);
  const people = new Map(data.people.map((person) => [person.id, person]));
  const me = people.get(data.me);
  const $ = (id) => document.getElementById(id);
  const app = $("chat-app");
  const feed = $("chat-feed");
  const form = $("chat-form");
  const input = $("chat-input");
  const errorBox = $("chat-error");
  const COLORS = { coral: "#f2786b", mint: "#3fb68b", sky: "#4f9cf0", sunshine: "#e0a526", lilac: "#a57ff0" };
  const ROOM_COLORS = { everyone: "#8b6cf0", leadership: "#e5487a", outreach: "#f08a3c", medicine: "#4f9cf0", engineering: "#e5487a", law: "#c8901c", technology: "#a57ff0", science: "#4aab3c" };

  let current = null; // { type: "room" | "dm", id }
  let lastId = 0;
  let lastSender = null;
  let lastTime = 0;
  let timer = null;
  let loading = false;

  const make = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  };

  const initials = (name) => name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0].toUpperCase()).join("") || "?";

  function avatar(person, size = "") {
    const box = make("span", `chat-avatar ${size}`.trim());
    if (person && person.photo) {
      const img = make("img");
      img.src = person.photo;
      img.alt = "";
      img.loading = "lazy";
      box.append(img);
    } else {
      box.textContent = initials(person ? person.name : "?");
      box.style.background = COLORS[person && person.color] || COLORS.lilac;
    }
    return box;
  }

  function roomIcon(room, size = "") {
    const box = make("span", `chat-avatar chat-room-icon ${size}`.trim(), room.id === "everyone" ? "M" : room.id === "leadership" ? "★" : room.id === "outreach" ? "📣" : room.name[0]);
    box.style.background = ROOM_COLORS[room.id] || (room.custom ? "#2f9e8f" : "#8b6cf0");
    return box;
  }

  // ----- Sidebar -----
  function sidebarItem(key, icon, title, subtitle, onOpen) {
    const li = make("li");
    const button = make("button", "chat-item");
    button.type = "button";
    button.dataset.key = key;
    button.dataset.search = `${title} ${subtitle}`.toLowerCase();
    const copy = make("span", "chat-item-copy");
    copy.append(make("strong", "", title), make("small", "", subtitle));
    button.append(icon, copy);
    button.addEventListener("click", onOpen);
    li.append(button);
    return li;
  }

  data.rooms.forEach((room) => {
    $("chat-rooms").append(sidebarItem(`room:${room.id}`, roomIcon(room), room.name, `${room.members.length} member${room.members.length === 1 ? "" : "s"}`, () => open({ type: "room", id: room.id })));
  });
  data.people.filter((person) => person.id !== data.me).forEach((person) => {
    const subtitle = person.role;
    $("chat-people").append(sidebarItem(`dm:${person.id}`, avatar(person), person.name, subtitle, () => open({ type: "dm", id: person.id })));
  });
  if (!$("chat-people").children.length) {
    $("chat-people").append(make("li", "chat-empty-search", "Other team members will show up here once they're approved."));
  }
  if (me) {
    const copy = make("span", "chat-item-copy");
    copy.append(make("strong", "", me.name), make("small", "", me.role));
    $("chat-me").append(avatar(me), copy);
  }

  $("chat-search").addEventListener("input", (event) => {
    const query = event.target.value.trim().toLowerCase();
    let shown = 0;
    document.querySelectorAll(".chat-item").forEach((item) => {
      const match = !query || item.dataset.search.includes(query);
      item.parentElement.hidden = !match;
      if (match) shown += 1;
    });
    $("chat-no-match").hidden = shown > 0;
  });

  $("chat-back").addEventListener("click", () => app.classList.remove("is-reading"));

  // ----- Conversation -----
  function open(target) {
    const room = target.type === "room" ? data.rooms.find((r) => r.id === target.id) : null;
    const person = target.type === "dm" ? people.get(target.id) : null;
    if (!room && !person) return open({ type: "room", id: data.rooms[0].id });
    current = target;
    lastId = 0;
    lastSender = null;
    lastTime = 0;
    feed.replaceChildren();
    errorBox.hidden = true;
    app.classList.add("is-reading");
    document.querySelectorAll(".chat-item").forEach((item) => {
      const active = item.dataset.key === `${target.type}:${target.id}`;
      item.classList.toggle("is-active", active);
      if (active) item.setAttribute("aria-current", "true"); else item.removeAttribute("aria-current");
    });

    const icon = $("chat-header-icon");
    icon.replaceWith(Object.assign(room ? roomIcon(room, "small") : avatar(person, "small"), { id: "chat-header-icon" }));
    $("chat-title").textContent = room ? room.name : person.name;
    $("chat-topic").textContent = room ? room.topic : (person.role);
    input.placeholder = `Message ${room ? room.name : person.name}`;

    const intro = make("div", "chat-intro");
    intro.append(room ? roomIcon(room, "large") : avatar(person, "large"));
    intro.append(make("h2", "", room ? `Welcome to ${room.name}!` : person.name));
    intro.append(make("p", "", room ? `This is the start of the ${room.name} chat. ${room.topic}.` : `This is the start of your private conversation with ${person.name}.`));
    feed.append(intro);

    renderMembers(room, person);

    const url = new URL(window.location.href);
    url.search = target.type === "room" ? `?room=${target.id}` : `?member=${target.id}`;
    history.replaceState(null, "", url);
    refresh(true);
    input.focus({ preventScroll: true });
  }

  function memberRow(member, button) {
    const li = make("li", "chat-member");
    const copy = make("span", "chat-item-copy");
    copy.append(make("strong", "", member.id === data.me ? `${member.name} (you)` : member.name), make("small", "", member.role));
    li.append(avatar(member), copy);
    if (button) li.append(button);
    return li;
  }

  function manageButton(room, member, action) {
    const button = make("button", `chat-manage chat-manage-${action}`, action === "remove" ? "Remove" : "Add back");
    button.type = "button";
    button.setAttribute("aria-label", `${action === "remove" ? "Remove" : "Add back"} ${member.name} ${action === "remove" ? "from" : "to"} ${room.name}`);
    button.addEventListener("click", async () => {
      if (action === "remove" && !window.confirm(`Remove ${member.name} from ${room.name}? They won't see this group anymore.`)) return;
      button.disabled = true;
      try {
        const response = await fetch(`/chat/room/${encodeURIComponent(room.id)}/members/${member.id}`, {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ action }),
        });
        if (!response.ok) throw new Error();
        room.removed = room.removed || [];
        if (action === "remove") {
          room.members = room.members.filter((id) => id !== member.id);
          if (!room.custom) room.removed.push(member.id);
        } else {
          room.removed = room.removed.filter((id) => id !== member.id);
          room.members.push(member.id);
        }
        const count = document.querySelector(`.chat-item[data-key="room:${room.id}"] small`);
        if (count) count.textContent = `${room.members.length} member${room.members.length === 1 ? "" : "s"}`;
        renderMembers(room, null);
      } catch (error) {
        button.disabled = false;
        window.alert("That didn't work. Please try again.");
      }
    });
    return button;
  }

  function renderMembers(room, person) {
    const memberIds = room ? room.members : [data.me, person.id];
    $("chat-members-title").textContent = `${room ? "Members" : "In this chat"} — ${memberIds.length}`;
    const list = $("chat-members");
    list.replaceChildren();
    memberIds.map((id) => people.get(id)).filter(Boolean).forEach((member) => {
      const canRemove = room && room.canManage && member.id !== data.me && member.role !== "MELTS Officer" && !(room.custom && member.id === room.owner);
      list.append(memberRow(member, canRemove ? manageButton(room, member, "remove") : null));
    });
    if (room && room.custom) list.append(groupActions(room));
    if (room && data.canManage && room.removed && room.removed.length) {
      list.append(make("li", "chat-section-title chat-removed-title", `Removed — ${room.removed.length}`));
      room.removed.map((id) => people.get(id)).filter(Boolean).forEach((member) => {
        const row = memberRow(member, manageButton(room, member, "add"));
        row.classList.add("is-removed");
        list.append(row);
      });
    }
  }

  // ----- Group chats people make -----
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

  function groupActions(room) {
    const li = make("li", "chat-group-actions");
    const iAmIn = room.members.includes(data.me);
    if (room.canManage) {
      const add = make("button", "chat-group-action", "+ Add people");
      add.type = "button";
      add.addEventListener("click", () => openGroupDialog(room));
      li.append(add);
    }
    if (iAmIn) {
      const leave = make("button", "chat-group-action", "Leave group");
      leave.type = "button";
      leave.addEventListener("click", async () => {
        if (!window.confirm(`Leave ${room.name}?`)) return;
        try { await postJSON(`/chat/groups/${room.id}/leave`); window.location.href = "/chat"; }
        catch (error) { window.alert(error.message); }
      });
      li.append(leave);
    }
    if (room.canManage) {
      const remove = make("button", "chat-group-action is-danger", "Delete group");
      remove.type = "button";
      remove.addEventListener("click", async () => {
        if (!window.confirm(`Delete ${room.name} and all its messages for everyone?`)) return;
        try { await postJSON(`/chat/groups/${room.id}/delete`); window.location.href = "/chat"; }
        catch (error) { window.alert(error.message); }
      });
      li.append(remove);
    }
    return li;
  }

  const dialog = $("chat-group-dialog");
  let dialogRoom = null; // null = create a new group, otherwise add people to it

  function openGroupDialog(room) {
    dialogRoom = room || null;
    $("chat-group-dialog-title").textContent = room ? `Add people to ${room.name}` : "Create a group chat";
    $("chat-group-name-wrap").hidden = Boolean(room);
    $("chat-group-submit").textContent = room ? "Add" : "Create group";
    $("chat-group-name").value = "";
    $("chat-group-search").value = "";
    $("chat-group-error").hidden = true;
    const list = $("chat-group-people");
    list.replaceChildren();
    data.people
      .filter((person) => person.id !== data.me && !(room && room.members.includes(person.id)))
      .forEach((person) => {
        const li = make("li");
        const label = make("label", "chat-pick");
        const box = document.createElement("input");
        box.type = "checkbox";
        box.value = person.id;
        const copy = make("span", "chat-item-copy");
        copy.append(make("strong", "", person.name), make("small", "", person.role));
        label.append(box, avatar(person, "small"), copy);
        li.dataset.search = person.name.toLowerCase();
        li.append(label);
        list.append(li);
      });
    if (!list.children.length) list.append(make("li", "chat-empty-search", "Everyone is already here."));
    dialog.showModal();
    (room ? $("chat-group-search") : $("chat-group-name")).focus();
  }

  $("chat-new-group").addEventListener("click", () => openGroupDialog(null));
  $("chat-group-cancel").addEventListener("click", () => dialog.close());
  $("chat-group-search").addEventListener("input", (event) => {
    const query = event.target.value.trim().toLowerCase();
    $("chat-group-people").querySelectorAll("li[data-search]").forEach((li) => { li.hidden = query && !li.dataset.search.includes(query); });
  });
  $("chat-group-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const picked = [...$("chat-group-people").querySelectorAll("input:checked")].map((box) => Number(box.value));
    const error = $("chat-group-error");
    error.hidden = true;
    try {
      if (dialogRoom) {
        if (!picked.length) throw new Error("Pick at least one person to add.");
        await postJSON(`/chat/groups/${dialogRoom.id}/members`, { members: picked });
        window.location.href = `/chat?room=${dialogRoom.id}`;
      } else {
        const payload = await postJSON("/chat/groups", { name: $("chat-group-name").value, members: picked });
        window.location.href = `/chat?room=${payload.room}`;
      }
    } catch (problem) {
      error.textContent = problem.message;
      error.hidden = false;
    }
  });

  $("chat-members-toggle").addEventListener("click", () => {
    const open = app.classList.toggle("show-members");
    $("chat-members-toggle").setAttribute("aria-expanded", String(open));
  });

  const endpoint = () => (current.type === "room" ? `/chat/room/${encodeURIComponent(current.id)}/messages` : `/chat/${current.id}/messages`);

  function formatTime(date) {
    const today = new Date();
    const time = date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    if (date.toDateString() === today.toDateString()) return `Today at ${time}`;
    const yesterday = new Date(today);
    yesterday.setDate(today.getDate() - 1);
    if (date.toDateString() === yesterday.toDateString()) return `Yesterday at ${time}`;
    return `${date.toLocaleDateString([], { month: "short", day: "numeric" })} at ${time}`;
  }

  function addMessage(message) {
    if (message.id <= lastId) return;
    lastId = message.id;
    const date = new Date(message.created_at);
    const grouped = lastSender === message.sender_id && date - lastTime < 5 * 60 * 1000;
    lastSender = message.sender_id;
    lastTime = date;
    const sender = people.get(message.sender_id) || { name: message.sender, color: "lilac" };
    const row = make("article", grouped ? "chat-message is-grouped" : "chat-message");
    if (!grouped) {
      row.append(avatar(sender));
      const head = make("div", "chat-message-head");
      head.append(make("strong", "", sender.name));
      const time = make("time", "", formatTime(date));
      time.dateTime = message.created_at;
      head.append(time);
      const body = make("div", "chat-message-body");
      body.append(head, make("p", "", message.message));
      row.append(body);
    } else {
      const gutter = make("time", "chat-gutter-time", date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }));
      gutter.dateTime = message.created_at;
      const body = make("div", "chat-message-body");
      body.append(make("p", "", message.message));
      row.append(gutter, body);
    }
    feed.append(row);
  }

  async function refresh(first = false) {
    if (!current || loading) return;
    loading = true;
    const target = current;
    try {
      const response = await fetch(`${endpoint()}?after=${lastId}`, { headers: { Accept: "application/json" }, credentials: "same-origin" });
      if (response.status === 401 || response.redirected) { window.location.href = "/login?next=/chat"; return; }
      if (!response.ok) throw new Error();
      const payload = await response.json();
      if (target !== current) return;
      const nearBottom = feed.scrollHeight - feed.scrollTop - feed.clientHeight < 120;
      payload.messages.forEach(addMessage);
      if (first || nearBottom) feed.scrollTop = feed.scrollHeight;
    } catch (error) {
      // Try again on the next tick.
    } finally {
      loading = false;
    }
    clearTimeout(timer);
    timer = setTimeout(() => refresh(), document.hidden ? 15000 : 4000);
  }

  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });

  input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 160)}px`;
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      form.requestSubmit();
    }
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text || !current) return;
    input.disabled = true;
    errorBox.hidden = true;
    try {
      const response = await fetch(endpoint(), {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ message: text }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.error || "Your message didn't send. Try again.");
      input.value = "";
      input.style.height = "auto";
      await refresh();
      feed.scrollTop = feed.scrollHeight;
    } catch (error) {
      errorBox.textContent = error.message || "Your message didn't send. Try again.";
      errorBox.hidden = false;
    } finally {
      input.disabled = false;
      input.focus();
    }
  });

  const start = data.start || {};
  const linked = /[?&](member|room)=/.test(window.location.search);
  if (start.dm && people.has(start.dm)) open({ type: "dm", id: start.dm });
  else open({ type: "room", id: data.rooms.some((r) => r.id === start.room) ? start.room : data.rooms[0].id });
  // On phones, begin on the conversation list unless a chat was linked directly.
  if (!linked) app.classList.remove("is-reading");
})();
