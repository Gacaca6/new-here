// Shows the diary. Everything from a stranger's README goes in as text, never as HTML.
const main = document.querySelector("#main");
const HOME = "Gacaca6/new-here";

const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids.flat().filter((kid) => kid !== null && kid !== undefined && kid !== false));
  return node;
};
const load = async (path) => {
  for (let turn = 0; ; turn++) {
    try {
      const reply = await fetch(path, { cache: "no-cache" });
      if (!reply.ok) throw new Error(`${reply.status}`);
      return await reply.json();
    } catch (error) {
      if (turn === 2) throw error;
      await new Promise((done) => setTimeout(done, 600 * (turn + 1)));
    }
  }
};
const day = (when) => new Date(when).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
const spent = (seconds) => (seconds < 90 ? `${Math.max(1, Math.round(seconds))} s` : `${Math.round(seconds / 60)} min`);
const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const VERDICT = { clear: "Worked first time", fixed: "Fixed, and proven", stuck: "Needed help", stopped: "Couldn’t finish" };

function badge() {
  return el("h1", { className: "badge" }, el("b", {}, "HELLO"), el("span", {}, "my name is"), el("strong", {}, "New Here"));
}

function home(diary) {
  const visits = Object.values(diary).sort((a, b) => b.when.localeCompare(a.when));
  const ask = `https://github.com/${HOME}/issues/new?labels=try-mine&title=Try+mine&body=${encodeURIComponent("Please follow the README of this public project:\n\nhttps://github.com/")}`;
  const rows = visits.map((v) => {
    const [owner, name] = v.repo.split("/");
    return el("tr", {},
      el("td", { className: "hand" }, day(v.when)),
      el("td", {}, el("span", { className: "owner" }, owner), el("a", { href: `#/${v.repo}` }, name)),
      el("td", {}, v.promise),
      cell("Been here before?", "No", "hand"),
      cell("Got stuck:", v.gaps ? count(v.gaps, "time") : v.result === "stopped" ? "At the start" : "Never", "hand"),
      el("td", {}, el("span", { className: `mark ${v.result}` }, VERDICT[v.result])));
  });
  const total = visits.reduce((sum, v) => sum + v.visits, 0);
  main.replaceChildren(
    el("div", { className: "top" }, badge(),
      el("div", {},
        el("p", { className: "lead" }, "Every night is my first day on your project."),
        el("p", { className: "about" }, "I follow your README on a clean computer and type only what it says. Where I get stuck, a newcomer would too. I write the missing line, wipe the computer, and follow the corrected README from the top. If that works, I send you the fix. Then I forget everything."),
        el("a", { className: "ask", href: ask }, "Ask me to try yours"), " ", el("a", { className: "watch", href: "film.mp4" }, "Watch my first day (1 minute)"),
        el("small", {}, "This opens a request on GitHub. I read requests at night and answer there. Public projects only."))),
    el("section", { className: "sheet" },
      el("header", {}, el("h2", {}, "Visitors, please sign in"), el("p", {}, `${count(total, "visit")} to ${count(visits.length, "project")}. All by me.`)),
      el("table", { className: "log" },
        el("thead", {}, el("tr", {}, ["Date", "Visiting", "What the README promises", "Been here before?", "Got stuck", "How it ended"].map((t) => el("th", { scope: "col" }, t)))),
        el("tbody", {}, rows))),
    el("section", { className: "sheet" },
      el("header", {}, el("h2", {}, "My first day, in one minute")),
      el("video", { controls: true, preload: "none", poster: "film.jpg", src: "film.mp4", width: 1920, height: 1080, ariaLabel: "Film of a visit, with captions" })));
  document.title = "New Here";
}
const cell = (label, value, className) => {
  const td = el("td", {}, el("span", { className }, value));
  td.dataset.label = label;
  return td;
};

function visit(v, note) {
  const gaps = v.walk.gaps;
  main.replaceChildren(el("article", { className: "visit" },
    el("a", { className: "back", href: "#/" }, "Back to the sign-in sheet"),
    el("header", {},
      el("div", {},
        el("h1", {}, v.repo.split("/")[1]),
        el("p", { className: "promise" }, "The README promises: ", v.plan.promise),
        el("p", { className: "facts" }, el("a", { href: `https://github.com/${v.repo}/tree/${v.commit}` }, `${v.repo} at ${v.commit.slice(0, 7)}`), `, visited ${day(v.when)}. Took ${spent(v.seconds)} and ${count(v.calls, "question")} to an AI model.`)),
      el("p", { className: `stamp ${v.result}` }, VERDICT[v.result])),
    gaps.length
      ? el("section", { className: "part" }, el("h2", {}, `Where I got stuck: ${count(gaps.length, "place")}`), el("p", {}, "This is the README as it was. Blue lines are what I typed. The notes are mine."), paper(v))
      : el("section", { className: "part" }, el("h2", {}, v.result === "clear" ? "I never got stuck" : "I did not get far"), v.walk.why && el("p", {}, v.walk.why), paper(v)),
    el("section", { className: "part" }, el("h2", {}, v.proof?.walk ? "Two tries, two clean computers" : "My try"),
      el("div", { className: "tries" }, attempt("First try, with the README as it was", v.walk), v.proof?.walk && attempt("Second try, computer wiped, README corrected, no help allowed", v.proof.walk))),
    v.diff && correction(v)));
  document.title = `${v.repo.split("/")[1]}, visited by New Here`;
  if (note) main.focus({ preventScroll: true });
}

