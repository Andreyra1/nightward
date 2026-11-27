# Nightward

A wake-window sleep tracker and adaptive schedule for babies and toddlers, built to live on an iPhone home screen. Installs as an offline PWA — after the first load it runs with no server and no network.

**Live:** https://andreyra1.github.io/nightward/

All sleep data stays in `localStorage` on the device. Nothing is uploaded, and this repo contains no personal data.

## What it does

You give it one date — the baby's birth date — and then tap one button per transition: woke / start nap / nap ended / down for the night. Everything else is derived.

- **Countdown ring** — time left in the current wake window (amber) or until the recommended wake-by time (blue), turning red once past either.
- **Age-derived targets** — wake-window band, nap count, total sleep and the day-sleep budget all come off the age table in [`sleep-stages.md`](sleep-stages.md), read at the age computed from the birth date. Nothing about a particular month is hard-coded, so the schedule ages with the baby.
- **Adaptive schedule** — the day is not a fixed clock schedule. Every tap re-derives the rest of the day from the time the baby *actually* last woke, aiming to land on tonight's bedtime target. See [The planner](#the-planner).
- **Manual targets** — bedtime is set by hand (7:00pm to start). Wake window, nap count and total sleep per 24h follow the age table on **Auto**, or can be set by hand; either way the **Targets** card keeps showing the table's recommended values next to them.

## Layout

| Path | |
|---|---|
| `sleep-coach.html` | Source. A fragment — no `<head>`, because it also publishes as a Claude Artifact where the host supplies one. |
| `sleep-stages.md` | The age table the app is built on, transcribed from the source screenshots. |
| `build.py` | Wraps the fragment into a standalone installable PWA. Generates the icons in pure Python (no dependencies). |
| `docs/` | Build output. GitHub Pages serves this as the site root. |

## Build

```sh
python3 build.py      # sleep-coach.html -> docs/
```

No dependencies beyond Python 3.

## Run locally

```sh
python3 -m http.server 8747 --directory docs
```

Then open **http://localhost:8747**.

The footer shows an offline-status chip. Note that service workers only register in a [secure context](https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts) — HTTPS, or `localhost`. Opening the local server from a phone over `http://<lan-ip>:8747` is *not* a secure context, so the chip will read `offline off · needs HTTPS` and nothing caches. That is why the installable copy is served from Pages.

## The planner

Age comes from the birth date; the age row comes from `AGE` in `sleep-coach.html`, transcribed straight from [`sleep-stages.md`](sleep-stages.md). That row gives total sleep per 24h, the wake-window band and the nap count. From there:

1. **Day-sleep budget.** The source table gives 24h totals and never a day/night split, so the night is assumed to be the gap from tonight's bedtime target to the 7am anchor, capped (`nightCapFor`) because twelve hours in the crib is not twelve hours of sleep. Whatever the night does not hold is the budget the naps are cut from. This is the one number the app assumes rather than reads. A sleep total set by hand replaces the age row's, keeping the row's tolerance either side of it.
2. **Nap shape.** The last nap of the day is a catnap, 20-30 minutes — a bridge to bedtime rather than day sleep — and it comes off the top of the budget. Every nap before it takes an equal share of what is left, and **no nap ever runs past two hours** (`napCap`). A day of a single nap has no bridge to build, so that nap is a real nap and only the two-hour cap applies. A nap that runs long has already spent the budget, so the naps after it come out shorter on their own.
3. **Wake windows.** Whatever is left of the day is split into windows, the last one longest — the single most reliable lever on bedtime settling. **No window is ever shorter than the band's minimum**; short ones are lifted and paid for out of the slack in the others, and any residue pushes bedtime later rather than shrinking a window below the floor. Windows over the band's maximum are pulled back the same way, so the shaping itself never invents an overage. A wake window set by hand becomes the middle of the band, keeping the age row's width either side, so the floor and the cap move with it.
4. **Nap count.** Every count the band allows, plus one either side, is chained forward and scored: a minute of bedtime drift costs a point, a minute past `maxWW` costs more, and leaving the band's nap count costs more again. Where the age row gives an interval — 3-4 naps, say — the **low end is the target**, not the middle: every nap above `napsMin` is charged for, so the plan lands on fewer, longer naps and longer windows unless the day forces otherwise. Going a long way past `maxWW` is effectively barred. So when a long nap has eaten the day, dropping a nap and letting the windows stretch a little past the band wins on points — which is exactly the trade a person would make to protect bedtime — and a day that has come apart late gets rescued with an extra catnap rather than a five-hour window. A nap count **set by hand is not searched**: the plan has exactly that many naps, and the windows and bedtime absorb whatever the day does — the **What to do** card says when that means stretched windows or a late bedtime.

Every logged tap re-runs the whole thing from the new anchor. The **What to do** card names whichever trade the planner just made.

Ages under 5 months and over 72 hold at the nearest row in the table. The recommended bedtime, the 7am morning anchor and the day-sleep assumptions are in `CFG` at the top of the `<script>`.
