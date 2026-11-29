# Photos and images

Every photo shown in this repo, where it comes from and its licence. No CropAndWeed photo is in this repo: their terms do not allow sharing.

2SeasonWeedDet8: Yuzhen Lu, Michigan State University, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), [zenodo.org/records/10762138](https://zenodo.org/records/10762138). P numbers are the demo photos in SGP `outputs/rover_print_demo/final_selection.json`; original file names are from `outputs/vlm_v2_20261112/splits/val_select.tsv` (val_select, the development split; not used in training).

## README images

| Image | What | Source file | Dataset | Licence |
|---|---|---|---|---|
| [`images/chase.gif`](images/chase.gif) | Footer animation of `/ui` (2.3.2), recorded with Playwright | `app/static/ui.html` | own work | Apache 2.0 (this repo) |
| [`images/gallery.jpg`](images/gallery.jpg) | Six photos marked by service 2.3.2, see below | | | |
| [`images/hero.png`](images/hero.png) | `/ui` result for P01, 2.3.2, 1280 px, light theme | `20221009_iPhoneSE_YL_43.jpg` (P01) | 2SeasonWeedDet8 | CC BY-NC 4.0 |
| [`images/ask.png`](images/ask.png) | `/ui` Ask card for P01, "How many Goosegrass?" and its checked answer, 2.3.2, 1400 px, light theme | `20221009_iPhoneSE_YL_43.jpg` (P01) | 2SeasonWeedDet8 | CC BY-NC 4.0 |
| [`images/architecture.png`](images/architecture.png) | Architecture diagram, built by [`tools/architecture/`](../tools/architecture/) | P01 photo, its `/describe` overlay, `/ui` and chat screenshots | 2SeasonWeedDet8 | CC BY-NC 4.0 |

### Gallery tiles (`images/gallery.jpg`)

Left to right, top row first.

| Tile | Photo | Source file | Dataset | Licence |
|---|---|---|---|---|
| 1 (top left) | P01, Goosegrass and Carpetweed | `20221009_iPhoneSE_YL_43.jpg` | 2SeasonWeedDet8 | CC BY-NC 4.0 ([zenodo](https://zenodo.org/records/10762138)) |
| 2 (top middle) | Goosefoot seedling | Web photo found by the author, marked by service 2.3.2. Source: TODO | | |
| 3 (top right) | P03, Morning glory | `20220711_212553758_iOS.jpg` | 2SeasonWeedDet8 | CC BY-NC 4.0 ([zenodo](https://zenodo.org/records/10762138)) |
| 4 (bottom left) | P04, Ragweed | `20221006_iPhoneSE_YL_143.jpg` | 2SeasonWeedDet8 | CC BY-NC 4.0 ([zenodo](https://zenodo.org/records/10762138)) |
| 5 (bottom middle) | Test photo | Web photo found by the author, marked by service 2.3.2. Source: TODO | | |
| 6 (bottom right) | P06, Spotted spurge and Waterhemp | `20220909_iPhoneSE_YL_37.jpg` | 2SeasonWeedDet8 | CC BY-NC 4.0 ([zenodo](https://zenodo.org/records/10762138)) |

## Other images in `docs/images/`

| Image | What | Source file | Dataset |
|---|---|---|---|
| [`images/phone.png`](images/phone.png) | `/ui` result for P01 on a 390 px phone, 2.3.2 | `20221009_iPhoneSE_YL_43.jpg` (P01) | 2SeasonWeedDet8 |
| [`images/hero_single.png`](images/hero_single.png) | 3 Waterhemp plants, masks, legend and cited advice (2.2.0 UI) | `20220825_iPhoneSE_YL_8.jpg` | 2SeasonWeedDet8 |
| [`images/example_overlay.png`](images/example_overlay.png) | `/describe` overlay: 3 Waterhemp plants | `20220825_iPhoneSE_YL_8.jpg` | 2SeasonWeedDet8 |

## Sample photos on the page

The 3 sample photos in `app/static/samples/` are unchanged copies of val_select photos (development set), all from 2SeasonWeedDet8.

| File | Original photo | Dataset |
|---|---|---|
| `sample-1.jpg` | `20221011_iPhoneSE_YL_32.jpg` | 2SeasonWeed |
| `sample-2.jpg` | `20220908_iPhoneSE_YL_86.jpg` | 2SeasonWeed |
| `sample-3.jpg` | `20220825_iPhoneSE_YL_8.jpg` | 2SeasonWeed |
