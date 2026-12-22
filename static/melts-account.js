/*
  MELTS account bridge.
  The Flask app sets window.MELTS_ACCOUNT (see templates/base.html) with the login state,
  saved careers and API paths. The static GitHub Pages copy has no accounts, so there
  everyone counts as logged out and the login buttons go to account.html.
*/
(function () {
  const config = window.MELTS_ACCOUNT || {
    mode: "static",
    loggedIn: false,
    favorites: [],
    loginUrl: "account.html#login",
    registerUrl: "account.html#register"
  };
  const favorites = new Set(config.favorites || []);

  function withNext(url) {
    if (config.mode !== "server") return url;
    const next = window.location.pathname + window.location.search + window.location.hash;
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
      title: "Log in to save careers",
      text: "Make a free MELTS account so you can heart careers and find them again later in My List.",
      skip: "Not now"
    }, options || {});
    if (!dialog) buildDialog();
    lastFocus = document.activeElement;
    dialog.querySelector(".melts-login-icon").textContent = opts.icon;
    dialog.querySelector("#melts-login-title").textContent = opts.title;
    dialog.querySelector(".melts-login-text").textContent = config.mode === "server"
      ? opts.text
      : opts.text + " Accounts are on the full MELTS site.";
    dialog.querySelector("[data-login]").href = withNext(config.loginUrl);
    dialog.querySelector("[data-register]").href = withNext(config.registerUrl);
    dialog.querySelector("[data-skip]").textContent = opts.skip;
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
    dialog.querySelector("[data-login]").focus();
  }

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
