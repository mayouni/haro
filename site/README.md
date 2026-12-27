# Haro's site

The public site of Haro, https://mayouni.github.io/haro/: what the language is, why it exists, its mission, its story
and its book; where a Haro program runs; and a workbench that runs Haro in the reader's browser.

    python -I site/tools/build.py            builds the pages from src/ and checks them
    python -I site/tools/build.py --run      runs every example on haro first, and records what it answers
    python -I site/tools/build.py --verify   runs every example and fails when an answer differs from the record
    python -I site/tools/build.py --web <haro.wasm>   puts Haro for the browser in assets/, then --run
    python -I site/tools/draw_river.py       draws the picture and the mark again

To read the site on this machine, serve the folder and open the address it prints:

    python -I -m http.server 8747 --directory site

## What is where

    src/<page>.html     a page's words: a few header lines, three dashes, then the body
    examples/           every program a page shows, and answers.json, which only --run writes
    assets/haro.css     the one stylesheet; assets/haro.js the phone menu and the year
    assets/img/         river.svg, the picture, and mark.svg, the mark: both written by tools/draw_river.py
    assets/fonts/       the fonts and their licences
    assets/web/         Haro for the browser (D128): haro.wasm, the browser build with Softanza's engine; BUILD.json, which haro
                        it is; haro-web.js, haro-worker.js and haro-app.js, which hold it in a page (copies of vm/wasm/);
                        forge.json, the forge's files; softanza.json, Softanza's core library; examples.json and workbench.js,
                        the workbench. All but workbench.js are written by --web
    assets/vendor/      the WASI shim haro.wasm runs under in a page (a copy of vm/vendor/browser_wasi_shim, MIT or Apache-2.0)
    examples/bench/     the workbench's examples, and index.json, which names them and the answers a visitor gives
    examples/machine/   the Harobanda machine of the platform page, its Haro program, and what its console wrote
    tools/build.py      the build and its checks
    <page>.html         the built pages, committed, so the site is served as it stands
    llms.txt            the site in plain text, for an AI agent

## The rules a page follows

- **Every answer is run.** A page shows a program by naming its file, and the answer by naming its record. The
  build copies both. `--verify` runs every example again on haro and fails on a difference. An example of the
  workbench is run in a page: on `assets/web/haro.wasm`, held from Node as a page holds it, with a visitor's answers.
- **The Haro of the workbench is a build made from a commit.** `--web` takes the module, asks it which haro it is,
  and writes that in `BUILD.json`; the pages name the version and the commit from there. The build checks that the
  scripts and the shim in `assets/` are the ones of `vm/`, byte for byte.
- **A page says what Haro is and does** (PRINCIPAL-AFFIRM-01). The build refuses the phrases that only say what
  is missing, and the words the AYOUNI Writing Framework sets aside. Its list of exceptions holds one entry, with
  its reason: the story page names the language Softanza was first written in, at the author's request of
  2026-12-24. No other page names it, and the build checks that too.
- **A term is explained where a page first uses it**, and a page speaks to its reader in plain words.
- **The Softanza type rules**: running text 21 px, the foot 18 px, a link in a sentence underlined, and a phone
  menu with no line under its last entry. The build reads the stylesheet for each.
- **Contrast is measured.** The stylesheet names its colour pairs in `contrast:` lines, and the build measures
  each one in the light and the dark colours.
- **The foot of every page** carries the Softanza line, the years from 2020 and the licence, and the head carries
  the Softanza Radar line.

## The menu, the page of where Haro runs, and the workbench (the Principal, 2026-12-27)

Three rulings given in the Haro desk's chat after the workbench was first published, each in his words:

- **The menu**: "the main menu of the site contains a lot of options! reorganize". The menu has four entries and the download
  button: Why Haro, The language (Declare a language, Refinement, Where it runs), Workbench, About (Mission, Story, The book).
  `MENU` in `tools/build.py` holds it; a group opens under its word, and on a phone it is a labelled part of the list.
- **No "Platform" here**: "the term "Platform" is over-amplifying for a site about a programming langugae. it's place is in the
  Softanza site I think and not here. Still, the idea should be explained." The page is `runs.html`, "Where it runs": a desk, a
  web page, a Harobanda machine, and how Haro works with Softanza and Harobanda. It names no platform, and sends the reader
  to Softanza's site for the whole.
