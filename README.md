# LazySatelliteAssistant

A small app for building biomass training data from satellite images and GEDI. You pick a site (or draw one on
a map), choose which satellite bands to include and which land cover to keep GEDI shots for, and the app:

1. exports the chosen bands plus GEDI L4A AGBD on a 10 m grid from Earth Engine to **your** Google Drive, one
   GeoTIFF per year;
2. downloads the files to your PC;
3. builds the matching GEDI `shot_number` raster for each year and checks it against the GEDI band;
4. uploads both to a Hugging Face dataset: **your own** repo, or the project's default one through pull requests;
5. deletes the files from your Drive (and optionally from your PC).

With Sentinel-2 + Sentinel-1, files are about 1 GB per 1,000 km² per year, so downloads and uploads take a while.

## One-time setup

You need your own Google Cloud project, your own Drive and your own Hugging Face account.

1. **Python:** nothing to do if you start the app with `Start (Windows).bat` or `Start (Mac).command`; they
   install everything. To run it from a terminal instead, install **Python 3.13** and, in this folder:
   ```
   pip install -r requirements.txt
   ```
   (Newer Python versions may fail to install `pywebview` on Windows.)
2. **Google Cloud project:**
   - create a project (or use an existing one) at [console.cloud.google.com](https://console.cloud.google.com)
     and register it for Earth Engine at
     [code.earthengine.google.com/register](https://code.earthengine.google.com/register) (noncommercial use is
     free);
   - in that project, enable the **Google Drive API** (APIs & Services → Library → Google Drive API → Enable).
     The app reads and deletes the exported files through it.
3. **Hugging Face:** create an account and a token with **write** access at
   [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens). With a fine-grained token, give it
   write access to your dataset repo (and permission to open pull requests if you upload to someone else's).
4. Start the app (see below) and fill in the sidebar:
   - **Earth Engine project:** your project id, then **Sign in and save**. Google sign-in opens
     in your web browser. **Tick every permission box**: Drive access is needed, not only Earth Engine. Then go
     back to the app window.
   - **Hugging Face:** paste the token and **Save token**.
   - **Dataset repo:** type `username/repo-name` and **Save repo** (see
     [Where uploads go](#where-uploads-go)).

   All three are saved to `.env` in this folder (see `.env.example`). `.env` is gitignored; never commit it or
   share your token.

The preset site **CaMau** uses an Earth Engine asset in the maintainer's project. If it fails with a permission
error, ask the maintainer to share the asset with your Google account.

## Running

Double click `Start (Windows).bat` or `Start (Mac).command`. The first time, it installs
[uv](https://docs.astral.sh/uv/), Python 3.13 and the requirements, so it takes a few minutes. The app then opens
in its own window. Or, from a terminal in this folder:

```
python desktop.py
```

To stop the app, close its window; you are asked to confirm first. Closing it while **Download & upload** runs
interrupts that step; start the app again and press the same button to continue (see
[Run the job](#3-run-the-job)). **After pulling code changes, close the window and start the
app again.**

On Windows the window uses Microsoft Edge WebView2, which comes with Windows 11. On an older Windows 10 PC, if no
window appears, install the
[WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/).

To use the app in a browser instead, run `python -m streamlit run app.py`.

### 1. Choose a site

- **Pick a site:** choose a preset or a site you saved earlier, then **Use this site**.
- **Draw a new site:** draw a rectangle with the square tool, type a country and a name (both go into the file
  names), then **Save this site**. The caption shows its area and whether it will be cut into pieces.

Sites larger than the tile size (10,000 km² by default) are cut into pieces, and only pieces with enough of the
chosen land cover (see **GEDI mask** below) are exported. Each piece is uploaded under `<SITE>/<SITE><n>/` on
Hugging Face.

### 2. Choose bands, mask and years

**Satellite bands:** any combination of the following. Bands are always stacked in this order, with
`GEDI_AGBD` as the last band.

| Choice | Bands | Notes |
| --- | --- | --- |
| Sentinel-2 | `S2_B1` … `S2_B12` (12 bands) | surface reflectance, 0–1; yearly median of clear pixels |
| Sentinel-1 | `S1_VV`, `S1_VH` | ascending IW; yearly median |
| Landsat | `LANDSAT_B1` … `LANDSAT_B7` | Landsat 8 Collection 2 surface reflectance, **unscaled**: multiply by 0.0000275 and subtract 0.2 for reflectance |
| Canopy height | `ETHCanopyHeight` | ETH global canopy height, metres. **2020 only**, so only 2020 can be chosen with it |
| DEM | `COPERNICUS_DEM` | Copernicus GLO-30 elevation, metres |

**GEDI mask:** which GEDI cells keep their AGBD value. A 25 m GEDI cell is kept only if at least the *min
fraction* (a setting, 1.0 by default) of it is the chosen
[ESA WorldCover](https://esa-worldcover.org) class:

| Mask | WorldCover class |
| --- | --- |
| Mangrove | 95, mangroves |
| Wetland | 90, herbaceous wetland |
| Upland Tropical | 10, tree cover |

If a year ends as `no_gedi`, the mask may be too strict for the site: lower its min fraction in **Settings**.

**Years:** each year runs from 25 July to 25 July of the next year. For a first test, pick one.

### 3. Run the job

1. **Start exports.** Earth Engine starts one export per year (and per piece). They run on Google's servers,
   so you can close the app and come back later. You can also watch them in the Tasks tab of the
   [Earth Engine Code Editor](https://code.earthengine.google.com).
2. **Refresh status** shows progress. A row changes to `exported` when its export has finished.
3. **Download & upload** downloads the finished exports, builds the `shot_number` files, uploads to Hugging
   Face and cleans up Drive. Keep the app open while it runs.

The **stage** column shows where each year is:

| Stage | Meaning |
| --- | --- |
| `started` / `running` | export running on Earth Engine |
| `exported` | export finished, waiting for **Download & upload** |
| `downloaded` | files on your PC |
| `shots_done` | `shot_number` file built and matched |
| `pushed` | uploaded to Hugging Face |
| `cleaned` | done; Drive copy deleted |
| `no_gedi` | no usable GEDI shots that year; nothing to export |
| `failed, ...` | the error message follows; see below |

Progress is saved in `work/jobs/` after every step. If the app or your PC stops, start it again, pick the same
site and press the same button. Finished steps are skipped.

A site keeps one job, holding the bands and mask chosen when it was last started. Starting the same site again
with a different choice switches the job to that choice; files already made for the earlier choice are kept,
under their own names.

### If a row says `failed`

Fix the cause (sign-in, token, disk space, network), then press **Start exports** again for that site. Files
already on your PC are detected and the job continues from there; nothing is exported twice.

## Settings

The **Settings** panel in the sidebar overrides the defaults for you only (saved in `settings.env`): cloud
limit, GEDI min sensitivity, min fraction for each mask, max site area, tile size and the minimum land cover
area a piece needs to be kept, for each mask. **Reset** goes back to the defaults. Settings lock once exports
have been started for the selected site, so one job is never built with two sets of settings.

Defaults (years, date window, band lists, dataset repo, …) are in `s1_s2_gedi/config.py`. Preset sites are in
`s1_s2_gedi/presets.py`.

## Where uploads go

Uploads go to the **Dataset repo** saved in the sidebar. If none is saved, the default from
`s1_s2_gedi/config.py` is used.

- **Your own repo** (your username or one of your organisations): files are committed directly. If the repo
  doesn't exist yet, **Save repo** creates it as a **private** dataset.
- **Someone else's repo**: each upload opens a **pull request** for the owner to review and merge. Don't upload
  the same site and year again before your PR is merged, or you'll open a duplicate PR.

The sidebar shows which repo is used and whether it uploads directly or opens pull requests.

## Where files go

Each band and mask choice has its own name: the band codes (`S1`, `S2`, `L8` for Landsat, `CH` for canopy
height, `DEM`) in alphabetical order, then the mask (none for Mangrove), then `GEDI`. For example
`S1_S2_GEDI` (Sentinel-1 + Sentinel-2, mangrove) or `CH_L8_Wetland_GEDI` (Landsat + canopy height, wetland).
Below, `<product>` stands for that name.

```
work/
  sites/<country>/<name>.json              sites you drew
  jobs/<country>_<name>.json               job progress
  tiling/<country>/<name>[_<mask>].json    how a big site was cut into pieces, per mask
  data/<country>/<site>/<product>/         downloaded rasters (deleted after upload if the box is ticked)
  data/<country>/<site>/shot_number/       shot_number rasters, shot tables, check reports
```

- Rasters are named `<country>_<site>_<year>_<year+1>_<product>.tif` and go to the Drive folder
  `Biomass_<country>_<site>_<product>`.
- Shot-number files depend only on the mask: `<country>_<site>_<year>_<year+1>[_<mask>]_GEDI_shot_number.tif`.

On Hugging Face: `<site>/<product>/` and `<site>/shot_number/`.

## Downloading the dataset on a server

`scripts/get_regions.py` downloads chosen sites from a Hugging Face dataset, for example onto an HPC server:

```
read -s -p "Paste HF token: " HF_TOKEN; echo; export HF_TOKEN
python3 scripts/get_regions.py --repo username/repo-name CaMau CanGio
```

`--repo` can be left out if `HF_REPO_ID` is set in the environment. Files land under the `OUT` folder set at
the top of the script; downloaded files are skipped, so it can be re-run after a dropped connection.
