/*
  Live content for the GitHub Pages copy of MELTS.
  Officers edit the monthly theme, impact numbers, workshops, slideshows, activities and photos
  on the full MELTS app; this script reads them from its public /api/site-info feed and fills
  in the matching parts of this page. If the app is asleep or unreachable, the page simply
  keeps what it already shows.
*/
(function () {
  const appUrl = (window.MELTS_APP_URL || "").replace(/\/$/, "");
  if (!appUrl) return;
  const CACHE_KEY = "melts-site-info";

  const make = (tag, className, text) => {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text) element.textContent = text;
    return element;
  };
  const safeUrl = (url) => (/^https?:\/\//.test(url || "") ? url : "");

  function fillTheme(info) {
    const value = document.querySelector(".monthly-theme-value");
    if (value && info.monthlyTheme) value.textContent = info.monthlyTheme;
  }

  function fillImpact(info) {
    const grid = document.querySelector(".impact-grid");
    if (grid && info.impact && info.impact.length) {
      grid.replaceChildren(...info.impact.map((item) => {
        const card = make("article", "impact-stat");
        card.append(make("strong", "", item.value), make("span", "", item.label));
        return card;
      }));
    }
  }

  function fillWorkshops(info) {
    const stats = document.querySelectorAll(".partnership-stats strong");
    if (stats.length >= 2) {
      stats[0].textContent = info.workshopCount;
      stats[1].textContent = info.participantsReached;
    }
    const placeholder = document.querySelector("[data-workshop-list]");
    if (!placeholder || !info.workshops || !info.workshops.length) return;
    const list = make("div", "card-grid two-col");
    info.workshops.forEach((workshop) => {
      const card = make("article", "info-card");
      card.append(make("h3", "", workshop.title));
      const when = [workshop.date && new Date(workshop.date + "T12:00:00").toLocaleDateString(undefined, { month: "long", day: "numeric", year: "numeric" }), workshop.location]
        .filter(Boolean).join(" \u00b7 ");
      if (when) card.append(make("p", "workshop-meta", when));
      card.append(make("p", "", workshop.description));
      if (workshop.participants) card.append(make("p", "workshop-meta", workshop.participants + " participants"));
      list.append(card);
    });
    placeholder.replaceChildren(list);
  }

  function fillDivision(info) {
    const page = document.getElementById("division-content");
    if (!page) return;
    const slug = (page.dataset.slug || new URLSearchParams(window.location.search).get("slug") || "").toLowerCase();
    const media = info.divisions && info.divisions[slug];
    if (!media) return;

    const panel = (id) => document.getElementById(id);
    const swapIn = (panelId, items, build) => {
      const target = panel(panelId);
      if (!target || !items.length) return;
      const grid = make("div", panelId === "panel-photos" ? "gallery-grid" : "card-grid three-up");
      grid.dataset.liveGrid = "1";
      items.forEach((item) => grid.append(build(item)));
      const previous = target.querySelector("[data-live-grid]") || target.querySelector(".coming-soon");
      if (previous) previous.replaceWith(grid); else target.append(grid);
    };

    swapIn("panel-presentations", media.presentations, (item) => {
      const card = make("article", "info-card");
      if (safeUrl(item.imageUrl)) {
        const img = make("img", "post-image");
        img.src = item.imageUrl;
        img.alt = "Cover for " + item.title;
        img.loading = "lazy";
        card.append(img);
      }
      card.append(make("h3", "", item.title), make("p", "", item.description));
      if (safeUrl(item.fileUrl)) {
        const link = make("a", "button button-secondary", "Open slideshow");
        link.href = item.fileUrl;
        link.target = "_blank";
        link.rel = "noopener";
        card.append(link);
      }
      return card;
    });
    swapIn("panel-activities", media.activities, (item) => {
      const card = make("article", "info-card");
      if (safeUrl(item.imageUrl)) {
        const img = make("img", "post-image");
        img.src = item.imageUrl;
        img.alt = "Illustration for " + item.title;
        img.loading = "lazy";
        card.append(img);
      }
      card.append(make("h3", "", item.title), make("p", "", item.description));
      [["Learning goal", item.goal], ["Materials", item.materials], ["Steps", item.steps]].forEach(([label, value]) => {
        if (!value) return;
        const line = make("p");
        line.append(make("strong", "", label + ": "), document.createTextNode(value));
        card.append(line);
      });
      return card;
    });
    swapIn("panel-photos", media.photos, (item) => {
      if (item.kind === "video" || item.kind === "embed") {
        const box = make("figure", "gallery-item gallery-video");
        const src = safeUrl(item.videoUrl);
        if (item.kind === "video") {
          const video = document.createElement("video");
          video.src = src;
          video.controls = true;
          video.preload = "metadata";
          video.playsInline = true;
          box.append(video);
        } else if (/^https:\/\/(www\.youtube-nocookie\.com|player\.vimeo\.com|drive\.google\.com)\//.test(src)) {
          const frame = document.createElement("iframe");
          frame.src = src;
          frame.title = item.title || "MELTS video";
          frame.loading = "lazy";
          frame.allow = "accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen";
          frame.allowFullscreen = true;
          frame.referrerPolicy = "strict-origin-when-cross-origin";
          box.append(frame);
        }
        if (item.title) box.append(make("figcaption", "", item.title));
        return box;
      }
      const figure = make("figure", "gallery-item");
      const img = document.createElement("img");
      img.src = safeUrl(item.imageUrl);
      img.alt = item.title || "MELTS workshop photo";
      img.loading = "lazy";
      figure.append(img);
      if (item.title) figure.append(make("figcaption", "", item.title));
      return figure;
    });
  }

  const DEPARTMENTS = ["Medicine", "Engineering", "Law", "Technology", "Science"];

  function teamCard(person, lead) {
    const card = make("article", "team-member team-member-" + (lead ? "lead" : "standard"));
    const photo = make("div", "team-photo");
    if (safeUrl(person.imageUrl)) {
      const img = document.createElement("img");
      img.src = person.imageUrl;
      img.alt = "Photo of " + person.name;
      img.loading = "lazy";
      photo.append(img);
    } else {
      const initial = make("span", "", (person.name || "?").slice(0, 1));
      initial.setAttribute("aria-hidden", "true");
      photo.append(initial);
    }
    const text = make("div", "team-text");
    text.append(make("h3", "", person.name));
    text.append(make("p", "team-role", person.position + (person.department && !lead ? " \u00b7 " + person.department : "")));
    if (person.statement) text.append(make("blockquote", "team-statement", person.statement));
    card.append(photo, text);
    return card;
  }

  function deptButtons(team, current) {
    const nav = make("nav", "team-dept-buttons");
    nav.setAttribute("aria-label", "Department teams");
    DEPARTMENTS.forEach((name) => {
      const key = name.toLowerCase();
      const link = make("a", "team-dept-button team-dept-" + key + (current === key ? " is-current" : ""));
      link.href = "team.html?dept=" + key;
      link.append(document.createTextNode(name));
      const count = ((team.departments || {})[key] || []).length;
      link.append(make("small", "", count + (count === 1 ? " member" : " members")));
      if (current === key) link.setAttribute("aria-current", "page");
      nav.append(link);
    });
    return nav;
  }

  // About page: the founder's photo and name come from the president on Our Team.
  function fillFounder(info) {
    const root = document.querySelector("[data-founder]");
    const president = info.team && info.team.presidents && info.team.presidents[0];
    const story = info.founder;
    if (!root || (!president && !story)) return;
    const founder = {
      name: president ? president.name : "",
      position: president ? president.position : "",
      imageUrl: story && story.imageUrl ? story.imageUrl : president && president.imageUrl,
    };
    if (story) {
      const title = root.querySelector("[data-founder-title]");
      if (title && story.title) title.textContent = story.title;
      const text = root.querySelector("[data-founder-text]");
      const signLine = root.querySelector("[data-founder-sign]");
      if (text && signLine && Array.isArray(story.paragraphs) && story.paragraphs.length) {
        text.replaceChildren(...story.paragraphs.map((part) => make("p", "", part)), signLine);
      }
      if (signLine && story.sign) signLine.textContent = "\u2014 " + story.sign;
    }
    const photo = root.querySelector("[data-founder-photo]");
    if (photo && safeUrl(founder.imageUrl)) {
      const img = document.createElement("img");
      img.src = founder.imageUrl;
      img.alt = "Photo of " + (founder.name || "the founder") + ", founder of MELTS";
      photo.replaceChildren(img);
    } else if (photo && founder.name) {
      const initial = make("span", "", founder.name.slice(0, 1).toUpperCase());
      initial.setAttribute("aria-hidden", "true");
      photo.replaceChildren(initial);
    }
    const sign = root.querySelector("[data-founder-sign]");
    if (!story && sign && founder.name) sign.textContent = "\u2014 " + founder.name + (founder.position ? ", " + founder.position : "");
  }

  // Events & News page: the calendar, what's coming up, and news posts.
  function fillEvents(info) {
    const calendar = document.getElementById("melts-calendar");
    if (calendar && window.MELTSCalendar && Array.isArray(info.events)) window.MELTSCalendar.mount(calendar, info.events);
    const upcoming = document.querySelector("[data-upcoming-list]");
    if (upcoming && Array.isArray(info.events)) {
      const now = new Date();
      const today = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0") + "-" + String(now.getDate()).padStart(2, "0");
      const soon = info.events.filter((event) => event.date >= today);
      if (soon.length) {
        upcoming.replaceChildren(...soon.map((event) => {
          const date = new Date(event.date + "T12:00:00");
          const item = make("article", "upcoming-item");
          const badge = make("span", "upcoming-date");
          badge.append(make("span", "", date.toLocaleDateString(undefined, { month: "short" })), make("b", "", String(date.getDate())));
          const body = make("div");
          body.append(make("strong", "", event.title));
          let time = "";
          if (/^\d{2}:\d{2}$/.test(event.time || "")) {
            const [h, m] = event.time.split(":").map(Number);
            time = ((h + 11) % 12 + 1) + ":" + String(m).padStart(2, "0") + (h < 12 ? " AM" : " PM");
          }
          const more = make("details", "event-more");
          more.append(make("summary", "", "Read more"));
          more.append(make("small", "", [date.toLocaleDateString(undefined, { weekday: "long" }), time, event.location].filter(Boolean).join(" \u00b7 ")));
          if (event.description) more.append(make("p", "", event.description));
          body.append(more);
          item.append(badge, body);
          return item;
        }));
      }
    }
    const news = document.querySelector("[data-news-list]");
    if (news && Array.isArray(info.news) && info.news.length) {
      news.replaceChildren(...info.news.map((post) => {
        const card = make("article", "info-card");
        if (safeUrl(post.imageUrl)) {
          const img = document.createElement("img");
          img.className = "post-image";
          img.src = post.imageUrl;
          img.alt = "Image for " + post.title;
          card.append(img);
        }
        if (post.category) card.append(make("span", "badge badge-neutral", post.category.charAt(0).toUpperCase() + post.category.slice(1)));
        card.append(make("h3", "", post.title), make("p", "", post.content));
        if (post.date) card.append(make("small", "", new Date(post.date + "T12:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })));
        return card;
      }));
    }
  }

  function fillTeam(info) {
    const root = document.querySelector("[data-team-root]");
    const team = info.team;
    if (!root || !team) return;
    const dept = (new URLSearchParams(window.location.search).get("dept") || "").toLowerCase();
    const parts = [];
    if (DEPARTMENTS.some((name) => name.toLowerCase() === dept)) {
      const name = DEPARTMENTS.find((n) => n.toLowerCase() === dept);
      const back = make("a", "text-link", "\u2190 Back to the whole team");
      back.href = "team.html";
      parts.push(back, make("h2", "team-heading", name + " team"));
      const people = (team.vps || []).filter((p) => p.department === name).concat((team.departments || {})[dept] || []);
      if (people.length) {
        const grid = make("div", "team-grid");
        people.forEach((p) => grid.append(teamCard(p, false)));
        parts.push(grid);
      } else {
        parts.push(make("p", "coming-soon-text", "The " + name + " team is coming soon."));
      }
      parts.push(deptButtons(team, dept));
    } else {
      const hasPeople = (team.presidents || []).length || (team.vps || []).length;
      if (!hasPeople) return; // keep the founding-stage cards until the team is added
      if ((team.presidents || []).length) {
        const row = make("div", "team-lead-row");
        team.presidents.forEach((p) => row.append(teamCard(p, true)));
        parts.push(row);
      }
      if ((team.vps || []).length) {
        parts.push(make("h2", "team-heading", "Vice Presidents"));
        const grid = make("div", "team-grid");
        team.vps.forEach((p) => grid.append(teamCard(p, false)));
        parts.push(grid);
      }
      parts.push(make("h2", "team-heading", "Meet our departments"), deptButtons(team, ""));
    }
    root.replaceChildren(...parts);
  }

  function apply(info) {
    try {
      fillTheme(info);
      fillImpact(info);
      fillWorkshops(info);
      fillDivision(info);
      fillTeam(info);
      fillFounder(info);
      fillEvents(info);
    } catch (error) {
      /* keep the page as it is */
    }
  }

  // 1. Show the last copy this tab saw. 2. Show the saved snapshot, which works even while the
  // app is asleep. 3. Refresh from the app itself, which always has the newest content.
  let shown = "";
  let gotLive = false;
  let loading = false;
  let lastLive = 0;
  let cachedAt = 0;

  function show(info) {
    const key = JSON.stringify(info);
    if (key === shown) return; // nothing new: don't redraw what someone is reading
    shown = key;
    apply(info);
  }

  function getJson(url, timeout, options) {
    const controller = typeof AbortController === "function" ? new AbortController() : null;
    const timer = controller ? setTimeout(() => controller.abort(), timeout) : 0;
    return fetch(url, Object.assign({ mode: "cors", signal: controller ? controller.signal : undefined }, options))
      .then((response) => (response.ok ? response.json() : Promise.reject(new Error("bad response"))))
      .finally(() => clearTimeout(timer));
  }

  function refresh() {
    if (loading) return;
    loading = true;
    getJson(appUrl + "/api/site-info", 75000, { cache: "no-cache" }) // a sleeping app can take ~1 minute to wake
      .then((info) => {
        gotLive = true;
        lastLive = Date.now();
        try { sessionStorage.setItem(CACHE_KEY, JSON.stringify(info)); sessionStorage.setItem(CACHE_KEY + "-at", String(lastLive)); } catch (error) { /* ignore */ }
        show(info);
      })
      .catch(() => { /* app asleep or offline: keep what is shown */ })
      .finally(() => { loading = false; });
  }

  try {
    const cached = JSON.parse(sessionStorage.getItem(CACHE_KEY) || "null");
    if (cached) {
      show(cached);
      cachedAt = Number(sessionStorage.getItem(CACHE_KEY + "-at")) || 0;
    }
  } catch (error) { /* ignore */ }

  // The snapshot can be a little behind, so skip it if this tab heard from the app recently.
  if (window.MELTS_SNAPSHOT_URL && Date.now() - cachedAt > 20 * 60000) {
    getJson(window.MELTS_SNAPSHOT_URL, 10000)
      .then((info) => { if (!gotLive) show(info); })
      .catch(() => { /* no snapshot yet */ });
  }

  refresh();
  // Coming back to a tab that was left open: get the newest content again.
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible" && Date.now() - lastLive > 60000) refresh();
  });
})();