- **The workbench**: "the IDE should be maximaisable on the page, and more interesting, captivating, examples should be added,
  amphasising the Haro identoiy, exoerience, power and use for agentic programming". Maximise takes the whole window. The
  editor numbers its lines, colours a program as Haro reads it (the letter of a name's type in gold), and marks the line a
  refusal names. Twelve examples in five groups (`examples/bench/index.json`): Haro itself, a language of your own, agents
  within bounds, applications in a page, with Softanza. A new visitor meets "An agent writes, the court judges".

- **No sideways scrolling**: "write all the code so horizontal scroll is never necessary". Every file of a workbench example is
  written within 60 columns, which the editor shows whole on a desk's screen, and the build refuses a longer line
  (`BENCH_COLUMNS`). A longer line a person types is folded onto the next row, in the editor and in a listing of any page.
- **The page a program shows was blank**, in his screenshot of the published workbench. Its frame was made hidden and shown
  later, and then painted nothing though its page had loaded. A frame is made for each page as it is shown.
- **The workbench as an editor a person expects** (his seven points of the same day): "remove the +file from the bench we
  don't need it"; "let the IDE in the page a bit verticall longer"; "the maximize button should be an ico to the top right not
  a labeld button"; "maximising the IDe does not open a new page it just open a mximised poup that blurs and blokcs the main
  page"; "the apperance of the IDE should be more professional, the code and output zone should extensible/hidable";
  ""returns 0" means nothing to a new comer, chnage with "executed in ... s" for example"; "ensure the we pages and graphic
  samples all are rendered correctly". So: no button adds a file (an example's files have their tabs); the workbench is
  660 px tall and its lower right corner makes it taller; three icons stand at the top right, to hide or show the program,
  to hide or show the output, and to open the workbench as a large panel over the page, which is dimmed, blurred and out
  of reach behind it; a bar between the two panes shares the width; the line under the workbench says "Executed in 0.13 s",
  "Stopped by a refusal after ...", "Checked in ...", or what the program waits for; and the two examples that show a page
  carry their own layout, looked at in the page and in the panel.
- **Three more, on seeing it** ("Excellent!"): "remove scroobar when it's not required. theme it in the same style as the
  IDE (remove default browser theme)"; "add "X" in the top right for "Close""; "Add HARO at the top left of the titel bar".
  A scroll bar shows only where there is more to see, thin and in the workbench's colours, in the editor, the output and a
  program's page; in the panel a cross stands at the top right; the title bar opens with the mark and HARO.
- **Fewer buttons**: "what "Save as web page" is for?? remove it"; "what "Format" is for?? remove it". The workbench runs,
  checks and stops a program, and nothing else. How to put a Haro program in a page of one's own stays in the page's text.
- **The bar, rethought**: "Remove the description of the example of the top bar and open it on clicck on an "Description"
  button"; "Rethink the buttons, their syle and their positions for a better ergnomics"; "why this organge frame around the
  code zone??? remove it". The bar reads, from the left: the mark and HARO; Run, the one filled button, which reads Stop
  while a program runs or waits; Check; the list of examples and its Description button, which opens the example's few
  lines under the bar; and at the right the three icons. Every button is one height. The field a program is typed in shows
  no frame when it is entered.
  The bar is laid out by the workbench's own width, which is not the window's (the large panel is wider than the page's
  column): one row from 1040px; under it the examples and their description take a second row, from edge to edge; under
  560px, a phone held upright, Run and Check share a row of their own in two halves. Found by this desk on the published
  site after the push of 753e3e8: at a phone's width Run and Check stood on two rows, and the list and its Description
  button on two more, beside a line that marked nothing; every part stayed inside the bar. (The commit that mended it,
  27f021c, says the list ran past the bar's edge. That was this desk's own first attempt at the mend, measured on a
  local copy, and was never published.)
- **The header's words**: "Change "Haro A SOFTANZA LANGUAGE" with "Haro THE SOFTANZA LANGUAGE"".
- **An example shows what Haro makes easy**: "the goal is not to show how Haro is made internally but how easy and powerful
  it is. so in this case use just Mean() and Median() functions instead" (of the chart example, which called the engine's
  own names). The program now reads `nMean = Mean(vSales)` and `nMedian = Median(vSales)`. Softanza's library has both
  functions in its full library; a page holds Softanza's core, which has `Max` and `Min`, so the example carries the two as
  small functions of its own, in plain Haro, after the drawing. The example of Softanza's engine stays the place that
  shows the engine's names.
