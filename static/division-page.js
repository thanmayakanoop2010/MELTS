const divisionData = {
  medicine: {
    name: "Medicine",
    headline: "Health starts with understanding people.",
    summary: "MELTS Medicine helps students explore care, problem solving, health systems, and the human story behind science."
  },
  engineering: {
    name: "Engineering",
    headline: "Build smarter solutions for the real world.",
    summary: "MELTS Engineering encourages students to design, test, iterate, and innovate through hands-on learning."
  },
  law: {
    name: "Law",
    headline: "Equity, rights, and civic leadership matter.",
    summary: "MELTS Law introduces students to ethics, justice, policy, and how legal systems shape community life."
  },
  technology: {
    name: "Technology",
    headline: "Explore the tools shaping tomorrow.",
    summary: "MELTS Technology blends coding, digital literacy, AI, and creativity to help students think critically in a digital world."
  },
  science: {
    name: "Science",
    headline: "Ask bold questions and test ideas.",
    summary: "MELTS Science supports discovery, experimentation, and exploration with a focus on evidence and curiosity."
  }
};

const divisionLook = {
  medicine: { color: "#4f9cf0", icon: "\u{1FA7A}" },
  engineering: { color: "#e5487a", icon: "\u2699\uFE0F" },
  law: { color: "#c8901c", icon: "\u2696\uFE0F" },
  technology: { color: "#a57ff0", icon: "\u{1F4BB}" },
  science: { color: "#4aab3c", icon: "\u{1F52C}" }
};

const BLS_BASE = "https://www.bls.gov/ooh/";
const payFormat = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

// Turn the compact rows in melts-careers.js into career objects.
function careersFor(slug) {
  const rows = (window.MELTS_CAREERS && window.MELTS_CAREERS[slug]) || [];
  const education = window.MELTS_EDUCATION || {};
  return rows.map(([title, path, description, eduCode, pay, time]) => ({
    title,
    url: BLS_BASE + path,
    description,
    education: (education[eduCode] || {}).label || "",
    time: time || (education[eduCode] || {}).time || "",
    pay: typeof pay === "number" ? payFormat.format(pay) + " a year" : ""
  })).sort((x, y) => x.title.localeCompare(y.title));
}

function careerId(slug, career) {
  return slug + ":" + career.title;
}

function createTextElement(tagName, className, text) {
  const element = document.createElement(tagName);
  if (className) element.className = className;
  element.textContent = text;
  return element;
}

function createCareerCard(career, slug) {
  const look = divisionLook[slug];
  const id = careerId(slug, career);
  const card = document.createElement("article");
  card.className = "career-tile";
  card.style.setProperty("--div-color", look.color);
  card.dataset.careerId = id;

  const top = document.createElement("div");
  top.className = "career-tile-top";
  top.appendChild(createTextElement("span", "career-tile-badge", look.icon + " " + divisionData[slug].name));
  const heart = document.createElement("button");
  heart.type = "button";
  heart.className = "heart-button";
  heart.dataset.careerId = id;
  heart.dataset.careerTitle = career.title;
  heart.innerHTML = "<span aria-hidden=\"true\"></span>";
  top.appendChild(heart);
  card.appendChild(top);

  card.appendChild(createTextElement("h3", "", career.title));
  card.appendChild(createTextElement("p", "career-tile-desc", career.description));

  const stats = document.createElement("div");
  stats.className = "career-tile-stats";
  [
    ["\u23F3", "Time to get there", career.time],
    ["\u{1F393}", "Education needed", career.education],
    ["\u{1F4B0}", "Median pay (U.S.)", career.pay]
  ].forEach(([icon, label, value]) => {
    if (!value) return;
    const stat = document.createElement("div");
    stat.className = "career-stat";
    stat.appendChild(createTextElement("span", "career-stat-icon", icon));
    const text = document.createElement("div");
    text.appendChild(createTextElement("span", "career-stat-label", label));
    text.appendChild(createTextElement("span", "career-stat-value", value));
    stat.appendChild(text);
    stats.appendChild(stat);
  });
  card.appendChild(stats);

  const more = createTextElement("a", "career-tile-link", "Learn more on BLS \u2197");
  more.href = career.url;
  more.target = "_blank";
  more.rel = "noopener";
  more.setAttribute("aria-label", "Learn more about " + career.title + " on the Bureau of Labor Statistics website (opens in a new tab)");
  card.appendChild(more);
  return card;
}

function findCareer(id) {
  const cut = id.indexOf(":");
  const slug = id.slice(0, cut);
  const title = id.slice(cut + 1);
  if (!divisionData[slug]) return null;
  const career = careersFor(slug).find((item) => item.title === title);
  return career ? { slug, career } : null;
}

function refreshHearts() {
  document.querySelectorAll(".heart-button").forEach((button) => {
    const saved = window.MeltsAccount.isFavorite(button.dataset.careerId);
    const title = button.dataset.careerTitle;
    button.setAttribute("aria-pressed", saved ? "true" : "false");
    button.setAttribute("aria-label", saved
      ? "Remove " + title + " from My List"
      : "Save " + title + " to My List" + (window.MeltsAccount.isLoggedIn() ? "" : " (log in first)"));
    button.firstChild.textContent = saved ? "\u2665" : "\u2661";
  });
}

function renderMyList() {
  const holder = document.getElementById("my-list-cards");
  holder.replaceChildren();
  const loggedIn = window.MeltsAccount.isLoggedIn();
  document.getElementById("my-list-login").hidden = loggedIn;
  if (!loggedIn) {
    document.getElementById("my-list-empty").hidden = true;
    document.getElementById("my-list-total").textContent = "";
    return;
  }
  const found = window.MeltsAccount.getFavorites().map(findCareer).filter(Boolean);
  found.forEach(({ slug, career }) => holder.appendChild(createCareerCard(career, slug)));
  document.getElementById("my-list-empty").hidden = found.length > 0;
  document.getElementById("my-list-total").textContent = found.length
    ? "You saved " + found.length + (found.length === 1 ? " career." : " careers.")
    : "";
  refreshHearts();
}

