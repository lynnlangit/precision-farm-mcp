# Precision Farm MCP — A Guide for Farmers

How to try the tool on your laptop with example data, then point it at your
own farm's records. You paste three lines into a terminal (explained
below); the rest is in your browser. No programming is needed. Stuck? See [Troubleshooting](#troubleshooting).

**In this guide:** [What is this?](#what-is-this) ·
[What you'll need](#what-youll-need) ·
[Step 1: Finish setup in the browser](#step-1-finish-setup-in-the-browser) ·
[Using the app](#using-the-app) ·
[Step 2: Load your own farm's data](#step-2-load-your-own-farms-data) ·
[Troubleshooting](#troubleshooting)

## What is this?

Ask a plain-English question about your farm's records (costs, yields,
profit) and get an answer worked out from your own files, never a guess or
a prediction.

> **You ask:** "Was the north eighty a bad field or just a bad year?"
>
> **Calculated from your records:** "N 80 had a bad year, not a bad field:
> 2018 was a clear outlier, and its median profit across 10 recorded
> seasons was $62.81/ac."
>
> **Added by the AI, then checked:** "The data indicates that 2018 was an
> unusually poor year for profit on N 80 compared to other seasons."

It knew "north eighty" means the field your maps call "N 80" because you
confirmed that once, in Step 1.

| Promise | How |
|---|---|
| Your data stays on your laptop | Nothing is sent to a server or the internet. [ARCHITECTURE.md](ARCHITECTURE.md) and [VERIFICATION.md](VERIFICATION.md) show how that's enforced and tested |
| The AI never does the numbers | A small local AI model only turns your question into a lookup, and may add one sentence, shown only if it passes every check |
| It only looks back | v1 doesn't predict yield, recommend what to plant, or read satellite or drone images |

## What you'll need

Three things, once. They use a **terminal**: a plain window where you type
(or paste) an instruction for the computer and press Enter. You'll paste
three lines. Everything after that happens in your web browser, which
explains each step as you go.

Pick your computer:

<details open>
<summary><strong>Mac</strong></summary>

1. **Get the project.** On the project's GitHub page, click the green
   **Code** button, then **Download ZIP**. Open your **Downloads** folder
   and double-click the ZIP file: a folder called `precision-farm-mcp-main`
   appears. Drag it somewhere you'll remember, such as **Documents**.
2. **Open the Terminal app.** Hold <kbd>⌘ Command</kbd> and press
   <kbd>Space</kbd>, type **Terminal**, press <kbd>Return</kbd>.
3. **Install uv** (it runs the program). Copy this line, click in the
   Terminal window, press <kbd>⌘ Command</kbd> + <kbd>V</kbd> to paste it,
   then press <kbd>Return</kbd>:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   When it finishes, close the Terminal window and open a new one (step 2
   again).
4. **Go to the project folder.** Type `cd` and a space, drag the
   `precision-farm-mcp-main` folder from Finder onto the Terminal window,
   then press <kbd>Return</kbd>.
5. **Open the app.** Paste this and press <kbd>Return</kbd>:

   ```bash
   uv run --project web farm-web
   ```

   The first time takes a minute or two. Then a page opens in your web
   browser. Leave the Terminal window open while you use it.

</details>

<details>
<summary><strong>Windows</strong></summary>

1. **Get the project.** On the project's GitHub page, click the green
   **Code** button, then **Download ZIP**. Open your **Downloads** folder,
   right-click the ZIP file and choose **Extract All**, then **Extract**. A
   folder called `precision-farm-mcp-main` appears. Move it somewhere you'll
   remember, such as **Documents**.
2. **Open PowerShell** (Windows' terminal). Click **Start**, type
   **PowerShell**, press <kbd>Enter</kbd>.
3. **Install uv** (it runs the program). Copy this line, right-click inside
   the PowerShell window to paste it, then press <kbd>Enter</kbd>:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

   When it finishes, close PowerShell and open it again (step 2 again).
4. **Go to the project folder.** Type `cd` and a space, drag the
   `precision-farm-mcp-main` folder from File Explorer onto the PowerShell
   window, then press <kbd>Enter</kbd>.
5. **Open the app.** Paste this and press <kbd>Enter</kbd>:

   ```powershell
   uv run --project web farm-web
   ```

   The first time takes a minute or two. Then a page opens in your web
   browser. Leave PowerShell open while you use it. (Tested on Mac and
   Linux; Windows should work but hasn't been tried.)

</details>

<details>
<summary><strong>Linux</strong></summary>

1. **Get the project.** On the project's GitHub page, click the green
   **Code** button, then **Download ZIP**, and unzip it (usually: right-click
   the file, **Extract Here**). A folder called `precision-farm-mcp-main`
   appears.
2. **Open the Terminal app.** On most computers: <kbd>Ctrl</kbd> +
   <kbd>Alt</kbd> + <kbd>T</kbd>.
3. **Install uv** (it runs the program). Copy this line, click in the
   Terminal window, press <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>V</kbd>
   to paste it, then press <kbd>Enter</kbd>:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   When it finishes, close the Terminal and open a new one.
4. **Go to the project folder.** Type `cd` and a space, drag the
   `precision-farm-mcp-main` folder onto the Terminal window, then press
   <kbd>Enter</kbd>.
5. **Open the app.** Paste this and press <kbd>Enter</kbd>:

   ```bash
   uv run --project web farm-web
   ```

   The first time takes a minute or two. Then a page opens in your web
   browser. Leave the Terminal open while you use it.

</details>

Comfortable with git? `git clone https://github.com/lynnlangit/precision-farm-mcp.git`
works instead of the ZIP, and makes updates easier.

To open the app again another day, the easiest way is the desktop icon:
click **Add a desktop icon** at the bottom of the setup page, then next
time double-click **Precision Farm** on your desktop (on Linux, it's also in
your apps list). A window with text opens first; leave it open while you
use the app. Double-clicking it again while the app is open just brings the
page back. Or repeat steps 2, 4 and 5: the page shows how, with the exact
lines to copy, under **How to open Precision Farm again next time**.

## Step 1: Finish setup in the browser

The first time, the app opens on **Set up Precision Farm**: five steps,
a progress bar ("3 of 5 done"), and one button for whatever is next. The
Before each download, the page checks there's enough free space (if not,
it says how much to free up, with **Check again**), and warns if the
laptop has little memory or no internet connection. The
step you're on also opens **Step-by-step help**: plain instructions for
your kind of computer (Mac, Windows or Linux, picked automatically), with a
**Copy** button beside anything to paste. A
step that's running shows a spinner and how long it's taken; one that
fails says why and offers **Try again**.

| Step | What happens |
|---|---|
| Install uv and open this page | Already done |
| Install the tools | Click **Install the tools**. It downloads what Precision Farm needs (everything except Ollama and its model), once, into the Precision Farm folder. Needs the internet; about a minute |
| Start Ollama | Ollama runs the AI model on your laptop. If it isn't installed, the step links to [ollama.com/download](https://ollama.com/download): install it, then click **I've installed Ollama**. If it's installed but not running, **Start Ollama** starts it |
| Download the AI model | `gemma3:4b`, about 3.3 GB, once, with a progress bar and about how long is left. Needs about 4 GB free; works best with 8 GB of memory or more. You can carry on with the next steps while it downloads |
| Get the example farm ready | Nothing to click: as soon as the tools are installed it makes Farm 1's example records and starts the tools that look things up in them. No internet needed. About a minute the first time, seconds after that |

Then **Start asking**, with Farm 1. Next time, the app opens straight onto the question
box. If something stops working later (Ollama isn't running, say), setup
comes back and shows only what needs doing.

The two example farms:

| Farm | Records | Folder |
|---|---|---|
| **Farm 1** | Clean | `data/synthetic-clean/` |
| **Farm 2** | Messy, like real ones: misspelled field names, a field split in two, a spreadsheet column that changes meaning one year | `data/synthetic/` |

Both are the same farm with the same true profits; only the record keeping
differs.

### Optional: see how messy records are onboarded (Farm 2)

Setup only makes Farm 1. To add Farm 2, click **Optional: See how messy
records are onboarded** when setup finishes, or **Farm 2 · messy records (See how they're
onboarded)** under **Whose records?** in the app. It takes about
two minutes: the page makes Farm 2's records, then asks 14 quick questions
about what it can't be sure of, one at a time. This is the only time the
tool asks you anything, and it's what loading your own records looks like.
Each question shows its best guess, for example:

> **'north eighty' in the 2017 cost ledger: which field is it?**
> Best guess from the records: **N 80**

Click **Yes** for every question except one. **The example data includes
one wrong guess on purpose**, to show the tool asks rather than guesses:

> **'Hom Corner' in the 2023 cost ledger: which field is it?**
> Best guess from the records: **Section Corner**
> ⚠ 2 fields are this size that year, so the acres can't tell them apart.

"Hom Corner" means Home Quarter: pick **Home Quarter** under "No, it's:".
Clicking **None of these** (or **No** on any question) stops without
guessing; your other answers are kept, and **Start again** asks only
what's left.

On your own data, the ⚠ line is the warning sign: the tool can't tell two
fields apart and needs you to say which.

When the questions are done, **Ask Farm 2's records** opens the app on
Farm 2. Ask it the same questions as Farm 1: its checks catch the mistakes.

Prefer the terminal? Every step has a command in
[DEVELOPER.md](DEVELOPER.md#setup-from-the-terminal), and
`uv run --project host farm-preflight` checks both farms.

## Using the app

```bash
uv run --project web farm-web
```

Or double-click the **Precision Farm** desktop icon. A browser tab opens at
`http://127.0.0.1:7860` (the first time, on setup: see Step 1). "Prerequisites loaded: 4 of 4" at the bottom (6 of 6 with Farm 2)
means Ollama, the model and the farms are ready (click it for the list).

![The web app answering "Was the Marginal Eighty a bad field or just a bad year?" for Farm 1](images/farm-web-answer.png)

| To | Do this |
|---|---|
| Pick the records | **Whose records?** Farm 1 or Farm 2. Switching asks the same question again, so you can compare. The first switch to Farm 2 takes a few seconds |
| Ask | Type a question, then **Enter** or **Ask my records** (Shift+Enter for a new line). The button reads "Looking it up..." and the box locks until the answer arrives, so a question is never sent twice |
| Use an example | Open **Example questions (5 types)**, pick a type, tap a question |
| Ask a follow-up | Type "What about East 80?" or "And in 2023?", or tap an **Ask next** button. **Talking about:** shows the field, season and question it answered. Every follow-up is looked up and checked from scratch |
| Start over | **↺ New subject** on the Talking about line forgets the field and year and clears the answer |

Each answer has labelled parts:

| Part | What it is |
|---|---|
| **Calculated from your records** (green) | Plain arithmetic on your files, written by code. Always first |
| **Added by the AI, then checked** (blue) | At most one AI sentence, one try, shown only if it passes all 9 checks |
| **AI sentence withheld** | The sentence failed a check. **See what it wrote** shows what it tried to say and which check stopped it; **How we checked it** opens by itself |
| **How we checked it** | The 9 checks, folded to a summary such as "All 9 passed" |
| **The numbers behind it** | The exact figures, and **Where it came from**: the lookup used and **Show the records**, every file, tab and row behind the answer, so you can check it by hand ([how](YOUR_RECORDS.md#show-the-records-behind-an-answer)) |

![Below the answer, opened: How we checked it (all 9 checks passed) and The numbers behind it (the figures and where they came from)](images/farm-web-checks.png)

**Two questions worth trying:**

| Question | What it shows |
|---|---|
| "Does the seed cost on Sheyenne Bottom in 2022 look right?" on Farm 1, then Farm 2 | Farm 1 says the costs are in line; Farm 2 catches the mistyped seed cost |
| Example questions → **Bad field or bad year?** → "Was East 80 a bad field or just a bad year?" | The AI often adds that 2020's loss was due to unusual weather. Your records show 2020 was a bad year, not why, so that sentence is withheld (what the AI writes can vary by computer) |

[EVAL_QUESTIONS.md](EVAL_QUESTIONS.md) lists fifteen questions, each with
its known-right answer, to check the tool against before trusting it with
your own records.

**Good to know**

- The app runs only on this laptop: no public link, no usage data. Every
  question is written to `data/audit.jsonl` on your laptop.
- **Question flow** (link at the bottom of the page) maps where your
  questions went: how many the AI understood, which records were looked up,
  how many AI sentences were shown or withheld, and which check stopped
  them. Click a circle for details. Pick one run of the app or all time. A
  green "Log intact" line means no entry was edited since it was written.
- To let others on the same Wi-Fi use it, start it with
  `uv run --project web farm-web --lan`, and only on a network you trust.
- The app keeps its lookup servers running between questions. Restart it
  after regenerating data or re-running `farm-ingest`.
- The same question works in the terminal:
  `uv run --project host farm-cli "was the north eighty a bad field or a bad year"`.
  The terminal adds a "Therefore:" line the web app leaves out.

## Step 2: Load your own farm's data

**Read this whole section first.** v1 expects your records in the same
layout as the example data, and reformatting them is the fiddliest part. If
you know a tech-savvy friend, agronomist or ag-tech consultant, ask for a
hand the first time.

1. Put your files in `data/synthetic/`, in place of Farm 2's. Every file
   name and column heading you need is in
   **[YOUR_RECORDS.md](YOUR_RECORDS.md#the-files-you-need-for-your-own-farm)**.
   Headings must match exactly; when one is unclear, open the same file in
   `data/synthetic-clean/`.
2. For a clean start, delete `data/confirmed_mappings.json` and
   `data/audit.jsonl` (your confirmations and the question log). Both are
   recreated.
3. Start the app (or restart it): `uv run --project web farm-web`, then
   click **Farm 2 · messy records (See how they're onboarded)**. It asks about
   your field names and columns, once. Then ask away. (In the terminal,
   `uv run --project host farm-ingest` asks the same questions.)

When you add a new season later, it only asks about what's new.

## Troubleshooting

| What you see | What to do |
|---|---|
| The browser tab didn't open, or can't connect | Check the terminal running `farm-web` is still open, then go to `http://127.0.0.1:7860` yourself. If another program uses that port, add `--port 7861` |
| A "confirmation_required" refusal | Some of the records' questions haven't been answered, or the data changed since. Restart `farm-web` and open the Farm 2 walk-through: it asks what's left |
| A plain refusal instead of an answer | By design: the tool refuses rather than guesses (an unknown field name, a season outside your records, a prediction or recommendation). Check the field name and season match your data, or rephrase |
| "Couldn't reach the local model" | A setup problem, not your question: Ollama isn't running or the model isn't pulled. Reload the page: setup shows what's missing |
| A whole season missing, or numbers that don't add up | Compare your file names and column headings with `data/synthetic-clean/`; a misnamed file or column is the usual cause |

## Where to go next

| Read | For |
|---|---|
| [YOUR_RECORDS.md](YOUR_RECORDS.md) | Where each number comes from, and how to check one by hand |
| [EVAL_QUESTIONS.md](EVAL_QUESTIONS.md) | Fifteen questions with known-right answers |
| [README](../README.md#start-here) | Every other doc |
