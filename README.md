# Nightward

A wake-window sleep tracker and adaptive schedule for a 5-month-old, built to live on an iPhone home screen. Installs as an offline PWA — after the first load it runs with no server and no network.

**Live:** https://andreyra1.github.io/nightward/

All sleep data stays in `localStorage` on the device. Nothing is uploaded, and this repo contains no personal data.

## What it does

Tap one button per transition — woke / start nap / nap ended / down for the night. Everything else is derived.

- **Countdown ring** — time left in the current wake window (amber) or until the recommended wake-by time (blue), turning red once past either.
- **Adaptive schedule** — the day is not a fixed clock schedule. Every tap re-derives the rest of the day from the time the baby *actually* last woke: it measures the gap to tonight's target bedtime, picks how many naps fit so the average wake window lands in the 100–168 min band *and* the final window stays under 2h35, then chains them forward with the last window longest.
- **Bedtime taper** — steps bedtime 9:00 → 8:30 → 8:00 → 7:30 → 7:00pm, advancing every 3 days, with hold and step-back controls. The 4→3 nap transition falls out of the planner on its own at the 7:30pm step.

## Layout

| Path | |
|---|---|
| `sleep-coach.html` | Source. A fragment — no `<head>`, because it also publishes as a Claude Artifact where the host supplies one. |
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

## Age settings

The 5-month profile is a single block at the top of the `<script>` in `sleep-coach.html`:

```js
var CFG = {
  napDur:    [90, 75, 45, 30, 25],  // target nap minutes, by index
  minWW:     100,                   // wake-window band, minutes
  maxWW:     168,
  maxLastWW: 155,                   // ceiling on the final window before bed
  dayMax:    240,                   // total day-sleep ceiling
  taper:     ["21:00", "20:30", "20:00", "19:30", "19:00"],
};
```

Widen the windows and drop a nap as the baby ages, then rebuild.
