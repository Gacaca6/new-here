# New Here

**An agent that follows your README on a clean computer, finds where a newcomer gets stuck, and proves the fix.**

[Open the diary](https://gacaca6.github.io/new-here/) · [Watch the one-minute film](https://gacaca6.github.io/new-here/film.mp4) · [Ask it to try your project](https://github.com/Gacaca6/new-here/issues/new?template=try-mine.md)

You can't test your own README. You already have the tools, the folder and the settings, so every step works for you. A newcomer gets one chance, and most of them leave without telling you what broke.

Most agents are proud of what they remember. This one has the opposite talent. Every night is its first day on your project:

1. It reads your README and picks the shortest path to seeing the project work.
2. It types those commands, and only those, on a clean Ubuntu computer.
3. When a step fails, a helper may get it moving again. Every rescue is written down as a gap in the README.
4. It writes the missing line, **wipes the computer, and follows the corrected README from the top with no help**.
5. Only if that works does it send a pull request. Then it forgets everything.

## Why you can trust the result

An AI model reads the page and writes the sentences. Code keeps it honest:

- **The model can point, but it can't type.** To choose the steps it may only answer with the numbers of commands that are on the page. Any other answer is refused, so it can't quietly fix your README in its head.
- **A gap counts only if the rescue worked.** Ideas that fail are thrown away.
- **Every command in a fix has already run** on the clean computer. An edit with any other command is refused. So is a big edit: 24 lines added and 10 removed at most.
- **A fix is proven or it isn't sent.** The second try gets no helper.

## How it runs on Sprites

| Sprite | Job |
|---|---|
| `new-here` | Remembers. Keeps the diary, asks the model, talks to GitHub. Asleep except at night. |
| `newcomer` | Forgets. Its disk is ephemeral, so each cold stop throws everything away and each start comes from a clean checkpoint. It is back in about five seconds. |

- `new-here` starts, stops and types on `newcomer` through **service grants**. There is no Fly.io token on either computer.
- GitHub and OpenRouter are **connectors**. Their keys stay outside both computers, and `newcomer`, which runs strangers' code, can't reach them.
- An **automation** wakes `new-here` every night and lets it sleep again.

## Try the code

The tests need Python 3.12 or newer and nothing else. On Linux they also drive a real terminal in a temporary folder.

```bash
git clone https://github.com/Gacaca6/new-here.git
cd new-here
python3 -m unittest discover -s tests
```

## Run your own

<details>
<summary>Five steps, about ten minutes, on a Fly.io account</summary>

1. Make the two computers. `ORG` is your Fly.io organisation. Run `ssh ORG@sprites.dev docs` for the exact options.
   - `new-here`: the default image, with the label `notebook`.
   - `newcomer`: Ubuntu 24.04 with git and curl, a user called `sam` who may use `sudo`, an ephemeral disk, and the label `newcomer`.
2. Allow the first to use the second. Make three service grants, `sprite.exec`, `sprite.start` and `sprite.stop`, each from the label `notebook` to the label `newcomer`.
3. Connect GitHub and OpenRouter in the Fly.io dashboard. Limit both to names that start with `new-here`.
4. Put your public projects in `projects.json`, then copy this folder over with `./copy.sh ORG`.
5. Run `python3 -m newhere visit OWNER/REPO`, then schedule `python3 -m newhere night`.

</details>

## Limits

- It uses free models, 50 questions a day. That is about ten projects a night.
- The clean computer has no screen, no Docker and no graphics card. It stops at steps that need a person, such as getting an API key, and says so.
- "It worked" means the last step ran without an error and, for a website, the page answered. It doesn't judge whether the project is good.
- It opens pull requests only on its owner's projects. Everyone else asks first and gets the answer as a comment.
- It refuses private projects, because the diary is public.

## Others who care about this

[greenhorn](https://github.com/arxja/greenhorn) sends an agent through a README in a sandbox and reports the friction. [agent-ready](https://github.com/zhannur/agent-ready) checks whether a repository is ready for coding agents. New Here adds the part after the report: the fix, and the proof on a second clean computer.

Built for [Fly.io Hack-mas](https://fly.io/hackmas/) 2026 with Claude Code. [MIT licence](LICENSE).
