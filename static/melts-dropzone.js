// Turns every file upload box into a drag-and-drop area with a preview.
// Boxes marked data-crop="circle" (team and profile photos) open a cropper first,
// so the photo can be moved and zoomed to fit the circle.
(() => {
  const make = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  };

  const sizeText = (bytes) => (bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`);
  const hasFiles = (event) => event.dataTransfer && [...(event.dataTransfer.types || [])].includes("Files");

  function kindOf(input) {
    const accept = (input.getAttribute("accept") || "").toLowerCase();
    if (accept.includes("image") && !accept.includes("pdf")) return { noun: "a photo", icon: "\u{1F5BC}\uFE0F" };
    if (accept.includes("video")) return { noun: "a video", icon: "\u{1F3AC}" };
    return { noun: "a file", icon: "\u{1F4C4}" };
  }

  function putFile(input, file) {
    const transfer = new DataTransfer();
    transfer.items.add(file);
    input.files = transfer.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }

  // ---------- Circle cropper ----------
  let cropper = null;
  function buildCropper() {
    const dialog = make("dialog", "cropper");
    dialog.setAttribute("aria-labelledby", "cropper-title");
    dialog.innerHTML = `
      <form method="dialog" class="cropper-body">
        <h2 id="cropper-title">Move and zoom your photo</h2>
        <p class="cropper-help">Drag the photo to move it. Use the slider (or your mouse wheel) to zoom.</p>
        <div class="cropper-stage"><canvas width="320" height="320" aria-label="Photo crop preview"></canvas></div>
        <label class="cropper-zoom">Zoom <input type="range" min="1" max="4" step="0.01" value="1"></label>
        <div class="cropper-actions">
          <button type="button" class="cropper-cancel">Cancel</button>
          <button type="submit" class="cropper-use">Use photo</button>
        </div>
      </form>`;
    document.body.append(dialog);
    const canvas = dialog.querySelector("canvas");
    const ctx = canvas.getContext("2d");
    const zoom = dialog.querySelector('input[type="range"]');
    const state = { img: null, scale: 1, base: 1, x: 0, y: 0, resolve: null };

    function clamp() {
      const w = state.img.width * state.base * state.scale;
      const h = state.img.height * state.base * state.scale;
      state.x = Math.min(0, Math.max(canvas.width - w, state.x));
      state.y = Math.min(0, Math.max(canvas.height - h, state.y));
    }
    function draw() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const s = state.base * state.scale;
      ctx.drawImage(state.img, state.x, state.y, state.img.width * s, state.img.height * s);
      // Dim everything outside the circle.
      ctx.save();
      ctx.fillStyle = "rgba(10, 6, 24, .6)";
      ctx.beginPath();
      ctx.rect(0, 0, canvas.width, canvas.height);
      ctx.arc(canvas.width / 2, canvas.height / 2, canvas.width / 2 - 4, 0, Math.PI * 2, true);
      ctx.fill("evenodd");
      ctx.strokeStyle = "rgba(255, 255, 255, .85)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(canvas.width / 2, canvas.height / 2, canvas.width / 2 - 4, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }
    function setScale(next, cx = canvas.width / 2, cy = canvas.height / 2) {
      const old = state.scale;
      state.scale = Math.min(4, Math.max(1, next));
      // Zoom around the point under the cursor (or the centre).
      state.x = cx - (cx - state.x) * (state.scale / old);
      state.y = cy - (cy - state.y) * (state.scale / old);
      zoom.value = String(state.scale);
      clamp();
      draw();
    }

    let drag = null;
    canvas.addEventListener("pointerdown", (event) => {
      drag = { x: event.clientX, y: event.clientY, startX: state.x, startY: state.y };
      canvas.setPointerCapture(event.pointerId);
    });
    canvas.addEventListener("pointermove", (event) => {
      if (!drag) return;
      const ratio = canvas.width / canvas.getBoundingClientRect().width;
      state.x = drag.startX + (event.clientX - drag.x) * ratio;
      state.y = drag.startY + (event.clientY - drag.y) * ratio;
      clamp();
      draw();
    });
    ["pointerup", "pointercancel"].forEach((type) => canvas.addEventListener(type, () => { drag = null; }));
    canvas.addEventListener("wheel", (event) => {
      event.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const ratio = canvas.width / rect.width;
      setScale(state.scale * (event.deltaY < 0 ? 1.08 : 1 / 1.08), (event.clientX - rect.left) * ratio, (event.clientY - rect.top) * ratio);
    }, { passive: false });
    canvas.tabIndex = 0;
    canvas.addEventListener("keydown", (event) => {
      const step = 12;
      if (event.key === "ArrowLeft") state.x += step;
      else if (event.key === "ArrowRight") state.x -= step;
      else if (event.key === "ArrowUp") state.y += step;
      else if (event.key === "ArrowDown") state.y -= step;
      else if (event.key === "+" || event.key === "=") return setScale(state.scale * 1.1);
      else if (event.key === "-") return setScale(state.scale / 1.1);
      else return;
      event.preventDefault();
      clamp();
      draw();
    });
    zoom.addEventListener("input", () => setScale(Number(zoom.value)));

    const finish = (result) => {
      const resolve = state.resolve;
      state.resolve = null;
      if (dialog.open) dialog.close();
      if (resolve) resolve(result);
    };
    dialog.querySelector(".cropper-cancel").addEventListener("click", () => finish(null));
    dialog.addEventListener("cancel", () => finish(null));
    dialog.querySelector("form").addEventListener("submit", (event) => {
      event.preventDefault();
      // Export the square around the circle at up to 800px.
      const out = document.createElement("canvas");
      const size = 800;
      out.width = size;
      out.height = size;
      const k = size / canvas.width;
      const s = state.base * state.scale * k;
      const octx = out.getContext("2d");
      octx.fillStyle = "#fff";
      octx.fillRect(0, 0, size, size);
      octx.drawImage(state.img, state.x * k, state.y * k, state.img.width * s, state.img.height * s);
      out.toBlob((blob) => finish(blob), "image/jpeg", 0.9);
    });

    return {
      open(img) {
        state.img = img;
        state.base = Math.max(canvas.width / img.width, canvas.height / img.height);
        state.scale = 1;
        state.x = (canvas.width - img.width * state.base) / 2;
        state.y = (canvas.height - img.height * state.base) / 2;
        zoom.value = "1";
        draw();
        dialog.showModal();
        canvas.focus();
        return new Promise((resolve) => { state.resolve = resolve; });
      },
    };
  }

  // Resolves to the cropped File, the original File (if it can't be read in the browser, e.g. HEIC), or null (cancelled).
  function cropToCircle(file) {
    return new Promise((resolve) => {
      if (!file.type.startsWith("image/") || file.type === "image/gif") return resolve(file);
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = async () => {
        cropper = cropper || buildCropper();
        const blob = await cropper.open(img);
        URL.revokeObjectURL(url);
        if (!blob) return resolve(null);
        const name = (file.name.replace(/\.[^.]+$/, "") || "photo") + ".jpg";
        resolve(new File([blob], name, { type: "image/jpeg" }));
      };
      img.onerror = () => { URL.revokeObjectURL(url); resolve(file); };
      img.src = url;
    });
  }

  // When a circle-photo input gets a new file (picked or dropped), crop it first.
  function watchForCrop(input) {
    if (input.dataset.crop !== "circle") return;
    let replacing = false;
    input.addEventListener("change", async (event) => {
      if (replacing) { replacing = false; return; }
      const file = input.files && input.files[0];
      if (!file) return;
      event.stopImmediatePropagation();
      const result = await cropToCircle(file);
      replacing = true;
      if (result) putFile(input, result);
      else { input.value = ""; input.dispatchEvent(new Event("change", { bubbles: true })); }
    }, true);
  }

  // ---------- Drop boxes ----------
  function enhance(input) {
    if (input.dataset.dropzoneReady) return;
    input.dataset.dropzoneReady = "1";
    watchForCrop(input);
    const kind = kindOf(input);
    const zone = make("div", "dropzone");
    const prompt = make("div", "dropzone-prompt");
    prompt.append(make("span", "dropzone-icon", kind.icon));
    const words = make("span", "dropzone-words");
    words.append(make("strong", "", `Drag & drop ${kind.noun} here`), make("small", "", input.dataset.crop === "circle" ? "or click to choose. You can move and zoom it to fit the circle" : "or click to choose"));
    prompt.append(words);
    const chosen = make("div", "dropzone-chosen");
    chosen.hidden = true;
    const thumb = make("img", "dropzone-thumb" + (input.dataset.crop === "circle" ? " is-circle" : ""));
    thumb.alt = "";
    const info = make("span", "dropzone-info");
    const clear = make("button", "dropzone-clear", "Remove");
    clear.type = "button";
    chosen.append(thumb, info, clear);

    input.parentNode.insertBefore(zone, input);
    zone.append(input, prompt, chosen);
    zone.dropInput = input;

    let previewUrl = "";
    function show() {
      const file = input.files && input.files[0];
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      previewUrl = "";
      if (!file) {
        chosen.hidden = true;
        prompt.hidden = false;
        zone.classList.remove("has-file");
        return;
      }
      info.textContent = `${file.name} (${sizeText(file.size)})`;
      thumb.hidden = true;
      if (file.type.startsWith("image/")) {
        previewUrl = URL.createObjectURL(file);
        thumb.onload = () => { thumb.hidden = false; };
        thumb.onerror = () => { thumb.hidden = true; }; // e.g. iPhone HEIC: it still saves, just no preview here
        thumb.src = previewUrl;
      }
      chosen.hidden = false;
      prompt.hidden = true;
      zone.classList.add("has-file");
    }

    input.addEventListener("change", show);
    clear.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      input.value = "";
      show();
      input.focus();
    });
    show();
  }

  // A custom picker (like the round profile photo) that also accepts drops.
  function enhanceDropTarget(target) {
    const input = document.getElementById(target.dataset.dropFor);
    if (!input) return;
    target.dropInput = input;
    watchForCrop(input);
  }

  // One page-wide handler: catch every file drop so the browser never opens the
  // picture in a new tab, and hand it to the box it was dropped on (or the only box).
  function targetFor(event) {
    const hit = event.target instanceof Element ? event.target.closest(".dropzone, [data-drop-for]") : null;
    if (hit) return hit;
    const all = document.querySelectorAll(".dropzone, [data-drop-for]");
    return all.length === 1 ? all[0] : null;
  }
  let lastHover = null;
  function setHover(target) {
    if (lastHover && lastHover !== target) lastHover.classList.remove("is-dragging");
    if (target) target.classList.add("is-dragging");
    lastHover = target;
  }
  window.addEventListener("dragover", (event) => {
    if (!hasFiles(event)) return;
    event.preventDefault();
    const target = targetFor(event);
    event.dataTransfer.dropEffect = target ? "copy" : "none";
    setHover(target);
  });
  window.addEventListener("dragleave", (event) => {
    if (!event.relatedTarget) setHover(null);
  });
  window.addEventListener("drop", (event) => {
    if (!hasFiles(event)) return;
    event.preventDefault();
    const target = targetFor(event);
    setHover(null);
    if (!target || !target.dropInput || !event.dataTransfer.files.length) return;
    putFile(target.dropInput, event.dataTransfer.files[0]);
  });

  function init() {
    document.querySelectorAll('input[type="file"]:not([data-no-dropzone])').forEach(enhance);
    document.querySelectorAll("[data-drop-for]").forEach(enhanceDropTarget);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
