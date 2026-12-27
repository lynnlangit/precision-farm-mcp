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

![The web app answering "Was Tree Claim a bad field or just a bad year?" for Farm 2: a large headline, "Bad year, not a bad field", the calculated sentence under it, a small map with Tree Claim picked out, one bar per season with 2021 in red ("2021 lost $143 an acre"), and at the foot "Every number comes from your records" beside a "Show me the proof" button](images/farm-web-answer.png)

| To | Do this |
|---|---|
| Pick the records | The **Farm 1A · clean records / Farm 1B · messy records / Farm 2 · Johnson Farm** switch in the top bar. Farm 1A and 1B are the same farm recorded two ways; Farm 2 is a different farm with its own fields and example questions. Switching asks the same question again, so you can compare. The first switch to Farm 1B or Farm 2 takes a few seconds |
| Ask | Type a question, then **Enter** or **Ask**. The box has a line of its own, so the whole question stays readable above its answer. The button reads "Looking it up..." and the box locks until the answer arrives, so a question is never sent twice |
| Use the map | Click a field on the map to ask the same question you just asked, about that field ("What did I put on Coulee Field in 2023?" becomes "What did I put on East 80 in 2023?"). With nothing asked yet, it asks whether the field was a bad field or a bad year. The small map beside an answer works the same way. Click a year in the profit picture to look inside the field that year |
| Use an example | Open **Example questions (6 types)**, on the right under the question box, pick a type, tap a question. Once there is an answer, they are under **More** |
| Ask a follow-up | Tap the **Ask next** question under the answer, or **More** for the others, or type "What about East 80?" or "And in 2023?". Every follow-up is looked up and checked from scratch |
| Start over | **↺ New subject**, under the small map, forgets the field and year, clears the answer and brings the full-size map back |

### Reading an answer

An answer has one headline, one picture and one line at the foot:

| Part | What it is |
|---|---|
| **The headline** | The answer in a few words, such as "Bad year, not a bad field". Written by code from the same figures as the sentence under it, never by the AI |
| **The sentence** under it | The full answer with its figures: plain arithmetic on your files, written by code. A long one ends in **Read the rest** |
| **The picture** | For "bad field or bad year?", one bar per season: profit per acre, above or below $0. Red is only the point of the answer: the year or years that stand out, or every losing season on a bad field. The dotted line is the field's middle year (half its seasons did better, half did worse). Click a year to look inside the field that season. The other questions' pictures are below |
| **Field:** (the small map) | The field you asked about, picked out on your farm, with its acres. A question about the whole farm says **Whole farm** |
| **We stopped the AI's own sentence** | Shown in amber, and only when it happened: the AI wrote a sentence that failed a check, so it isn't part of the answer. It says why, and **See what it wrote** shows the sentence struck out, with the check it failed |
| **✓ Every number comes from your records** | What the answer promises. **Show me the proof**, beside it, backs it up |

Each kind of question has its own picture. Red always means something is
wrong; dark marks what you asked about when nothing is.

| Question | Picture |
|---|---|
| Which fields made money? | One bar per field, biggest profit first, losses in red. A field that was split or merged says which seasons it covers. Click a field to ask about it |
| Is part of a field losing money? | One bar per quarter of the field, above or below $0 |
| Do the yield monitor and scale tickets agree? Does the seed cost look right? | The two records side by side. When they don't match, the difference is red: the records show that they differ, not which one is wrong |
| How dry was it? | That season's rain, the farm's average, and a dotted line at what a crop needs |
| How much water does the soil hold? | Where the field sits between the farm's lowest and highest |
| Same nitrogen every year? | One bar per season, with seasons of the same crop together |
| Did the robot cut herbicide? | The robot's season beside the sprayer's, with the sprayer's average |
| What did I put on? | A short list: input, rate and product |
| What does this field name mean? | No picture: the field is picked out on the small map |

