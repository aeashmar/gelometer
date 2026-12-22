# pagegel

Lane profiles, molecular weights and band fractions from raw `.tif` images of
SDS-PAGE gels. The ladder can be on the gel, including as the faint light bands
an unstained ladder leaves on a stain-free gel, or in a separate image that is
aligned to the gel.

## Install

pagegel needs a Mac with Python 3.10 or later (`python3 --version`). If you do not
have it, install it with `brew install python@3.12` or from
[python.org](https://www.python.org/downloads/).

Get the code. The repository is private, so sign in to GitHub first
(`gh auth login`) with an account that has access:

```bash
gh repo clone aeashmar/pagegel
```

There is nothing else to install by hand: the first launch sets up what pagegel
needs in a `.venv` folder beside the code. That takes about a minute and requires
an internet connection.

## Launch

Double-click **`pagegel.command`** in the `pagegel` folder. A Terminal window opens,
and then the program opens in the browser. Keep the Terminal window open while you
work; close it to stop pagegel. Export first, because unsaved work is lost.

Or from a terminal, in the `pagegel` folder:

```bash
./pagegel.command
```

If the browser does not open, go to the address shown in the Terminal window,
normally <http://127.0.0.1:8790>. Gels are analyzed on your computer and are not
uploaded anywhere.

**Update** to the latest version with `git pull` in the same folder, then launch
again.

### With conda

To have a `pagegel` command that works from any folder, use a conda environment
instead of the launcher:

```bash
cd pagegel
conda create -n pagegel python=3.12
conda activate pagegel
pip install -e ".[gui]"
pagegel gui
```

Afterwards, `conda activate pagegel` and `pagegel gui` are enough.

### If it does not start

- **macOS blocks `pagegel.command`.** Try to open it once, then allow it under
  System Settings > Privacy & Security > Open Anyway. Alternatively, run
  `./pagegel.command` from a terminal.
- **Installation failed.** Check the Python version and the internet connection,
  delete the `.venv` folder, and launch again.
- **`No module named 'pagegel'`** from the `pagegel` command. Files in a `.venv` on a
  synced Desktop can be marked hidden, and Python 3.12 and later ignore a hidden
  `.pth` file. Use the launcher, or a conda environment.

## Use

1. **Browse…** to the gel. Lanes, the analyzed range and a ladder on the gel are
   detected at once.
2. If the ladder was imaged separately, **Browse…** to that image. It is aligned
   using the faint ladder on the gel, and a message states how many bands matched
   and how closely.
3. Check the markers and lanes on the gel and drag anything that is off. Every
   change recalculates the results, and **Undo** (Cmd+Z) reverses it.
4. Name the lanes. **Up to** limits a lane to its smallest species, e.g. dimer.
   Clear **Bkg.** to keep a lane's background, or use **Remove background from all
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
| `profiles_raw.csv` | distance, apparent MW, and the intensity of the ladder and every lane as in the image: averaged across the lane, with no dust or background removal. **Save raw CSV** above the profiles writes only this file |
| `profiles_imagej.csv` | the layout of the ImageJ export (`Distance_(microns)`, `ladder`, lanes), for existing notebooks |
| `band_fractions.csv` | percentage, area and peak MW of each species; for a saturated lane these use the estimated peak, and the measured percentages follow |
| `ladder_calibration.csv` | marker distances and deviation from the fit |
| `gel`, `lane_profiles`, `ladder_calibration` `.png`/`.pdf` | figures |
| `session.json` | everything needed to reopen or repeat the analysis |

Intensities are on a 0-255 scale without rounding, so 16-bit precision is kept.

## Command line

From the `pagegel` folder. In a conda environment, use `pagegel` in place of
`.venv/bin/python -m pagegel`.

```bash
.venv/bin/python -m pagegel run --gel gel.tif --ladder ladder.tif --names bLG 3x-EDA 9x-EDA
.venv/bin/python -m pagegel export --session gel_analysis/session.json
```

Add `--flip-gel` or `--flip-ladder` to `run` to mirror an image.

## Method

The calculation is that of `example_data/SDS-PAGE_densitometry.ipynb`: average
across the lane, Hampel filter for dust, rolling background (6 mm), cubic fit of
log10(MW) against distance, and integration over distance between boundaries that
move to the nearest valley (within 1 mm).

- **Agreement.** Given the same pixel columns and marker positions, it returns the
  ImageJ profiles exactly and the notebook's percentages within 0.06 points
  (`tests/test_example.py`). Averaging the lane's width instead of one pixel
  column changes them by up to about 1.6 points in the example.
- **Accuracy.** On synthetic gels, fractions are within about 2 points of the
  truth. The background follows the lower edge of the noise, which slightly
  favors small bands.
- **Saturation.** Where a band reaches the detector's limit, its peak is estimated by
  fitting a split Gaussian (a separate width on each side, since bands tail) to the
  unsaturated rows. The lane is flagged, the estimate is drawn dashed, and the
  measured percentages are reported beside it. Unsaturated lanes of the example,
  clipped artificially to 55% of their height or more, return their percentages
  within 0.7 points and areas within 3%; uncorrected, they are off by up to 10
  points. If more than about half the height is missing, the estimate is marked
  rough; if the sides do not determine the band, none is given. Assumes that
  intensity is proportional to protein up to the limit. For a result that matters,
  use a shorter exposure. Switch it off under **Analysis settings**.
- **Ladder detection.** Candidate bands are chosen by height and by how smoothly
  their spacing changes down the gel.
- **Alignment.** Shift, rotation and scale maximize the correlation between the
  ladder image and the faint light bands; shift and scale are then refined band
  by band. The narrow ladder lane constrains rotation only weakly, which has
  little effect on the markers.

## Code layout

| Folder in `pagegel/` | Contents |
|---|---|
| `commands/` | what the program does, one module per action: setup, align, analyze, export, and images (reading and flipping) |
| `algorithm/` | the calculations: profiles, lanes, ladder, registration, calibration, bands |
| `files/` | reading images and sessions; writing tables, figures and previews |
| `gui/` | the local server and its page (`static/`, one script per part of the page) |
| `utility/` | data types shared by the other folders |

`cli.py` and `config.py` (every setting, and the ladder presets) are at the top.
Modules in `algorithm/` import only from `algorithm/` and `utility/` and do not read
or write files. `tests/test_layout.py` checks these rules.

```bash
.venv/bin/python -m pip install pytest httpx ruff
.venv/bin/python -m pytest -q
.venv/bin/ruff check pagegel tests
```
