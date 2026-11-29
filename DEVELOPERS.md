# Boreas — developer guide

Building from source, installing local builds, cross-compiling for the MOD Dwarf, the
release / publishing workflow, and how the DSP works. **Using Boreas needs none of
this** — see the [README](README.md#install) to download a prebuilt bundle.

## Build & install

```bash
git clone --recurse-submodules <repo-url> boreas
cd boreas
make                               # build bin/boreas.{lv2,vst3,clap} (host toolchain)
MOD_DESKTOP_PLUGINS=/path/to/mod-desktop/plugins ./install.sh
```

Then restart MOD Desktop so it rescans plugins; Boreas appears under brand **Stefan**.

| Command | What it does |
|---|---|
| `make` | Build `bin/boreas.{lv2,vst3,clap}` with the host toolchain |
| `make beta` | Build the side-by-side `boreas-beta.lv2` variant (distinct URI/id) |
| `./install.sh` | Install into MOD Desktop's user-plugin dir (`BETA=1 ./install.sh` for the beta) |
| `make install` | Copy the LV2 to `/usr/lib/lv2/` (use `sudo`) |
| `make -C tests test` | Run the DSP unit tests |
| `make manual` | Render `docs/manual/*.html` → PDF via headless Chrome (commit both) |
| `make dwarf` | Cross-compile (Docker) + deploy to a connected MOD Dwarf |
| `make release version=x.y.z` | Build, package, tag, push, and create a GitHub release |
| `make clean` | Delete `bin/`, `build/` |

The `dwarf-*` targets need Docker; the one-time `make dwarf-image` builds the aarch64
cross-toolchain image (~30–60 min). Plain `make` builds all three desktop formats
(LV2 + VST3 + CLAP) with your host toolchain — copy the `.vst3` / `.clap` into `~/.vst3`
/ `~/.clap` to test in a DAW. The identity (name/brand/URI) lives in the top-level
[`Makefile`](Makefile) and [`DistrhoPluginInfo.h`](plugins/Boreas/DistrhoPluginInfo.h).

## Tests

A dependency-free `g++` harness lives in `tests/` (one `test_*.cpp` per component):

```bash
make -C tests test     # build and run all DSP unit tests
```

## Cutting a release

`make release version=x.y.z` builds the Patchstorage LV2 bundles and the PDF manual,
tags the commit, pushes, and creates the GitHub release.
GitHub Actions then cross-builds the desktop **VST3 / CLAP** for Linux, Windows, and
macOS (`.github/workflows/desktop-release.yml`, via DISTRHO's `dpf-makefile-action`)
and attaches them to the same release — macOS can't be built on a Linux machine, so
CI is their natural home.

**MOD unit bundles are built by CI too** (`.github/workflows/mod-release.yml`, see "MOD Cloud
Builder" above), from prebuilt mod-plugin-builder images, so no toolchain is assembled on the
runner. `make dwarf` stays the way to try a change on a connected Dwarf.

**Patchstorage bundles stay local.** `make release` builds them **on your machine** and uploads
them via `gh release create`: their platform images are already there and a build is ~10 s. So
one `make release` creates the release with those bundles, and CI appends the rest to it.

## Publishing to Patchstorage

Boreas can also be published to [patchstorage.com](https://patchstorage.com)'s LV2-plugins
platform (`linux-amd64`, `rpi-aarch64`, and `patchbox-os-arm32` targets):

- `make patchstorage-build` — cross-build all three bundles
- `make patchstorage-prepare` — assemble + inspect the upload payload before publishing
- `make patchstorage PS_USER=<username>` — build, prepare, and push (password prompted
  interactively)

See [`patchstorage-build/README.md`](patchstorage-build/README.md) for prerequisites and details.

## MOD Cloud Builder

[`mod-build/boreas.mk`](mod-build/boreas.mk) is a mod-plugin-builder recipe that
builds the tagged release from GitHub (`make release` bumps its tag). On each pushed tag,
[`.github/workflows/mod-release.yml`](.github/workflows/mod-release.yml) uses it twice:

- **units:** builds the MOD Duo, Duo X and Dwarf bundles with the prebuilt
  `cbix/mod-plugin-builder:<platform>` images and attaches them to the release.
- **cloud:** [`mod-build/cloud_build.py`](mod-build/cloud_build.py) sends it to the
  [MOD Cloud Builder](https://builder.mod.audio) as a persistent build (what its upload page does)
  and puts the returned install link, which installs the plugin from the browser onto a unit
  connected over USB, in the release notes. The README points at the latest release's link.

Both wait for the release `make release` creates. To redo an existing release, run the workflow by
hand (Actions > mod-release > Run workflow) with its tag; with a commit or branch instead, it only
builds, and the bundles are the run's artifacts.

The Duo and Duo X images (cbix publishes `modduo`, `modduox`, `moddwarf`, not the `-new` toolchains
the Cloud Builder uses) compile with GCC 4.9: no brace-initialising a struct whose members have
defaults (give it a constructor). `g++ -std=gnu++11 -fsyntax-only` on the plugin's sources catches it.

## modgui notes

The pedal GUI is a custom MOD modgui. A couple of MOD-specific gotchas are documented in
[`INSTRUCTIONS.md`](INSTRUCTIONS.md): the scanner requires a `screenshot`/`thumbnail` (it
segfaults otherwise), and custom knobs need a film-sprite shipped under `modgui/knobs/`.
The `screenshot-boreas.png` / `thumbnail-boreas.png` are rendered from the icon/stylesheet
via headless Chrome — re-render them if the UI changes.

## Controls

**Three footswitches** and a row of knobs:

| Footswitch | What it does |
|---|---|
| **Freeze** | Capture the current sound and sustain it. Each press **stacks another layer** (up to six). |
| **Hold** | **Momentary** freeze — sustains *only while held*, and thaws on release. Good for quick swells without leaving a layer behind. |
| **Clear** | Each press **removes the most-recent layer**. |

| Knob | What it does |
|---|---|
| **Speed** | Per-layer **volume** fade in/out time — from ~5 ms (instant) to ~4 s (slow swell). |
| **Layer** | Level each newly-stacked layer comes in at. |
| **Gliss** | **Pitch** slide-in (portamento): a new layer starts below pitch and glides up. 0 = no slide; max ≈ one octave over ~2 s. |
| **Tone** | Output high-cut. ~500 Hz (dark) → ~18 kHz (open); the default (~2 kHz) tames frozen high-frequency hiss. |
| **Move Rate** / **Move Depth** | **Movement** LFO — organic amplitude breathing + a subtle pitch shimmer. Rate ≈ 0.05–8 Hz. **Depth = 0 is off** (the freeze is then perfectly static). |
| **Dry** / **Effect** | Output mix of the dry input and the frozen signal. |

Up to **six layers** can be stacked; the total number of live partials across all layers
is capped (~96) so CPU stays bounded on the Dwarf no matter how many you stack.

*All three footswitches are momentary: **Freeze** and **Clear** fire once per press
(triggers), while **Hold** stays active only while pressed. The LV2 port-property
details are in [`INSTRUCTIONS.md`](INSTRUCTIONS.md).*

## How it works (DSP)

```
input ──► ring buffer (1 s) ──────────────────────────────► dry ──┐
                │  (Freeze press)                                  │
                ▼                                                  ▼
        capture 150 ms window                                  Dry × in
                │                                                  +
                ▼                                            Effect × wet ──► out
        ┌───────────────────────────────────────┐                ▲
        │ per layer (×6):                        │                │
        │   FFT → spectral peaks → oscillator    │── Σ ─► Tone ─► tanh
        │   bank  +  Movement  +  Gliss  +  fade  │   (high-cut)  (soft-limit)
        └───────────────────────────────────────┘
```

### 1. Continuous capture
The input is always written into a 1-second **ring buffer**. When you press **Freeze**,
the most-recent **150 ms** window is copied out and frozen — nothing is recorded ahead of
time, so the capture is "what you just played." (Only that 150 ms is used today; the rest
of the ring is reserved headroom for a future **Lookback** control — capturing a window
from *before* the stomp — which the capture path already supports. *TODO.*)

### 2. Spectral resynthesis (the core)
Each frozen layer is built by a **sinusoidal model** (`SinusoidalModel.hpp`):

1. The 150 ms window is **Hann-windowed** and run through an **8192-point FFT**.
2. **Spectral peaks** are picked (local maxima above −60 dB) and refined to sub-bin
   accuracy by **parabolic interpolation**, giving each partial a precise
   *frequency, amplitude, and phase*. Up to ~96 partials are kept.
3. A **minimum 60 Hz separation** is enforced between kept partials. This is the key to
   the smooth sound: a real recording smears each harmonic into a little cluster of
   neighbouring FFT peaks, and if you resynthesise those as steady tones they **beat**
   against each other — an amplitude flutter that sounds choppy/buzzy. Keeping only the
   strongest peak per ~60 Hz band removes the beating while preserving the timbre.
4. Playback is a **bank of steady sine oscillators** (one per partial, via a sine LUT
   driven by a fixed-point phase accumulator — cheap on the Dwarf's in-order CPU).
   There is no loop and no time-domain playback, so the sustain never repeats, drifts,
   or seams — it just holds.

The FFT runs only once, at capture; the per-sample cost is the oscillator bank.

### 3. Layer stack
Up to **six** layers play summed (`FreezeEngine.hpp`). Each **Freeze** press captures and
pushes a new layer; **Clear** removes the most-recent one; **Hold** is a momentary
footswitch that sustains a freeze only while it's held. The total live oscillator count
across all layers is capped (~96) so steady-state CPU stays bounded on the Dwarf. Each
layer has its own gain envelope:

- **Speed** sets the fade-in (on add) and fade-out (on remove/clear) time.
- **Gliss** gives a new layer a one-shot **pitch glide**: its oscillator frequencies
  start a fraction below pitch and ramp up (a portamento swoop). 0 = arrive at pitch.
- **Layer** scales the level a new layer enters at.

### 4. Movement (per layer)
`Modulator.hpp` adds life so the freeze isn't sterile. Each layer gets its own modulator:

- **Amplitude breathing** — the sum of two incommensurate parabolic-sine LFOs, so it
  drifts organically rather than ticking like a metronome (up to ±60 % at full depth).
- **Pitch shimmer** — a third, slower LFO detunes the partials by at most ≈ ±10 cents.
- Each layer seeds its own phases and a small (±6 %) rate offset, so **stacked layers
  shimmer independently**.
- **Depth = 0 returns exactly unity** — a true bypass, so with Movement off the freeze is
  bit-identical to the static resynthesis.

### 5. Tone, mix, and safety
The summed layers pass through a one-pole **high-cut** (`ToneFilter.hpp`), then a `tanh`
**soft-limiter** so stacking many layers can't hard-clip. The wet signal is mixed with the
dry input (**Dry**/**Effect**), and **flush-to-zero** is enabled on the audio thread so
decaying denormal floats can't cause CPU spikes / xruns at small buffer sizes.

## Compared to a spectral (phase-vocoder) freeze

A common way to build a freeze — e.g. [MrFreeze](https://github.com/romi1502/MrFreeze) — is
a **phase-vocoder spectral freeze**: capture one FFT frame's *full* magnitude spectrum, then
resynthesise by repeatedly **inverse-FFTing it with overlap-add**, advancing each bin's phase
per hop so successive frames stay coherent. Boreas takes the **sinusoidal-model** route
instead — it keeps only the spectral *peaks* as discrete partials and plays them on an
oscillator bank. Same starting point (FFT-analyse one moment), opposite philosophies:

| | Phase-vocoder freeze (e.g. MrFreeze) | Boreas (sinusoidal model) |
|---|---|---|
| What's frozen | the **full** magnitude spectrum (every bin) | ~96 **discrete peaks** |
| Partial frequency | quantised to the FFT **bin grid** | **sub-bin** (parabolic interpolation) |
| Resynthesis | inverse-FFT + overlap-add, **every hop** | **oscillator bank**, per sample |
| Steady-state CPU | an IFFT per hop, continuously | cheap oscillators (FFT runs once, at capture) |
| Smeared / close partials | kept (all bins) | **merged** (≥ 60 Hz apart) |

The practical upshot: the spectral approach reproduces the timbre *literally* (noise and all)
but carries the phase-vocoder's faint "glassy/watery" shimmer and an ongoing FFT cost. Boreas
distils the sound to its strongest partials at their true frequencies — losing some fine
texture, but giving a dead-steady, beating-free tone for almost no steady-state cost. The
≥ 60 Hz peak-merging is the deliberate fix for the inter-partial beating a full-spectrum
freeze leaves in.

## Code architecture

The DSP is header-only and framework-independent, so it can be unit-tested natively
without DPF or a host:

| File | Responsibility |
|---|---|
| `dsp/Constants.hpp` | Sample-rate-aware mappings (window length, speed/gliss/move-rate curves). |
| `dsp/CircularBuffer.hpp` | The input ring buffer + windowed capture. |
| `dsp/FFT.hpp` | Radix-2 iterative FFT. |
| `dsp/SinusoidalModel.hpp` | FFT peak analysis + steady oscillator-bank synthesis. |
| `dsp/Modulator.hpp` | Per-layer Movement LFO (breathing + shimmer). |
| `dsp/ToneFilter.hpp` | One-pole output high-cut. |
| `dsp/FreezeEngine.hpp` | Orchestrates capture, the layer stack, fades, gliss, movement, tone. |
| `BoreasPlugin.cpp` | DPF plugin: parameters, footswitch edge/hold logic, dry/wet mix. |
| `modgui/` | The MOD pedalboard GUI (HTML/CSS/JS + knob sprite). |
