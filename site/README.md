# Haro's site

The public site of Haro, https://mayouni.github.io/haro/: what the language is, why it exists, its mission, its story
and its book.

    python -I site/tools/build.py            builds the pages from src/ and checks them
    python -I site/tools/build.py --run      runs every example on haro first, and records what it answers
    python -I site/tools/build.py --verify   runs every example and fails when an answer differs from the record
    python -I site/tools/draw_river.py       draws the picture and the mark again

To read the site on this machine, serve the folder and open the address it prints:

    python -I -m http.server 8747 --directory site

## What is where

    src/<page>.html     a page's words: a few header lines, three dashes, then the body
    examples/           every program a page shows, and answers.json, which only --run writes
    assets/haro.css     the one stylesheet; assets/haro.js the phone menu and the year
    assets/img/         river.svg, the picture, and mark.svg, the mark: both written by tools/draw_river.py
    assets/fonts/       the fonts and their licences
    tools/build.py      the build and its checks
    <page>.html         the built pages, committed, so the site is served as it stands
    llms.txt            the site in plain text, for an AI agent

## The rules a page follows

- **Every answer is run.** A page shows a program by naming its file, and the answer by naming its record. The
  build copies both. `--verify` runs every example again on haro and fails on a difference.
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

## Publishing

The site is at https://mayouni.github.io/haro/, published since 2026-12-24 on the author's word. The workflow
`.github/workflows/pages.yml` publishes it on every push to main that changes this folder: it runs the build and
its checks, then serves the pages, `llms.txt` and `assets/`, and nothing else of this folder. So a change to a
page is public as soon as main is pushed.