![Four answers: fields ranked by profit, a seed cost that doesn't match the field log, a dry 2018, and the weeding robot's season beside the sprayer's](images/farm-web-pictures.png)

When your records can't answer, or you ask "What can I ask?", the full-size map stays and the words are beside it.

### Show me the proof

**Show me the proof** puts four cards in the picture's place, in the order a skeptical neighbor would ask. **Hide the proof** brings the picture back.

| Part | What it is |
|---|---|
| **1 · Which records did it use?** | The kinds of file behind this answer. **Show the records** lists every file, tab and row, so you can check it by hand ([how](YOUR_RECORDS.md#show-the-records-behind-an-answer)) |
| **2 · What are the numbers?** | The main figures. **See all the numbers** opens **The numbers behind it**, with the exact figures and the lookup used |
| **3 · What did the AI add?** | At most one AI sentence, one try, shown only if it passes all 9 checks, or a plain "Nothing" when it had nothing to add or we stopped it |
| **▶ Watch it being checked** (card 3) | About six seconds: each number in the answer lights up with a dotted line to where it came from, then the AI's sentence arrives and its 9 checks tick one by one, ending with a stamp, or with the sentence pulled out if a check failed. Click anywhere to skip. It plays only when you ask. While the proof is open, hovering a number draws its line |
| **4 · What if it had no records?** | **⇄ See both side by side** asks Gemma the same question with none of your records, the way a chatbot would, and shows its answer beside yours on one page (**Same question, two ways**). Its answer goes through the same 9 checks: numbers that aren't in your records are marked red, and a **What to notice** line says what the difference was. **✕ Back to the answer** returns. It takes a few more seconds, it's saved on the Question flow page as "Gemma alone (comparison)", and it never changes your answer |
| **Yield**, under the cards | The field's yield-monitor readings: each square is one patch of the field, red (low) to green (high) for that field. Grey squares had too few readings. Beside it is the crop it grew, and what it rotates with |
| **How we checked it**, at the bottom | The 9 checks, folded to a summary such as "All 9 passed". After a failed check it is open: what the AI tried to say, struck out, and the check that stopped it |
| **📊 See East 80's season story**, under the cards | For an answer about one field. Every season of that field in one picture: crop, profit per acre, yield, the farm's rain and the nitrogen from the as-applied log (plus a weeding robot row on a field the robot worked). The season your answer is about is picked out, and numbered notes point out the worst, driest and best seasons. The notes say what happened, never why. Drawn by code from your records, with no extra lookup. **✕ Back to the answer** returns |
| **The numbers behind it**, at the bottom | The exact figures, and **Where it came from** (one more click): the lookup used and **Show the records** |

![West 120's season story on Farm 1A: ten seasons of crop, profit per acre, yield, rain, nitrogen and the 2025 weeding robot, with 2025 picked out and four numbered notes](images/farm-web-story.png)

![The proof opened for East 80 on Farm 1B: the headline and sentence stay, the amber line says the AI's own sentence was stopped, and four cards ask which records, what numbers, what the AI added, and what it says with no records; at the bottom, How we checked it shows the stopped sentence struck out and the one check it failed](images/farm-web-checks.png)

**Three questions worth trying:**

| Question | What it shows |
|---|---|
| "Does the seed cost on Sheyenne Bottom in 2022 look right?" on Farm 1A, then Farm 1B | Farm 1A says the costs are in line; Farm 1B catches the mistyped seed cost |
| "Was Tree Claim a bad field or just a bad year?" on Farm 2, then Farm 1A | Farm 2 says 2021 was a bad year, not a bad field; Farm 1A has no field by that name and says so instead of guessing |
| Example questions → **Bad field or bad year?** → "Was East 80 a bad field or just a bad year?" | The AI often adds that 2020's loss was due to unusual weather. Your records show 2020 was a bad year, not why, so that sentence is stopped, and the answer says so (what the AI writes can vary by computer) |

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
