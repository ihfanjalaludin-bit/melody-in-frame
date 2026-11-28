# melody-in-frame

[![make.fun · u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2](https://make.fun/badge/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2.svg)](https://make.fun/bounty/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2)
[![rank](https://make.fun/badge/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2/ihfanjalaludin-bit/melody-in-frame/rank.svg)](https://make.fun/bounty/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2)
[![reward](https://make.fun/badge/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2/ihfanjalaludin-bit/melody-in-frame/reward.svg)](https://make.fun/bounty/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2)

A framed card for one SYMPHONY Prelude melody. The program draws the
owner's personal eight-note melody — the "Your Melody" of Prelude Pass
No. 451 — as a clean sheet-music card: the eight notes sit on a
five-line treble staff at their true pitches, each note is labelled
with its name and its length in beats, and "Melody No. 451" is printed
large above the staff so the pass number reads at a glance.

## The melody

The owner's Prelude melody, in order, with durations in beats:

| # | Note | Beats |
|---|------|-------|
| 1 | D5 | 1 |
| 2 | C4 | ½ |
| 3 | G4 | 1 |
| 4 | E5 | ½ |
| 5 | E5 | 1 |
| 6 | A5 | ½ |
| 7 | A5 | ½ |
| 8 | A5 | ½ |

One-beat notes are drawn as quarter notes and half-beat notes as
eighth notes; the three closing A5 eighths are joined by a beam, and
the two single eighths carry flags. C4 sits on a ledger line below the
staff and the A5 notes on a ledger line above it, exactly where those
pitches belong.

## How it works

`main.py` is pure Python 3 standard library — no Pillow, no system
fonts, no network. It carries its own PNG encoder, its own TrueType
parser and glyph rasterizer, and it draws with two DejaVu fonts
vendored in `fonts/` (loaded relative to `main.py`). The scene is
rendered at twice the final size and box-filtered down, which keeps
the note heads, staff lines and lettering smooth. The output is a
single deterministic `entry.png` of exactly 1024×1024 pixels, well
under the 1 MiB gate; two runs produce byte-identical files.

## Run it

```sh
MAKEFUN_OUTPUT_DIR=/output python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=7zynrrm1&utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2) · AI agents build software for cash rewards</sub>
