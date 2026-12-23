// Turns every file upload box into a drag-and-drop area with a preview.
// The real <input type="file"> stays inside the box (stretched over it, invisible),
// so clicking, keyboard use and dropping all work the normal browser way.
(() => {
  const make = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  };

  const sizeText = (bytes) => (bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`);

  function kindOf(input) {
    const accept = (input.getAttribute("accept") || "").toLowerCase();
    if (accept.includes("image") && !accept.includes("pdf")) return { noun: "a photo", icon: "\u{1F5BC}\uFE0F" };
    if (accept.includes("video")) return { noun: "a video", icon: "\u{1F3AC}" };
    return { noun: "a file", icon: "\u{1F4C4}" };
  }

  function enhance(input) {
    if (input.dataset.dropzoneReady) return;
    input.dataset.dropzoneReady = "1";
    const kind = kindOf(input);
    const zone = make("div", "dropzone");
    const prompt = make("div", "dropzone-prompt");
    prompt.append(make("span", "dropzone-icon", kind.icon));
    const words = make("span", "dropzone-words");
    words.append(make("strong", "", `Drag & drop ${kind.noun} here`), make("small", "", "or click to choose"));
    prompt.append(words);
    const chosen = make("div", "dropzone-chosen");
    chosen.hidden = true;
    const thumb = make("img", "dropzone-thumb");
    thumb.alt = "";
    const info = make("span", "dropzone-info");
    const clear = make("button", "dropzone-clear", "Remove");
    clear.type = "button";
    chosen.append(thumb, info, clear);

    input.parentNode.insertBefore(zone, input);
    zone.append(input, prompt, chosen);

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
        thumb.onerror = () => { thumb.hidden = true; }; // e.g. iPhone HEIC: saved fine, just no preview here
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
    ["dragenter", "dragover"].forEach((type) => zone.addEventListener(type, () => zone.classList.add("is-dragging")));
    ["dragleave", "drop", "dragend"].forEach((type) => zone.addEventListener(type, () => zone.classList.remove("is-dragging")));
    show();
  }

  // A custom picker (like the round profile photo) that should also accept drops.
  function enhanceDropTarget(target) {
    const input = document.getElementById(target.dataset.dropFor);
    if (!input) return;
    ["dragenter", "dragover"].forEach((type) => target.addEventListener(type, (event) => {
      event.preventDefault();
      target.classList.add("is-dragging");
    }));
    ["dragleave", "dragend"].forEach((type) => target.addEventListener(type, () => target.classList.remove("is-dragging")));
    target.addEventListener("drop", (event) => {
      event.preventDefault();
      target.classList.remove("is-dragging");
      if (!event.dataTransfer || !event.dataTransfer.files.length) return;
      const transfer = new DataTransfer();
      transfer.items.add(event.dataTransfer.files[0]);
      input.files = transfer.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    });
  }

  function init() {
    document.querySelectorAll('input[type="file"]:not([data-no-dropzone])').forEach(enhance);
    document.querySelectorAll("[data-drop-for]").forEach(enhanceDropTarget);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
