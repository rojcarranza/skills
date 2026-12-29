// The page of the book: contents, source links, word meanings, diagrams and questions.
// Without this script the chapters still read as plain pages.
(() => {
  const data = window.onboardBook || { words: {}, out: {}, today: {}, missing: true };
  const main = document.getElementById("book");
  const chapters = [...main.querySelectorAll(".chapter")];
  // A chapter opened on its own lies one folder down, and its neighbours are not on the page.
  const alone = /\/chapters\/[^/]*$/.test(location.pathname);

  const make = (tag, props = {}, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  };
  const short = (commit) => commit.slice(0, 7);
  // At noon, or a day would show as the one before it west of Greenwich. Empty when the text is no day.
  const day = (text) => {
    const date = /^\d{4}-\d{2}-\d{2}$/.test(text || "") ? new Date(`${text}T12:00`) : NaN;
    return isNaN(date) ? "" : date.toLocaleDateString("en", { year: "numeric", month: "short", day: "numeric" });
  };

  // The folder beside the opened file, taken for the project: the book never stores where that is, so a copied book guesses wrong.
  const folder = location.protocol === "file:"
    ? decodeURIComponent(location.pathname).replace(/\/[^/]+\/(chapters\/)?[^/]*$/, "")
    : "";
  const encode = (path) => path.split("/").map(encodeURIComponent).join("/");

  const sourcesOf = (passage) => (passage.dataset.src || "").split(";").map((text) => text.trim()).filter(Boolean)
    .map((text) => {
      const at = text.lastIndexOf(":");
      const [first, last] = text.slice(at + 1).split("-");
      return text.startsWith("commit:") ? { commit: text.slice(7) } : { path: text.slice(0, at), first, last: last || first };
    });

  const lineWords = (first, last) => (first === last ? `line ${first}` : `lines ${first} to ${last}`);

  function sourceLinks(source, commit) {
    if (source.commit) {
      const name = `commit ${short(source.commit)}`;
      return [data.repo ? make("a", { href: `https://github.com/${data.repo}/commit/${source.commit}`, target: "_blank", rel: "noopener" }, name) : name];
    }
    const { path, first, last } = source;
    const name = `${path}, ${lineWords(first, last)}`;
    const links = [];
    if (data.repo) {
      links.push(make("a", { href: `https://github.com/${data.repo}/blob/${commit}/${encode(path)}#L${first}-L${last}`, target: "_blank", rel: "noopener" }, name));
    } else {
      links.push(name);
    }
    if (folder && matchMedia("(hover: hover)").matches) {
      const today = data.today[`${commit} ${path}:${first}-${last}`];
      if (today) links.push(make("a", { href: `vscode://file${encode(folder).replace(/^\/([A-Za-z])%3A/, "/$1:")}/${encode(path)}:${today.split("-")[0]}` }, "VS Code"));
    }
    return links;
  }

  const tag = (kind) => make("span", { className: `tag ${kind}`, title: kind === "stated" ? "The code or a document says this" : "Worked out from the code, not written there" },
    kind === "stated" ? "Stated" : "Inferred");

  for (const passage of main.querySelectorAll(".passage")) {
    const line = make("div", { className: "source" }, tag(passage.dataset.kind));
    const named = sourcesOf(passage).map((source) => make("span", {}, ...sourceLinks(source, passage.dataset.commit)));
    line.append(...named.slice(0, named.length > 3 ? 2 : 3));
    if (passage.dataset.since) line.append(make("span", {}, "First used in ", ...sourceLinks({ commit: passage.dataset.since })));
    if (named.length > 3) line.append(make("details", {}, make("summary", {}, `${named.length - 2} more places`), ...named.slice(2)));
    // The source also covers the answer of a question that ends the passage, but it stands before the question, with the text the reader has just read.
    const last = passage.lastElementChild;
    passage.insertBefore(line, last && last.classList.contains("try") ? last : null);
    const why = passage.querySelector(".why");
    if (why) why.prepend(make("b", {}, "Why this name "), tag(why.dataset.kind));
    if (data.out[passage.id]) {
      passage.prepend(make("p", { className: "stale" }, `The code has changed since this was written: ${data.out[passage.id]}.`));
    }
  }

  // Contents and bar
  const old = (chapter) => chapter.querySelectorAll(".stale").length;
  const count = Object.keys(data.out).length;
  const numbered = chapters.filter((chapter) => chapter.id !== "changes");
  numbered.forEach((chapter, index) => {
    const number = alone ? parseInt(location.pathname.split("/").pop(), 10) || "" : index + 1;
    chapter.prepend(make("div", { className: "number" }, `Chapter ${number}`));
  });
  // A book from before the dates has none, and an update dates only the chapters it rewrites.
  for (const chapter of chapters) {
    const written = day(chapter.dataset.written);
    chapter.querySelector("h1")?.after(make("p", { className: "when" }, written ? `Written ${written}` : "No date"));
  }
  // The page is a still file and cannot know of newer code, so it names the commit it was checked against.
  const state = data.missing ? make("span", { className: "old" }, "Not checked against the code")
    : count ? make("span", { className: "old" }, count === 1 ? "1 passage out of date" : `${count} passages out of date`)
      : make("span", { className: "fresh" }, `Up to date at ${short(data.commit)}`);
  const where = make("span", { className: "where" });
  const toContents = make("a", { className: "quiet", href: alone ? "../index.html" : "#contents" }, "Contents");
  const update = make("button", { className: "quiet", type: "button" }, "Update the book");
  document.body.prepend(make("header", { className: "bar" }, make("b", {}, data.title || document.title), where, state, toContents, update));

  if (!alone) {
    const list = make("ol");
    for (const chapter of chapters) {
      const stale = old(chapter);
      const number = numbered.indexOf(chapter) + 1;
      list.append(make("li", {}, make("span", {}, number ? String(number) : "\u2022"),
        make("a", { href: `#${chapter.id}` }, chapter.dataset.title || chapter.id),
        ...(stale ? [make("span", { className: "old" }, `${stale} out of date`)] : [])));
    }
    let about = data.missing ? "Not checked against the code: the book's data did not load." : `Checked against the code as of ${day(data.date)}, commit ${short(data.commit)}.`;
    if (data.edited) about += ` ${data.edited} changed ${data.edited === 1 ? "file is" : "files are"} not committed, so the book does not cover ${data.edited === 1 ? "it" : "them"}.`;
    const generated = chapters.map((chapter) => chapter.dataset.written).filter(day).sort().pop();
    about = `${generated ? `Last generated ${day(generated)}.` : "No date: this book is from before books kept one."} ${about}`;
    main.prepend(make("nav", { className: "contents", id: "contents" }, list, make("p", {}, about)));
  }

  let here = chapters[0];
  const follow = () => {
    here = chapters.filter((chapter) => chapter.getBoundingClientRect().top < innerHeight / 3).pop() || chapters[0];
    where.textContent = here ? here.dataset.title : "";
  };
  addEventListener("scroll", follow, { passive: true });
  follow();

  // Word meanings, by pointer, touch or keyboard
  let meaning = null;
  const closeMeaning = () => { if (meaning) { meaning.remove(); meaning = null; } };
  function openMeaning(word) {
    closeMeaning();
    const [text, id] = data.words[word.dataset.word] || [];
    if (!text) return;
    meaning = make("span", { className: "meaning", id: "meaning", role: "tooltip" }, text);
    if (document.getElementById(id)) meaning.append(make("a", { href: `#${id}` }, "Why it has this name"));
    document.body.append(meaning);
    const box = word.getBoundingClientRect();
    meaning.style.left = `${Math.max(16, Math.min(box.left, document.documentElement.clientWidth - meaning.offsetWidth - 16)) + scrollX}px`;
    meaning.style.top = `${box.bottom + scrollY + 6}px`;
    word.setAttribute("aria-describedby", "meaning");
  }
  for (const word of main.querySelectorAll("dfn")) {
    word.tabIndex = 0;
    word.addEventListener("pointerenter", (event) => { if (event.pointerType === "mouse") openMeaning(word); });
    word.addEventListener("focus", () => openMeaning(word));
    word.addEventListener("click", () => openMeaning(word));
  }
  document.addEventListener("click", (event) => { if (!event.target.closest("dfn, .meaning")) closeMeaning(); });
  // An open meaning keeps its place when a tablet turns, which makes the page scroll sideways.
  // That also keeps the window's reported width, so "resize" never fires: watch the page itself.
  new ResizeObserver(closeMeaning).observe(document.documentElement);

  // Questions
  const ask = make("button", { className: "ask", type: "button" }, "Ask about this");
  const heading = make("h2");
  const quote = make("blockquote");
  const words = make("textarea", { placeholder: "What is unclear?" });
  words.setAttribute("aria-label", "Your question");
  const go = make("div", { className: "go" });
  const note = make("p");
  note.setAttribute("role", "status");
  const shut = make("button", { className: "quiet", type: "button" }, "Close");
  const panel = make("div", { className: "panel", hidden: true }, make("header", {}, heading, shut), quote, words, go, note);
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", "Ask an agent");
  document.body.append(ask, panel);

  let picked = { passage: null, text: "" };
  document.addEventListener("selectionchange", () => {
    const selection = getSelection();
    const node = selection.anchorNode && (selection.anchorNode.nodeType === 1 ? selection.anchorNode : selection.anchorNode.parentElement);
    const inBook = node && main.contains(node);
    // A tap on the button clears the selection on a phone, so an empty one is only taken from the book.
    if (inBook) picked = { passage: node.closest(".passage"), text: selection.toString().trim() };
    ask.textContent = picked.text ? "Ask about the selection" : "Ask about this";
  });
  const inView = () => [...main.querySelectorAll(".passage")].find((passage) => {
    const box = passage.getBoundingClientRect();
    return box.bottom > innerHeight * 0.3 && box.top < innerHeight;
  });
  const titleOf = (passage) => {
    const title = passage && (passage.querySelector("h2, h3") || passage.closest(".chapter").querySelector("h1"));
    return title ? title.textContent : here ? here.dataset.title : document.title;
  };

  const lavish = () => window.lavish && window.lavish.queuePrompt;
  let current = null;

  function message() {
    const { passage, text, updating } = current;
    if (updating) return lavish() ? "Update the book." : "Use the onboard skill to update this project's book in onboard-book.";
    const about = passage
      ? `chapter "${passage.closest(".chapter").dataset.title}", passage #${passage.id}, written from ${passage.dataset.src} at commit ${short(passage.dataset.commit)}`
      : `chapter "${here ? here.dataset.title : ""}"`;
    // An address holds 5000 characters, so a long selection is cut. The passage's id finds the rest.
    const chosen = text.length > 1200 ? `${text.slice(0, 1200)} [...]` : text;
    // In Lavish the agent already has the book open, so the reader's own words come first.
    if (lavish()) return [words.value.trim(), "", ...(chosen ? [`About: ${chosen}`] : []), `Place: ${about}`].join("\n");
    return ["Use the onboard skill to answer a question about this project's book in onboard-book.",
      `Place: ${about}`, ...(chosen ? [`Selected text: ${chosen}`] : []), `Question: ${words.value.trim()}`].join("\n");
  }

  async function copy() {
    const text = message();
    panel.querySelector("[readonly]")?.remove();
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      // Pages opened from a file or inside another page may have no clipboard of their own.
      const box = make("textarea", { value: text, readOnly: true });
      panel.append(box);
      box.select();
      const copied = document.execCommand("copy");
      if (!copied) { note.textContent = "Your browser did not allow copying. Copy the text below."; return; }
      box.remove();
    }
    note.textContent = "Copied. Paste it to your agent, opened in this project.";
  }

  function send() {
    window.lavish.queuePrompt(message(), { tag: "question", element: current.passage || here, text: current.text || titleOf(current.passage) });
    window.lavish.sendQueuedPrompts();
    words.value = "";
    note.textContent = "Sent. The answer comes in the conversation.";
  }

  function ready() {
    if (current.updating || words.value.trim()) return true;
    note.textContent = "Write your question first.";
    words.focus();
    return false;
  }

  function choices() {
    go.replaceChildren();
    if (lavish()) {
      const button = make("button", { type: "button" }, current.updating ? "Ask the agent to update" : "Ask the agent");
      button.addEventListener("click", () => { if (ready()) send(); });
      go.append(button);
      return;
    }
    // Claude Code finds the project by its GitHub name, so a project without one can only be copied.
    if (data.repo) {
      const link = make("a", { href: "#" }, "Open in Claude Code");
      link.addEventListener("click", (event) => {
        if (!ready()) { event.preventDefault(); return; }
        link.href = `claude-cli://open?repo=${encodeURIComponent(data.repo)}&q=${encodeURIComponent(message())}`;
        note.textContent = "Claude Code opens with your words filled in. Check that it opened in this project, then press Enter. If it did not, copy them instead.";
      });
      go.append(link);
    }
    const button = make("button", { type: "button" }, "Copy for Copilot or another agent");
    button.addEventListener("click", () => { if (ready()) copy(); });
    go.append(button);
  }

  function open(next) {
    current = next;
    panel.querySelector("[readonly]")?.remove();
    heading.textContent = next.updating ? "Update the book" : titleOf(next.passage);
    quote.textContent = next.text;
    quote.hidden = !next.text;
    words.hidden = Boolean(next.updating);
    note.textContent = next.updating ? "An agent rewrites the passages whose code has changed, and leaves the rest as it is." : "";
    choices();
    panel.hidden = false;
    ask.hidden = true;
    (next.updating ? go.firstChild : words).focus();
  }
  const close = () => {
    panel.hidden = true;
    ask.hidden = false;
    // The next question is about what the reader then has in view, not about this selection.
    getSelection().removeAllRanges();
    picked = { passage: null, text: "" };
    ask.textContent = "Ask about this";
    ask.focus();
  };
  ask.addEventListener("click", () => open({ passage: picked.text ? picked.passage : inView(), text: picked.text }));
  update.addEventListener("click", () => open({ passage: null, text: "", updating: true }));
  shut.addEventListener("click", close);
  addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    closeMeaning();
    if (!panel.hidden) close();
  });

  // Diagrams. index.html carries this rule itself, a chapter opened alone gets it before Mermaid
  // reads a diagram, whose text can name pictures elsewhere.
  if (alone) document.head.append(make("meta", { httpEquiv: "Content-Security-Policy", content: "img-src data: blob:; media-src 'none'; font-src data:; style-src 'unsafe-inline'" }));
  const drawings = [...main.querySelectorAll(".diagram")];
  if (window.mermaid && drawings.length) {
    const colour = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    mermaid.initialize({
      startOnLoad: false, securityLevel: "strict", theme: "base",
      themeVariables: {
        fontFamily: "system-ui, sans-serif", fontSize: "16px", background: colour("--card"), primaryColor: colour("--tint"),
        primaryBorderColor: colour("--red"), primaryTextColor: colour("--ink"), lineColor: colour("--soft"), textColor: colour("--ink"),
        secondaryColor: colour("--code"), tertiaryColor: colour("--bg"), noteBkgColor: colour("--code"), noteTextColor: colour("--ink"),
      },
    });
    (async () => {
      for (const [index, drawing] of drawings.entries()) {
        // A wide drawing is too small to read on a phone, so there it runs down the page.
        const text = innerWidth < 640 ? drawing.textContent.replace(/^(\s*(?:flowchart|graph)\s+)(?:LR|RL)/, "$1TB") : drawing.textContent;
        try {
          const { svg } = await mermaid.render(`drawing-${index}`, text.trim());
          drawing.innerHTML = svg;
          drawing.classList.add("drawn");
          // Shrunk below two thirds its words are too small to read, so then it scrolls sideways.
          const picture = drawing.firstElementChild;
          const wide = picture.viewBox.baseVal.width;
          if (wide > drawing.clientWidth * 1.5) picture.style.minWidth = `${wide * 0.75}px`;
        } catch (error) {
          document.getElementById(`ddrawing-${index}`)?.remove();
          drawing.before(make("p", { className: "stale" }, `This diagram could not be drawn: ${error.message.split("\n")[0]}`));
        }
      }
    })();
  }
})();