// Save or unsave through the account. Logged-out visitors get the login pop-up instead.
async function toggleSaved(heart, after) {
  if (heart.dataset.busy) return;
  heart.dataset.busy = "1";
  try {
    const promise = window.MeltsAccount.toggleFavorite(heart.dataset.careerId);
    refreshHearts();
    heart.classList.remove("pop");
    void heart.offsetWidth;
    heart.classList.add("pop");
    await promise;
  } catch (error) {
    if (error.message === "request-failed") window.alert("Sorry, that didn’t save. Please try again.");
  } finally {
    delete heart.dataset.busy;
    refreshHearts();
    if (after) after();
  }
}

function showTab(name, moveFocus) {
  document.querySelectorAll(".division-tabs [role=tab]").forEach((tab) => {
    const active = tab.dataset.tab === name;
    tab.setAttribute("aria-selected", active ? "true" : "false");
    tab.tabIndex = active ? 0 : -1;
    if (active && moveFocus) tab.focus();
  });
  document.querySelectorAll(".division-panel").forEach((panel) => {
    panel.hidden = panel.id !== "panel-" + name;
  });
  history.replaceState(null, "", "#" + name);
}

const page = document.getElementById("division-content");
const requestedSlug = (page && page.dataset.slug) || new URLSearchParams(window.location.search).get("slug");
const normalizedSlug = requestedSlug ? requestedSlug.toLowerCase() : "";
const division = Object.prototype.hasOwnProperty.call(divisionData, normalizedSlug)
  ? divisionData[normalizedSlug]
  : null;
const myListPage = document.getElementById("my-list-page");
const notFound = document.getElementById("division-not-found");

if (division) {
  const look = divisionLook[normalizedSlug];
  document.title = "MELTS " + division.name + " | Careers, Presentations & Activities";
  // One HTML file serves all five divisions, so give search engines each division's own address.
  const seoUrl = "https://themeltsprogram.com/division.html?slug=" + normalizedSlug;
  const seoDescription = "Explore MELTS " + division.name + ": careers with pay and education info, presentations, hands-on activities, photos and videos.";
  const setAttr = (id, attr, value) => { const node = document.getElementById(id); if (node) node.setAttribute(attr, value); };
  setAttr("seo-canonical", "href", seoUrl);
  setAttr("seo-og-url", "content", seoUrl);
  setAttr("seo-og-title", "content", document.title);
  setAttr("seo-og-description", "content", seoDescription);
  if (document.getElementById("seo-canonical")) {
    const description = document.querySelector('meta[name="description"]');
    if (description) description.setAttribute("content", seoDescription);
  }
  page.style.setProperty("--div-color", look.color);
  document.getElementById("division-icon").textContent = look.icon;
  // The Flask app fills these from the database; the static copy fills them here.
  const fill = (elementId, value) => {
    const element = document.getElementById(elementId);
    if (element && !element.textContent.trim()) element.textContent = value;
  };
  fill("division-name", division.name);
  fill("division-headline", division.headline);
  fill("division-summary", division.summary);
  const grid = document.getElementById("career-cards");
  const careers = careersFor(normalizedSlug);
  const cards = careers.map((career) => {
    const card = createCareerCard(career, normalizedSlug);
    card.dataset.search = (career.title + " " + career.description).toLowerCase();
    grid.appendChild(card);
    return card;
  });
  const search = document.getElementById("career-search");
  const countLine = document.getElementById("career-count");
  const noMatch = document.getElementById("career-no-match");
  const updateCount = () => {
    const words = search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    cards.forEach((card) => {
      const match = words.every((word) => card.dataset.search.includes(word));
      card.hidden = !match;
      if (match) shown += 1;
    });
    countLine.textContent = words.length
      ? "Showing " + shown + " of " + careers.length + " careers"
      : careers.length + " " + division.name + " careers";
    noMatch.hidden = shown > 0;
  };
  search.addEventListener("input", updateCount);
  updateCount();

  page.addEventListener("click", (event) => {
    const heart = event.target.closest(".heart-button");
    if (heart) {
      toggleSaved(heart);
      return;
    }
    const tab = event.target.closest(".division-tabs [role=tab]");
    if (tab) showTab(tab.dataset.tab, false);
  });

  const tabs = Array.from(document.querySelectorAll(".division-tabs [role=tab]"));
  document.querySelector(".division-tabs").addEventListener("keydown", (event) => {
    const at = tabs.indexOf(document.activeElement);
    if (at === -1) return;
    let next = null;
    if (event.key === "ArrowRight") next = (at + 1) % tabs.length;
    if (event.key === "ArrowLeft") next = (at - 1 + tabs.length) % tabs.length;
    if (event.key === "Home") next = 0;
    if (event.key === "End") next = tabs.length - 1;
    if (next !== null) { event.preventDefault(); showTab(tabs[next].dataset.tab, true); }
  });

  const startTab = window.location.hash.slice(1);
  showTab(tabs.some((tab) => tab.dataset.tab === startTab) ? startTab : "careers", false);
  refreshHearts();
  page.hidden = false;
} else if (myListPage) {
  renderMyList();
  myListPage.addEventListener("click", (event) => {
    const heart = event.target.closest(".heart-button");
    if (heart) toggleSaved(heart, renderMyList);
  });
} else if (notFound) {
  notFound.hidden = false;
}
