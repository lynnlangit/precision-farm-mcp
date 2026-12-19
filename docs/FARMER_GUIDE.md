# Precision Farm MCP — A Guide for Farmers

How to try the tool on your laptop with example data, then point it at your
own farm's records. No programming is needed. Stuck? See [Troubleshooting](#troubleshooting).

**In this guide:** [What is this?](#what-is-this) ·
[Step 1: Open the setup screen](#step-1-open-the-setup-screen) ·
[Step 2: Let the setup screen do the rest](#step-2-let-the-setup-screen-do-the-rest) ·
[Using the app](#using-the-app) ·
[Step 3: Load your own farm's data](#step-3-load-your-own-farms-data) ·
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

It knew "north eighty" means the field your maps call "N 80" because that
was confirmed once, when the records were loaded.

| Promise | How |
|---|---|
| Your data stays on your laptop | Nothing is sent to a server or the internet. [ARCHITECTURE.md](ARCHITECTURE.md) and [VERIFICATION.md](VERIFICATION.md) show how that's enforced and tested |
| The AI never does the numbers | A small local AI model only turns your question into a lookup, and may add one sentence, shown only if it passes every check |
| It only looks back | v1 doesn't predict yield, recommend what to plant, or read satellite or drone images |

## Step 1: Open the setup screen

**This is the only part that uses a terminal.** When your web browser shows
a page called **Set up Precision Farm**, this step is done, and that page
takes care of everything else.

A terminal is a plain window where you paste an instruction for the
computer and press Enter. You'll paste two lines and drag in one folder.
About 5 minutes.

**Before you start:** a laptop (Mac, Windows or Linux) connected to the
internet, with about 6 GB of free space. 8 GB of memory or more works best.

Pick your computer:

<details open>
<summary><strong>Mac</strong></summary>

1. **Download Precision Farm.** On the project's GitHub page, click the
   green **Code** button, then **Download ZIP**. Open your **Downloads**
   folder. If you see a folder called `precision-farm-mcp-main`, good; if
   you see a ZIP file, double-click it first. Drag the folder somewhere
   you'll remember, such as **Documents**.
2. **Open the Terminal app.** Hold <kbd>⌘ Command</kbd> and press
   <kbd>Space</kbd>, type **Terminal**, press <kbd>Return</kbd>. A plain
   window with some text and a blinking cursor opens.
3. **Install uv** (the program that runs Precision Farm). Copy this line,
   click in the Terminal window, press <kbd>⌘ Command</kbd> + <kbd>V</kbd>
   to paste it, then press <kbd>Return</kbd>:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   Wait until it says it's installed and the cursor comes back.
4. **Close the Terminal window and open a new one** (step 2 again). The new
   window is the one that knows about uv.
5. **Go to the Precision Farm folder.** Type `cd` and a space (don't press
   Return yet). Then drag the `precision-farm-mcp-main` folder from Finder
   onto the Terminal window: its location appears after `cd `. Now press
   <kbd>Return</kbd>.
6. **Open the setup screen.** Paste this and press <kbd>Return</kbd>:

   ```bash
   uv run --project web farm-web
   ```

   The first time, text scrolls by for a minute or two while it gets ready.
   Then your web browser opens on **Set up Precision Farm**. Leave the
   Terminal window open (you can move it out of the way): closing it closes
   Precision Farm.

</details>

<details>
<summary><strong>Windows</strong></summary>

1. **Download Precision Farm.** On the project's GitHub page, click the
   green **Code** button, then **Download ZIP**. Open your **Downloads**
   folder, right-click the ZIP file, choose **Extract All**, then
   **Extract**. A folder called `precision-farm-mcp-main` appears. Move it
   somewhere you'll remember, such as **Documents**.
2. **Open PowerShell** (Windows' terminal). Click **Start**, type
   **PowerShell**, press <kbd>Enter</kbd>. A plain blue or black window
   opens.
3. **Install uv** (the program that runs Precision Farm). Copy this line,
   right-click inside the PowerShell window to paste it, then press
   <kbd>Enter</kbd>:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

   Wait until it says it's installed and the cursor comes back.
4. **Close PowerShell and open it again** (step 2 again). The new window is
   the one that knows about uv.
5. **Go to the Precision Farm folder.** Type `cd` and a space (don't press
   Enter yet). Then drag the `precision-farm-mcp-main` folder from File
   Explorer onto the PowerShell window: its location appears after `cd `.
   Now press <kbd>Enter</kbd>.
6. **Open the setup screen.** Paste this and press <kbd>Enter</kbd>:

   ```powershell
   uv run --project web farm-web
   ```

   The first time, text scrolls by for a minute or two while it gets ready.
   Then your web browser opens on **Set up Precision Farm**. Leave
   PowerShell open (you can minimise it): closing it closes Precision Farm.
   (Tested on Mac and Linux; Windows should work but hasn't been tried.)

</details>

<details>
<summary><strong>Linux</strong></summary>

1. **Download Precision Farm.** On the project's GitHub page, click the
   green **Code** button, then **Download ZIP**, and unzip it (usually:
   right-click the file, **Extract Here**). A folder called
   `precision-farm-mcp-main` appears.
2. **Open the Terminal app.** On most computers: <kbd>Ctrl</kbd> +
   <kbd>Alt</kbd> + <kbd>T</kbd>.
3. **Install uv** (the program that runs Precision Farm). Copy this line,
   click in the Terminal window, press <kbd>Ctrl</kbd> + <kbd>Shift</kbd> +
   <kbd>V</kbd> to paste it, then press <kbd>Enter</kbd>:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   Wait until it says it's installed and the cursor comes back.
4. **Close the Terminal and open a new one** (step 2 again). The new window
   is the one that knows about uv.
5. **Go to the Precision Farm folder.** Type `cd` and a space (don't press
   Enter yet). Then drag the `precision-farm-mcp-main` folder onto the
   Terminal window: its location appears after `cd `. Now press
   <kbd>Enter</kbd>.
6. **Open the setup screen.** Paste this and press <kbd>Enter</kbd>:

   ```bash
   uv run --project web farm-web
   ```

   The first time, text scrolls by for a minute or two while it gets ready.
   Then your web browser opens on **Set up Precision Farm**. Leave the
   Terminal open: closing it closes Precision Farm.

</details>

**The setup screen didn't appear?**

| The terminal says | What to do |
|---|---|
| `command not found: uv`, or "uv is not recognized" | The window was opened before uv was installed. Close it, open a new one, then do steps 5 and 6 again |
| "No such file or directory", or something about `web` not found | It's looking in the wrong folder. Do step 5 again, dragging the folder that has `README.md` and a `web` folder inside it (unzipping sometimes makes a folder inside a folder: drag the inner one) |
| "Running on local URL: http://127.0.0.1:7860", but no page opened | Open your web browser yourself and go to **http://127.0.0.1:7860** |
| "Precision Farm is already open" | It was already running; your browser opens on it |
| Anything else | Copy the last few lines and send them to whoever is helping you |

Comfortable with git? `git clone https://github.com/lynnlangit/precision-farm-mcp.git`
works instead of the ZIP, and makes updates easier.

## Step 2: Let the setup screen do the rest

From here, follow the page. It shows each step in turn, how far along you
are ("3 of 5 done"), and one button for whatever is next. The step you're
on opens **Step-by-step help** for your kind of computer, with a **Copy**
button beside anything to paste. A step that's running shows a spinner and
how long it's taken; one that fails says why and offers **Try again**.
Before each download, the page checks there's enough free space (if not, it
says how much to free up, with **Check again**), and warns if the laptop
has little memory or no internet connection.

What the steps do, for reference:

| Step | What happens |
|---|---|
| Install uv and open this page | Done in Step 1 |
| Install the tools | Click **Install the tools**. It downloads what Precision Farm needs (everything except Ollama and its model), once, into the Precision Farm folder. About a minute |
| Start Ollama | Ollama runs the AI model on your laptop. If it isn't installed, the step links to [ollama.com/download](https://ollama.com/download): install it, then click **I've installed Ollama**. If it's installed but not running, **Start Ollama** starts it |
| Download the AI model | `gemma3:4b`, about 3.3 GB, once, with a progress bar and about how long is left. You can carry on with the next steps while it downloads |
| Get the example farm ready | Nothing to click: once the tools are installed, it makes Farm 1A's example records and starts the tools that look things up in them, then makes Farm 2 the same way in the background. No internet needed |

When it says **Setup complete**, click **Start asking**. Next time, the app
opens straight onto the question box. If something stops working later
(Ollama isn't running, say), setup comes back and shows only what needs
doing.

**Opening it again another day:** at the bottom of the setup screen, click
**Add a desktop icon** (missed it? the same button is at the bottom of the
main page). Next time, double-click **Precision Farm** on your desktop (on
Linux, it's also in your apps list). A small window opens first and says
"Precision Farm is open in your browser"; leave it open while you use the
app, and close it to stop. Without the icon, repeat steps
2, 5 and 6 of Step 1 (skip installing uv: that's once). The setup screen
also shows how, under **How to open Precision Farm again next time**.

The three example farms:

| Farm | Records | Folder |
|---|---|---|
| **Farm 1A** | Clean | `data/synthetic-clean/` |
| **Farm 1B** | Messy, like real ones: misspelled field names, a field split in two, a spreadsheet column that changes meaning one year | `data/synthetic/` |
| **Farm 2 · Johnson Farm** | Clean, for a different farm near Minot: 8 fields of spring wheat, canola and soybeans, 2018-2025 | `data/johnson/` |

Farm 1A and Farm 1B are the same farm with the same true profits; only the
record keeping differs. Farm 2 is a different farm with its own fields,
map and numbers, so the same question gets a different answer there, or
"no field by that name". That's how you can tell the answers come from the
records. Setup makes Farm 1A and Farm 2 by itself.

### Optional: see how messy records are onboarded (Farm 1B)

Setup doesn't make Farm 1B. To add it, click **Optional: See how messy
records are onboarded** when setup finishes, or **Farm 1B · messy records (see how they're
onboarded)** beside Farm 1A in the app's top bar. It takes about
two minutes: the page makes Farm 1B's records, then asks 14 quick questions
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

When the questions are done, **Ask Farm 1B's records** opens the app on
Farm 1B. Ask it the same questions as Farm 1A: its checks catch the mistakes.

Prefer the terminal? Every step has a command in
[DEVELOPER.md](DEVELOPER.md#setup-from-the-terminal).

## Using the app

```bash
uv run --project web farm-web
```

Or double-click the **Precision Farm** desktop icon. A browser tab opens at
`http://127.0.0.1:7860` (the first time, on setup: see Step 2). "Prerequisites loaded: 6 of 6" in the footer line at the bottom (8 of 8 with Farm 1B)
means Ollama, the model and the farms are ready (click it for the list).

![The web app answering "Was Marginal Eighty a bad field or just a bad year?" for Farm 1A, with the farm map, the record chips, the AI sentence with its 9 check marks and the profit-by-season strip](images/farm-web-answer.png)

| To | Do this |
|---|---|
| Pick the records | The **Farm 1A · clean records / Farm 1B · messy records / Farm 2 · Johnson Farm** switch in the top bar. Farm 1A and 1B are the same farm recorded two ways; Farm 2 is a different farm with its own fields and example questions. Switching asks the same question again, so you can compare. The first switch to Farm 1B or Farm 2 takes a few seconds |
| Ask | Type a question, then **Enter** or **Ask**. A long question stays on one line and scrolls inside the box. The button reads "Looking it up..." and the box locks until the answer arrives, so a question is never sent twice |
| Use the map | Click a field on the map to ask the same question you just asked, about that field ("What did I put on Coulee Field in 2023?" becomes "What did I put on East 80 in 2023?"). With nothing asked yet, it asks whether the field was a bad field or a bad year. Click a year in the red and green strip to ask the same question about that year |
| Use an example | Open **Example questions (6 types)**, on the right under the question box, pick a type, tap a question |
| Ask a follow-up | Type "What about East 80?" or "And in 2023?", or tap one of the suggested questions under the answer. **Talking about:** shows the field, season and question it answered. Every follow-up is looked up and checked from scratch |
| Start over | **↺ New subject** on the Talking about line forgets the field and year and clears the answer |

Each answer has labelled parts:

| Part | What it is |
|---|---|
| The map | Every field from your boundary file, tinted by the crop it grew (key under the map). The field you asked about is outlined. Drawn by code from your files, not by the AI |
| **Yield** box (under the map) | The asked-about field's yield-monitor readings: each square is one patch of the field, red (low) to green (high) for that field. Grey squares had too few readings |
| **Profit by season** (strip, under the sentences) | One square per season ('16 to '25) the field was farmed: red lost money, green made money. Hover for the dollars per acre |
| **Calculated from your records** (green) | Plain arithmetic on your files, written by code. Always first |
| **Added by the AI, then checked** (blue) | At most one AI sentence, one try, shown only if it passes all 9 checks |
| **AI sentence withheld** | The sentence failed a check. **How we checked it** opens by itself and shows what it tried to say, struck out, and the check that stopped it; the checks it passed fold under one line |
| **How we checked it** | The 9 checks, folded to a summary such as "All 9 passed" |
| **Watch it get checked** | When an answer arrives, about six seconds of checking play out: each number in the green sentence lights up with a dotted line to where it came from (the field on the map, a year on the strip, or the **From your records** chips), then the AI's sentence arrives and its 9 checks tick one by one, ending with a stamp, or with the sentence pulled out if a check failed. Click anywhere to skip; **▶ Watch it check again** replays it. Afterwards, hovering a number draws its line again. It doesn't play if your computer is set to reduce motion |
| **⇄ What would Gemma say without your records?** | Under each answer. Asks Gemma the same question with none of your records, the way a chatbot would, and shows its answer beside yours on one page (**Same question, two ways**). Its answer goes through the same 9 checks: numbers that aren't in your records are marked red, and a **What to notice** line says what the difference was. **✕ Back to the map** returns. It takes a few more seconds, it's saved on the Question flow page as "Gemma alone (comparison)", and it never changes your answer |
| **📊 See East 80's season story** | Under an answer about one field. Every season of that field in one picture: crop, profit per acre, yield, the farm's rain and the nitrogen from the as-applied log (plus a weeding robot row on a field the robot worked). The season your answer is about is picked out, and numbered notes point out the worst, driest and best seasons. The notes say what happened, never why. Drawn by code from your records, with no extra lookup. **✕ Back to the map** returns |
| **The numbers behind it** | The exact figures, and **Where it came from** (one more click): the lookup used and **Show the records**, every file, tab and row behind the answer, so you can check it by hand ([how](YOUR_RECORDS.md#show-the-records-behind-an-answer)) |

![West 120's season story on Farm 1A: ten seasons of crop, profit per acre, yield, rain, nitrogen and the 2025 weeding robot, with 2025 picked out and four numbered notes](images/farm-web-story.png)

![East 80 on Farm 1A: the calculated sentence, the AI sentence withheld, and How we checked it opened by itself, showing what the AI wrote struck out and the one check it failed, with the 8 passed checks folded](images/farm-web-checks.png)

**Three questions worth trying:**

| Question | What it shows |
|---|---|
| "Does the seed cost on Sheyenne Bottom in 2022 look right?" on Farm 1A, then Farm 1B | Farm 1A says the costs are in line; Farm 1B catches the mistyped seed cost |
| "Was Tree Claim a bad field or just a bad year?" on Farm 2, then Farm 1A | Farm 2 says 2021 was a bad year, not a bad field; Farm 1A has no field by that name and says so instead of guessing |
| Example questions → **Bad field or bad year?** → "Was East 80 a bad field or just a bad year?" | The AI often adds that 2020's loss was due to unusual weather. Your records show 2020 was a bad year, not why, so that sentence is withheld (what the AI writes can vary by computer) |

[EVAL_QUESTIONS.md](EVAL_QUESTIONS.md) lists sixteen questions, each with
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

## Step 3: Load your own farm's data

**Read this whole section first.** v1 expects your records in the same
layout as the example data, and reformatting them is the fiddliest part. If
you know a tech-savvy friend, agronomist or ag-tech consultant, ask for a
hand the first time.

1. Put your files in `data/synthetic/`, in place of Farm 1B's. Every file
   name and column heading you need is in
   **[YOUR_RECORDS.md](YOUR_RECORDS.md#the-files-you-need-for-your-own-farm)**.
   Headings must match exactly; when one is unclear, open the same file in
   `data/synthetic-clean/`.
2. For a clean start, delete `data/confirmed_mappings.json` and
   `data/audit.jsonl` (your confirmations and the question log). Both are
   recreated.
3. Start the app (or restart it): `uv run --project web farm-web`, then
   click **Farm 1B · messy records (see how they're onboarded)** in the top bar. It asks about
   your field names and columns, once. Then ask away. (In the terminal,
   `uv run --project host farm-ingest` asks the same questions.)

When you add a new season later, it only asks about what's new.

## Troubleshooting

| What you see | What to do |
|---|---|
| The browser tab didn't open, or can't connect | Check the terminal running `farm-web` is still open, then go to `http://127.0.0.1:7860` yourself. If another program uses that port, add `--port 7861` |
| A "confirmation_required" refusal | Some of the records' questions haven't been answered, or the data changed since. Restart `farm-web` and open the Farm 1B walk-through: it asks what's left |
| A plain refusal instead of an answer | By design: the tool refuses rather than guesses (an unknown field name, a season outside your records, a prediction or recommendation). Check the field name and season match your data, or rephrase |
| "Couldn't reach the local model" | A setup problem, not your question: Ollama isn't running or the model isn't pulled. Reload the page: setup shows what's missing |
| A whole season missing, or numbers that don't add up | Compare your file names and column headings with `data/synthetic-clean/`; a misnamed file or column is the usual cause |

## Where to go next

| Read | For |
|---|---|
| [YOUR_RECORDS.md](YOUR_RECORDS.md) | Where each number comes from, and how to check one by hand |
| [EVAL_QUESTIONS.md](EVAL_QUESTIONS.md) | Sixteen questions with known-right answers |
| [README](../README.md#start-here) | Every other doc |