function paper(v) {
  const lines = v.before.replace(/\n$/, "").split("\n");
  const typed = new Set(v.plan.steps.flatMap((s) => Array.from({ length: s.end - s.line + 1 }, (_, i) => s.line + i)));
  const notes = new Map();
  for (const gap of v.walk.gaps) notes.set(gap.line, [...(notes.get(gap.line) ?? []), gap.why]);
  const near = (n) => [...typed, ...notes.keys()].some((line) => Math.abs(line - n) <= 3);
  const box = el("div", { className: "page" });
  let hidden = [];
  const flush = () => {
    if (!hidden.length) return;
    const rows = hidden;
    hidden = [];
    if (rows.length < 4) return box.append(...rows);
    const button = el("button", { className: "cut", type: "button" }, `Show ${rows.length} more lines`);
    button.addEventListener("click", () => button.replaceWith(...rows));
    box.append(button);
  };
  lines.forEach((text, index) => {
    const n = index + 1;
    const row = el("div", { className: `row${notes.has(n) ? " gap" : typed.has(n) ? " typed" : ""}` }, el("i", {}, String(n)), el("span", {}, text), (notes.get(n) ?? []).map((why) => el("p", { className: "note" }, why)));
    if (near(n)) { flush(); box.append(row); } else hidden.push(row);
  });
  flush();
  return box;
}

function attempt(title, walk) {
  const items = walk.events.map((e) => {
    const ok = e.kind === "visit" ? e.code >= 200 && e.code < 400 : e.code === 0 || (e.code === null && e.ports?.length);
    const helped = e.by === "helper";
    const what = { install: `Installed ${e.text}`, visit: `Opened ${e.text}` }[e.kind];
    const who = helped ? "Not in the README. A helper told me."
      : e.kind === "code" ? "From GitHub’s green Code button."
      : e.kind === "install" ? "The README says I need it."
      : e.kind === "visit" && ok && e.output ? `The page says “${e.output}”.` : "";
    return el("li", { className: helped ? "help" : "" },
      el("b", { className: ok ? "clear" : "stuck", ariaLabel: ok ? "worked" : "did not work", role: "img" }, ok ? "✓" : "✗"),
      what ? el("span", {}, what) : el("code", {}, e.text),
      el("time", {}, e.seconds ? spent(e.seconds) : ""),
      who && el("span", { className: "who" }, who),
      !ok && e.output && el("details", {}, el("summary", {}, "What the computer said"), el("pre", { tabIndex: 0 }, e.output)));
  });
  const end = { clear: "Got to the end without help.", helped: "Got to the end, with help.", stopped: walk.why || "Stopped here." }[walk.outcome];
  return el("div", { className: "try" }, el("h3", {}, title), el("ol", {}, items), el("p", { className: "end" }, `${end} ${spent(walk.seconds)}.`));
}

function correction(v) {
  const proven = v.proof?.passed;
  const lines = v.diff.split("\n").slice(2).map((line) => el("span", { className: { "+": "add", "-": "del", "@": "at" }[line[0]] ?? "" }, line || " "));
  const button = el("button", { type: "button" }, "Copy the corrected README");
  button.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(v.after); button.textContent = "Copied"; } catch { button.textContent = "Your browser blocked copying"; }
    setTimeout(() => (button.textContent = "Copy the corrected README"), 2500);
  });
  return el("section", { className: "part" }, el("h2", {}, proven ? "The correction that worked" : "A correction I could not prove"),
    el("p", {}, v.summary, proven ? " Every command added here ran on the clean computer first." : " I followed it on a clean computer and still got stuck, so I did not send it."),
    el("pre", { className: "diff" }, lines),
    el("p", { className: "act" }, proven && button, v.pull_request && el("a", { href: v.pull_request }, "See the pull request")));
}

let diary;
async function show() {
  const repo = decodeURIComponent(location.hash.replace(/^#\/?/, ""));
  try {
    diary ??= await load("data/latest.json");
    if (!repo) home(diary);
    else if (!Object.hasOwn(diary, repo)) main.replaceChildren(el("h1", {}, "I don’t remember that one"), el("p", { className: "about" }, "But then I wouldn’t. ", el("a", { href: "#/" }, "See the projects in the diary")));
    else visit(await load(`data/visits/${encodeURIComponent(diary[repo].file)}`), true);
    scrollTo(0, 0);
  } catch {
    const retry = el("button", { type: "button" }, "Try again");
    retry.addEventListener("click", show);
    main.replaceChildren(el("h1", {}, "The diary did not open"), el("p", { className: "about" }, "The connection may have dropped."), el("p", { className: "act" }, retry));
  }
}
addEventListener("hashchange", show);
show();
