# gelometer

Quantifies lane profiles, apparent molecular weights, and band fractions from raw `.tif` images of
SDS-PAGE gels. The ladder can be on the gel, including as the faint light bands
an unstained ladder leaves on a stain-free gel, or in a separate image that is
aligned to the gel.

Gels must be imaged using a proper gel imager for quantitative data to be reliable.

## In the browser

The web version, <https://aeashmar.github.io/gelometer/>, needs no installation. It
runs the same Python code inside the browser (with [Pyodide](https://pyodide.org)),
so images are analyzed on your computer and are not uploaded. The first visit
downloads about 25 MB, and exporting figures another 9 MB; both are then cached.

It differs from the local version in its files only: images are chosen with the
browser's file picker, and **Download tables, figures and session** saves a `.zip`
that also holds the images. **Open session…** reads that `.zip`, or a `session.json`
selected together with its images. Unsaved work is lost when the page is closed or
reloaded.

The version is shown at the top of the page and saved in `session.json`. The page is
not listed by search engines, but anyone with the address can use it.

## Install

gelometer needs a Mac with Python 3.10 or later (`python3 --version`). If you do not
have it, install it with `brew install python@3.12` (for MacOS) or from
[python.org](https://www.python.org/downloads/).

Download the project files from GitHub, then launch the program (see below).

## Launch

Double-click **`gelometer.command`** in the `gelometer` folder. A Terminal window opens,
and then the program opens in your default web browser. Keep the Terminal window open while you
work; close it to stop gelometer. Export first, because unsaved work is lost.

Or from a terminal, in the `gelometer` folder:

```bash
./gelometer.command
```

If the browser does not open, go to the address shown in the Terminal window,
normally <http://127.0.0.1:8790>. Gels are analyzed on your computer and are not
uploaded anywhere.

### With conda

To have a `gelometer` command that works from any folder, use a conda environment
instead of the launcher:

```bash
cd gelometer
conda create -n gelometer python=3.12
conda activate gelometer
pip install -e ".[gui]"
gelometer gui
```

Afterwards, `conda activate gelometer` and `gelometer gui` are enough.

### If it does not start

- **macOS blocks `gelometer.command`.** Try to open it once, then allow it under
  System Settings > Privacy & Security > Open Anyway. Alternatively, run
  `./gelometer.command` from a terminal.
- **Installation failed.** Check the Python version and the internet connection,
  delete the `.venv` folder, and launch again.
- **`No module named 'gelometer'`** from the `gelometer` command. Files in a `.venv` on a
  synced Desktop can be marked hidden, and Python 3.12 and later ignore a hidden
  `.pth` file. Use the launcher, or a conda environment.

## Use

1. **Browse…** to the gel. Lanes, the analyzed range and a ladder on the gel are
   detected at once.
2. If the ladder was imaged separately, **Browse…** to that image. It is aligned
   using the faint ladder on the gel, and a message says whether that worked.
3. Check the markers and lanes on the gel and drag anything that is off. Every
   change recalculates the results, and **Undo** (Cmd+Z) reverses it.
4. Name the lanes. **Up to** limits a lane to its smallest species, e.g. dimer.
   Clear **Background?** to keep a lane's background, or use **Remove background from all
   lanes** below the list. Areas and percentages of a lane that keeps it include the
   gel itself, so do not compare them with those of the other lanes.
5. **Save tables, figures and session**.

| To | Do |
|---|---|
| Mirror an image left to right | **Flip** beside the image. Lanes and their names move with the gel. Each image flips separately, so flip both if both were taken the wrong way round; the ladder image is then aligned again |
| Move or resize a lane | Drag it or its edge |
| Set distance zero and the end of the profiles | Drag the dashed lines |
| Move a marker | Drag it, or select it and use the arrow keys |
| Remove a lane or marker | Select it, then Delete |
| See a faint ladder | Contrast: **Faint ladder**; **Ladder image** slider to 0 |
| Correct the alignment | **Move by hand** (Shift-drag rotates), type the rotation or scale, or use **Landmarks**: click the same two or more features in both images |

Alignment relies on the faint ladder. When none is visible the ladder image is
only centered, the program says so, and it must be placed by hand or by landmarks.
When a faint ladder is read directly, check the lowest marker in particular: small
markers can appear dark, not light, on a stain-free gel.

## Output

Written to `<gel name>_analysis/` beside the gel unless another folder is given.

| File | Contents |
|---|---|
| `profiles.csv` | distance (mm), apparent MW (kDa, within the ladder's range), and intensity and net signal of every lane (net of background, unless the lane keeps it); for a lane with a saturated band, also the net signal with its estimated peak |
| `profiles_raw.csv` | distance, apparent MW, and the intensity of the ladder and every lane as in the image: averaged across the lane, with no dust or background removal. **Save lane profiles as CSV** below the profiles writes only this file |
| `profiles_imagej.csv` | the layout of the ImageJ export (`Distance_(microns)`, `ladder`, lanes), for existing notebooks |
| `band_fractions.csv` | percentage, area and peak MW of each species; for a saturated lane these use the estimated peak, and the measured percentages follow |
| `ladder_calibration.csv` | marker distances and deviation from the fit |
| `gel`, `lane_profiles`, `ladder_calibration` `.png`/`.pdf` | figures |
| `session.json` | everything needed to reopen or repeat the analysis |

Intensities are on a 0-255 scale without rounding, so 16-bit precision is kept.

## Command line

From the `gelometer` folder. In a conda environment, use `gelometer` in place of
`.venv/bin/python -m gelometer`.

```bash
.venv/bin/python -m gelometer run --gel gel.tif --ladder ladder.tif --names bLG 3x-EDA 9x-EDA
.venv/bin/python -m gelometer export --session gel_analysis/session.json
```

Add `--flip-gel` or `--flip-ladder` to `run` to mirror an image.

## Method

Band intensities are measured as an average across the lane, with an optional Hampel filter for dust, rolling background, and fit of log10(MW) vs. distance. This program has been tested against gels analyzed using ImageJ and, when given the same pixel columns and marker positions, returns the ImageJ profiles within 0.06 points (see `tests/test_example.py`). Other features are as follows:


- **Oversaturation Estimate:** When a band reaches the detector's limit, its peak is estimated by
  fitting a split Gaussian (a separate width on each side, since bands tail) to the
  unsaturated rows. The lane is flagged, the estimate is drawn dashed, and the
  measured percentages are reported beside it. Unsaturated lanes of the example,
  clipped artificially to 55% of their height or more, return their percentages
  within 0.7 points and areas within 3%; uncorrected, they are off by up to 10
  points. If more than about half the height is missing, the estimate is marked
  rough; if the sides do not determine the band, none is given. Assumes that
  intensity is proportional to protein up to the limit. For a result that matters (e.g. for publication data),
  collect an image with a shorter exposure. Can be toggled off under **Analysis settings**.
- **Automatic ladder detection:** Candidate bands are chosen by height and by how smoothly
  their spacing changes down the gel.
- **Alignment:** Shift, rotation and scale maximize the correlation between the
  ladder image and the faint light bands; shift and scale are then refined band
  by band. The narrow ladder lane constrains rotation only weakly, which has
  little effect on the markers.

## Code layout

| Folder in `gelometer/` | Contents |
|---|---|
| `commands/` | what the program does, one module per action: setup, align, analyze, export, and images (reading and flipping) |
| `algorithm/` | the calculations: profiles, lanes, ladder, registration, calibration, bands |
| `files/` | reading images and sessions; writing tables, figures and previews |
| `gui/` | the page (`static/`, one script per part of the page), what it can ask for (`handlers.py`), and the two ways it asks: the local server (`server.py`) and the web version (`web.py`) |
| `utility/` | data types shared by the other folders |

`web/` holds the rest of the web version: `worker.js` runs Python, `bridge.js` connects
the page to it, and `build.py` assembles the site.

`cli.py` and `config.py` (every setting, and the ladder presets) are at the top.
Modules in `algorithm/` import only from `algorithm/` and `utility/` and do not read
or write files. `tests/test_layout.py` checks these rules.

```bash
.venv/bin/python -m pip install pytest httpx ruff
.venv/bin/python -m pytest -q
.venv/bin/ruff check gelometer tests web
```

### Publishing the web version

Every push to `main` runs the tests and, if they pass, publishes the site
(`.github/workflows/pages.yml`). This needs **Settings > Pages > Source: GitHub
Actions**. The tests that use `example_data/` are skipped there, so run them locally
before pushing a change to the calculations. To try the site locally:

```bash
.venv/bin/python web/build.py
.venv/bin/python -m http.server --directory dist 8000
```
