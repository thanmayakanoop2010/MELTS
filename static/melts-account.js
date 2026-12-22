/*
  MELTS account bridge.
  The Flask app sets window.MELTS_ACCOUNT (see templates/base.html) with the login state,
  saved careers and API paths. The static GitHub Pages copy has no accounts, so there
  everyone counts as logged out and the login buttons go to account.html.
*/
(function () {
  const appUrl = (window.MELTS_APP_URL || "").replace(/\/$/, "");
  const config = window.MELTS_ACCOUNT || {
    mode: "static",
    loggedIn: false,
    favorites: [],
    loginUrl: appUrl ? appUrl + "/login" : "account.html#login",
    registerUrl: appUrl ? appUrl + "/register" : "account.html#register"
  };

  // The same page on the full MELTS app, so people land back where they were after logging in.
  function appPathForThisPage() {
    const page = window.location.pathname.split("/").pop() || "index.html";
    const params = new URLSearchParams(window.location.search);
    if (page === "division.html" && params.get("slug")) return "/division/" + encodeURIComponent(params.get("slug")) + window.location.hash;
    if (page === "quiz.html") return "/career-quiz";
    if (page === "my-list.html") return "/my-list";
    if (page === "explore.html") return "/divisions";
    return "/";
  }
  const favorites = new Set(config.favorites || []);

  function withNext(url) {
    let next;
    if (config.mode === "server") next = window.location.pathname + window.location.search + window.location.hash;
    else if (appUrl) next = appPathForThisPage();
    else return url;
    return url + (url.includes("?") ? "&" : "?") + "next=" + encodeURIComponent(next);
  }

  async function postJson(url, body) {
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "Accept": "application/json" },
      body: JSON.stringify(body)
    });
    if (response.status === 401) {
      config.loggedIn = false;
      throw new Error("login-required");
    }
    if (!response.ok) throw new Error("request-failed");
    return response.json();
  }

  /* ---------- Login pop-up ---------- */
  let dialog = null;
  let lastFocus = null;

  function buildDialog() {
    dialog = document.createElement("dialog");
    dialog.className = "melts-login-dialog";
    dialog.setAttribute("aria-labelledby", "melts-login-title");
    dialog.innerHTML = `
      <div class="melts-login-card">
        <div class="melts-login-icon" aria-hidden="true"></div>
        <h2 id="melts-login-title"></h2>
        <p class="melts-login-text"></p>
        <div class="melts-login-actions">
          <a class="button button-primary" data-login>Log in</a>
          <a class="button button-secondary" data-register>Sign up</a>
        </div>
        <button type="button" class="melts-login-skip" data-skip></button>
      </div>`;
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog || event.target.closest("[data-skip]")) closeDialog();
    });
    dialog.addEventListener("close", () => {
      if (lastFocus && document.contains(lastFocus)) lastFocus.focus();
    });
    document.body.appendChild(dialog);
  }

  function closeDialog() {
    if (dialog && dialog.open) dialog.close();
  }

  function showLoginPrompt(options) {
    const opts = Object.assign({
      icon: "\u2665",
      title: "Log in to favorite careers",
      text: "Make a free MELTS account so you can heart careers and find them again later in My List.",
      skip: "Not now"
    }, options || {});
    if (!dialog) buildDialog();
    lastFocus = document.activeElement;
    dialog.querySelector(".melts-login-icon").textContent = opts.icon;
    dialog.querySelector("#melts-login-title").textContent = opts.title;
    dialog.querySelector(".melts-login-text").textContent = config.mode === "server"
      ? opts.text
      : opts.text + " You\u2019ll go to the MELTS account site (it can take up to a minute to wake up).";
    dialog.querySelector("[data-login]").href = withNext(config.loginUrl);
    dialog.querySelector("[data-register]").href = withNext(config.registerUrl);
    dialog.querySelector("[data-skip]").textContent = opts.skip;
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
    dialog.querySelector("[data-login]").focus();
  }

  // My List is only for logged-in visitors: logged-out clicks get the login pop-up instead.
  document.addEventListener("click", (event) => {
    const link = event.target.closest("a.nav-my-list");
    if (!link || config.loggedIn) return;
    event.preventDefault();
    showLoginPrompt({
      icon: "\u{1F496}",
      title: "Log in to see My List",
      text: "My List keeps the careers you hearted. Log in or sign up to see yours.",
      skip: "Not now"
    });
  });

  window.MeltsAccount = {
    mode: config.mode,
    isLoggedIn: () => Boolean(config.loggedIn),
    name: () => config.name || "",
    loginUrl: () => withNext(config.loginUrl),
    registerUrl: () => withNext(config.registerUrl),
    getFavorites: () => Array.from(favorites),
    isFavorite: (id) => favorites.has(id),

    // Save or remove a career. Resolves to true when it is saved, false when removed.
    async toggleFavorite(id) {
      if (!config.loggedIn) {
        showLoginPrompt();
        throw new Error("login-required");
      }
      const save = !favorites.has(id);
      if (save) favorites.add(id); else favorites.delete(id);
      try {
        await postJson(config.api.favorites, { career: id, saved: save });
      } catch (error) {
        if (save) favorites.delete(id); else favorites.add(id);
        if (error.message === "login-required") showLoginPrompt();
        throw error;
      }
      return save;
    },

    async saveQuizResult(result) {
      if (!config.loggedIn) throw new Error("login-required");
      return postJson(config.api.quiz, result);
    },

    showLoginPrompt,
    closeLoginPrompt: closeDialog
  };
})();
