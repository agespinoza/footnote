import { LANGUAGES, MESSAGES } from "./messages.js";

const $ = (id) => document.getElementById(id);
let language = pickLanguage();
let documents = [];
let latest = 0; // number of the newest question, so that a slow old reply is ignored

/** The address wins, then the last choice, then English. */
function pickLanguage() {
  const wanted = new URLSearchParams(location.search).get("lang") ?? localStorage.getItem("language");
  return Object.hasOwn(MESSAGES, wanted ?? "") ? wanted : "en";
}

const text = (key) => MESSAGES[language][key];

/** Create an element. Text is always set as text, never as HTML. */
function element(tag, properties = {}, ...children) {
  const node = Object.assign(document.createElement(tag), properties);
  node.append(...children);
  return node;
}

function showPage() {
  document.documentElement.lang = language === "zh" ? "zh-Hans" : language;
  document.title = `Footnote · ${text("title")}`;
  for (const node of document.querySelectorAll("[data-text]")) node.textContent = text(node.dataset.text);
  for (const node of document.querySelectorAll("[data-label]")) node.ariaLabel = text(node.dataset.label);
  $("examples").replaceChildren(
    ...text("examples").map((question) => {
      const button = element("button", { type: "button", textContent: question });
      button.addEventListener("click", () => {
        $("question").value = question;
        ask(question);
      });
      return element("li", {}, button);
    }),
  );
  showDocuments();
}

function showDocuments() {
  const date = new Intl.DateTimeFormat(document.documentElement.lang, { dateStyle: "long", timeZone: "UTC" });
  $("documents").replaceChildren(
    ...documents.map((item) =>
      element(
        "li",
        {},
        element("a", { href: item.url, textContent: `${text("names")[item.name]} (${item.citation})` }),
        ` · ${text("asOf")} ${date.format(new Date(item.as_of))}`,
      ),
    ),
  );
}

async function ask(question) {
  const number = ++latest;
  setBusy(true);
  $("result").replaceChildren(element("p", { textContent: text("searching") }));
  let content;
  try {
    const response = await fetch("api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, language }),
    });
    if (response.ok) content = answerContent(question, await response.json());
    else content = [element("p", { textContent: text(response.status === 429 ? "limit" : "error") })];
  } catch {
    content = [element("p", { textContent: text("error") })];
  }
  if (number !== latest) return;
  $("result").replaceChildren(...content);
  setBusy(false);
}

function setBusy(busy) {
  for (const button of document.querySelectorAll("main button")) button.disabled = busy;
}

function answerContent(question, answer) {
  const heading = element("h2", { textContent: question });
  if (!answer.found) return [heading, element("p", { textContent: text("notFound") })];
  const items = answer.statements.map((statement) =>
    element(
      "li",
      {},
      element("div", { textContent: statement.text }),
      element("blockquote", { lang: "en", textContent: statement.quote }),
      element(
        "div",
        { className: "source" },
        element("a", { href: statement.url, textContent: statement.citation }),
        " · ",
        element("span", { lang: "en", textContent: statement.heading }),
      ),
      element(
        "details",
        {},
        element("summary", { textContent: text("inContext") }),
        element("div", { className: "passage", lang: "en" }, ...highlight(statement.passage, statement.quote)),
      ),
    ),
  );
  return [heading, element("ol", {}, ...items)];
}

/** Mark the quote inside its passage. A quote with "..." is marked piece by piece. */
function highlight(passage, quote) {
  const parts = [];
  let rest = passage;
  for (const piece of quote.split(/\.{3,}|…/).map((p) => p.trim()).filter(Boolean)) {
    const pattern = piece
      .replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
      .replace(/\s+/g, "\\s+")
      .replace(/["“”]/g, "[\"“”]")
      .replace(/['‘’]/g, "['‘’]");
    const match = rest.match(new RegExp(pattern, "i"));
    if (!match) continue;
    parts.push(rest.slice(0, match.index), element("mark", { textContent: match[0] }));
    rest = rest.slice(match.index + match[0].length);
  }
  return [...parts, rest];
}

$("language").append(...Object.entries(LANGUAGES).map(([code, name]) => new Option(name, code)));
$("language").value = language;
$("language").addEventListener("change", (event) => {
  language = event.target.value;
  localStorage.setItem("language", language);
  const address = new URL(location.href);
  address.searchParams.set("lang", language);
  history.replaceState(null, "", address);
  latest++; // the answer on screen was in the old language
  setBusy(false);
  $("result").replaceChildren();
  $("question").value = "";
  showPage();
});
$("form").addEventListener("submit", (event) => {
  event.preventDefault();
  ask($("question").value.trim());
});

showPage();
fetch("api/documents")
  .then((response) => response.json())
  .then((list) => {
    documents = list;
    showDocuments();
  });
