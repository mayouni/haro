# Haro v0.82 -- a kept image stamps every file by its absolute path

Fixtures first (`fixtures.json`, `court.py`, haro cf6412a), this note second, the code third. The court is `court.py`; the plants are
`plants.py`. Two rows of stzfoundry's answered: HARO-IMAGE-DOTDOT-01 and HARO-IMAGE-DUPLOAD-01.

## What a kept image is

When a program runs, haro.exe keeps what it compiled in a file of its cache, an image (`<hash of the root's path>.haroi`). The next
run of the same program uses the image instead of compiling, if every source file the image was made from is still the same. The
image holds one stamp per file: its path, its length and a hash of its bytes. Using the image starts by reopening each stamped path
and comparing. A kept library (`haro prefix <library>`) is the same idea for a library a program loads first: the program is then
compiled on top of the library's image, and the program's own image holds the library's stamps and its own.

## What v0.79 stamped

- **On a kept library, the root alone, with the bytes of the last file loaded.** Every file the root loads beside the library went
  unstamped, and the root's stamp held another file's length and hash. A root that loads even one file beside the library never
  verified: `image: a source file changed` on every run, with no file changed. stzfoundry met it as one file loaded by one literal
  from two folders (HARO-IMAGE-DUPLOAD-01); the two folders were not the cause, the second file was.
- **Without a library, each file's path as the loads wrote it**, relative to the folder the run started in: `probes/dup.haro`,
  `probes/../foundry/pack.haro`. The image was refused when the same program ran from another folder, and a process allowed into
  `probes\` and `foundry\` but not the folder above them could not reopen `probes\..\foundry\pack.haro` (HARO-IMAGE-DOTDOT-01). In
  stzfoundry's bounded nodes that meant a compile at every start, and a run ceiling of 1,024 MB where 512 MB holds a node started
  from its image.

## The rule

- **Every file the image was compiled from is stamped**: on a kept library, the library's stamps and then the root and every file it
  loads beside the library, each with its own length and hash.
- **A stamp is the file's absolute path, resolved by its words** against the folder the run started in: `probes\../foundry/pack.haro`
  is stamped `<folder>\foundry\pack.haro`. Nothing is opened to resolve it. The library's own stamps (`haro prefix`) are made the same
  way.
- What an error message shows of a file's name is unchanged: those names are another table of the image, never reopened.

An image written by v0.79 is refused by v0.82 as written by another build, and rewritten at its first run.

## The court

9 cases, on haro and on its checked build, the same bytes on both. Each runs in a folder of its own with its own cache (`HARO_CACHE`)
and `HARO_IMAGE=1`, which prints what the image did. 5 on a kept library: a root loading one more file is used from its image; one
file loaded by one literal from two folders is used; a file on top, the root, and a file loaded from inside another file on top,
each changed, are refused and the new text runs. 4 without one: a load through `..` is stamped absolute, with no `..`; the same
program run from another folder is used; a changed file is refused; on a kept library too the stamps are absolute. The court reads
the stamps from the image file as `image.zig` writes them. On v0.79, 3 of 9 passed.

## The plants

`plants.py` switches off one protection at a time in `vm/src`, builds into `runtime/v82/plant-build` and runs the court on that build:
the root stamped with the last file's bytes (K01, K02); only the root stamped on a kept library, so a changed file on top runs from a
stale image (K03, K05); a stamp written as the load wrote it (N01, N02, N04); verify not comparing a file's hash (K03, K04, N03).