- **The mark**: four words of the Principal, 2026-12-27. "Make a better more representative yet identical logo as the one
  we have"; of a second drawing, "the logo is not nice, think differently"; of a third, "the logo is not convaincing! go in
  complete other directions ang give me 3 to choose from"; and, with an image he had made with Gemini from two of those
  three, "A better option from Gemini AI". The mark is that image, redrawn so a browser keeps it sharp at every size: a
  disc; above, the low sun in three rings; below, the river, cut by three ripples; and on the river the pirogue, its two
  jars, its boatman and his pole. Where it is small (a browser's tab, the workbench's bar) it is the sun, the river and
  two ripples, as the image draws its smallest size. `tools/draw_river.py` draws both, `mark.svg` and `mark-small.svg`.
  In the header the name stands beside the mark in a heavy weight, and under the name the words "The Softanza language".
- **The mark in one colour**: "Use this version of the logo also, when required, in black and white versions, especially
  when bachground does not fit with the coloured version" (with the one-colour drawing of his image). The coloured mark
  is the rule. Where a ground takes its colours away, the mark is one colour: white on a dark or a coloured ground, black
  on a light one. Each is a disc of one colour with the sun, the horizon, the pirogue's underside, the ripples, the pole
  and the boatman cut out of it, so the ground shows through. `tools/draw_river.py` writes `mark-black.svg`,
  `mark-white.svg` and their small forms, `mark-small-black.svg` and `mark-small-white.svg`. On this site the white
  small mark stands in the workbench's bar, which is dark teal, as the river in the coloured mark is.
  At the foot of every page the mark is in one colour too ("the bottom logo should be non colored"): black on a light
  page, white where the reader's device asks for a dark one. The coloured mark stands once on a page, in its header.

## The identity

- **The picture** is a pirogue on the Niger River at Niamey, at low sun. Haro takes its name from Harobanda,
  Softanza's operating system, which is named for the bridge across that river. The picture is drawn shape by
  shape by `tools/draw_river.py`, in the manner of the AYOUNI book covers: a dark outline around patches of flat
  colour. It is traced from nothing and is this project's own, under the repository's licence.
- **The colours** are taken from the picture: the river's green-blue, the clay of the bank, the gold of the sun.
- **The type** is that of the Softanza site: Fraunces for titles, IBM Plex Sans for text, IBM Plex Mono for
  programs. The files are in `assets/fonts/`, each under the SIL Open Font License 1.1, whose text is beside them.

## What comes from elsewhere

- `examples/hello.machine` is a machine file of Harobanda (`machines/qemu_hello.machine`, harobanda 262a336,
  MIT), copied as it stands: the refinement page changes one of its values through the gate.
- `examples/proposal_model.rfn` and `proposal_person.rfn` are two of this repository's own refinement cases
  (`spike/fixtures/hello_llm.rfn` and `hello_trusted.rfn`) without their first comment line.
- The fonts were copied from the Softanza site's repository, where they are self-hosted under the same licence.
- `examples/machine/haro_hello.machine` is Harobanda's `machines/qemu_hello.machine` (harobanda 6cb0d18, MIT) with
  a Haro program as its last service; `boot.txt` is what that machine's console wrote on 2026-12-27
  (`spike/v100/machine/boot.sh` builds and boots it again).
- `assets/web/softanza.json` is the core of Softanza's library (stzlib, MIT), as `engine/build_web.py` takes it.

## Publishing

The site is at https://mayouni.github.io/haro/, published since 2026-12-24 on the author's word. The workflow
`.github/workflows/pages.yml` publishes it on every push to main that changes this folder: it runs the build and
its checks, then serves the pages, `llms.txt` and `assets/`, and nothing else of this folder. So a change to a
page is public as soon as main is pushed.
