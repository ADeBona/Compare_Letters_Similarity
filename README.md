# Letter Similarity

Compare handwritten letters and measure how similar they are, as an aid to identifying the scribe of a manuscript. Each letter is binarised, cleaned, normalised and aligned, then compared with five complementary measures that are combined into one score. A whole folder of letters can be compared pair by pair and grouped by hand.

**Use it in the browser: <https://adebona.github.io/Compare_Letters_Similarity/>** (nothing to install, images stay on your computer)

![Comparison of two samples of the letter A written by different hands](docs/compare_different_hands.png)

## Contents

- [Why this tool matters](#why-this-tool-matters)
- [Website](#website)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Usage](#usage)
- [How it works](#how-it-works)
- [Validation](#validation)
- [Limitations](#limitations)
- [Changes from version 1](#changes-from-version-1)
- [Development](#development)
- [Citation](#citation)

## Why this tool matters

Handwriting analysis plays a critical role in the study of ancient manuscripts and historical documents. Identifying the copyist or scribe behind a text can provide valuable insights into its provenance, authenticity, and historical context. Determining whether different manuscripts were produced by the same hand can help confirm or challenge hypotheses about their origins, authorship, and transmission through time.
This tool offers a systematic, computer-aided approach to quantifying handwriting similarities, supplementing traditional paleographic methods and providing researchers with objective evidence in their comparative analyses.

## Website

<https://adebona.github.io/Compare_Letters_Similarity/>

![The website comparing two letters](docs/website.png)

The website runs the same Python package as the command line, inside the browser with [Pyodide](https://pyodide.org). Nothing is sent to a server: the images are read and analysed on your computer, which matters for unpublished manuscripts. The first visit downloads about 40 MB (Python, NumPy, SciPy, OpenCV, scikit-image) and takes 20 to 60 seconds; later visits use the browser cache.

- **Two letters.** Drop two images, or click to choose them. Drag on an image to select one letter if it contains more. The page shows the similarity, the five measures, the overlap after alignment, and lets you download the report as PNG and the scores as JSON. Under Settings you can change the weight of each measure and turn off the alignment.
- **A set of letters.** Drop any number of images of the same letter, choose how many groups to form, and compare all pairs. The page shows the groups, the clustered similarity matrix and the most similar pairs, with the matrix and all pairs as CSV.

The site is built from `web/` by `scripts/build_site.py` and published by the `Website` workflow on every push to `main`. To run it locally:

```bash
python scripts/build_site.py
python -m http.server -d _site 8000    # open http://localhost:8000
```

## Installation

Python 3.10 or newer.

```bash
git clone https://github.com/ADeBona/Compare_Letters_Similarity.git
cd Compare_Letters_Similarity
pip install -e .
```

This installs the `letter-similarity` command and the `letter_similarity` Python package.

## Quick start

The `examples/A/` folder contains twelve synthetic samples of the letter A, four from each of three hands:

```bash
letter-similarity compare examples/A/A_hand_1_1.png examples/A/A_hand_1_2.png
letter-similarity matrix examples/A --clusters 3
```

The first command prints the scores and writes a report figure to `results/`. The second compares all 66 pairs, groups the letters into three clusters and writes the matrix below.

![Similarity matrix of twelve letters from three hands, grouped by hierarchical clustering](docs/matrix.png)

The clustering recovers the three hands without being told which sample comes from which.

## Usage

### Compare two letters

```bash
letter-similarity compare letter1.png letter2.png
```

```
A_hand_1_1 vs A_hand_1_2
  overlap      0.644   Dice of the aligned ink
  contour      0.670   distance between the stroke centre lines
  orientation  0.877   direction of the strokes (HOG)
  moments      0.916   Hu moments of the ink
  stroke       0.976   stroke width distribution
  SIMILARITY   0.817
```

| Option | Meaning |
|---|---|
| `--select` | Draw a rectangle around the letter in each image with the mouse. Use it when the image contains more than one letter. |
| `--no-align` | Do not rotate, scale or shift the second letter. |
| `--weights overlap=2,stroke=0` | Change the weight of each measure in the combined score (default: all 1). |
| `--json` | Print the report as JSON. |
| `--show` | Open the figure in a window. |
| `--out DIR` | Output folder (default `results/`): `<a>_vs_<b>.png` and `<a>_vs_<b>.json`. |

The same samples from one hand, for comparison with the figure at the top:

![Comparison of two samples of the letter A by the same hand](docs/compare_same_hand.png)

### Compare a folder

```bash
letter-similarity matrix folder/ --clusters 4
```

Every image in the folder (PNG, JPG, TIFF, BMP) is compared with every other one. Output in `results/`:

| File | Content |
|---|---|
| `similarity.csv` | Square matrix of the combined score |
| `pairs.csv` | One row per pair with the combined score and the five measures |
| `clusters.csv` | Group of each image (with `--clusters`) |
| `matrix.png` | Heatmap sorted by the clustering, with the dendrogram and the letters |

Prepare one image per letter, cropped loosely around it. Compare the same letter across hands (all the alphas, all the epsilons): the score says how alike two instances of a letter are, not which letter it is.

### Python

```python
from letter_similarity import compare_files

result = compare_files("alpha_ms1.png", "alpha_ms2.png")
print(result.total)       # combined score in [0, 1]
print(result.scores)      # the five measures
print(result.alignment)   # rotation, scale and shift applied to the second letter
```

### Old command

`python similarity.py image1.png image2.png` still works: it asks for the region of each letter with the mouse and shows the report.

## How it works

```mermaid
flowchart LR
    A["image"] --> B["grayscale<br/>Otsu threshold"]
    B --> C["remove specks<br/>and border bands"]
    C --> D["crop, centre,<br/>scale to 256 px"]
    D --> E["align: rotation ±10°,<br/>scale ±10%, shift"]
    E --> F["five measures"]
    F --> G["weighted mean"]
```

![Preprocessing steps](docs/pipeline.png)

**Preprocessing.** The image is converted to grayscale and binarised with Otsu's threshold. The ink is taken to be the less frequent class, so dark ink on light parchment and light-on-dark scans both work. Connected components smaller than 0.2% of the image are removed, as are thin bands along a whole edge (page borders, rulings, banners). The ink is cropped, its centroid placed at the centre of a 256 × 256 image, and scaled so that its longer side is 80% of the image.

**Alignment.** The second letter is rotated (up to ±10°), scaled (±10%) and shifted to maximise its overlap with the first. The limits are deliberate: a larger rotation would also remove the slant, which is a characteristic of the hand.

**Measures.** Each is in [0, 1], 1 meaning identical.

| Measure | What it captures | Definition |
|---|---|---|
| `overlap` | Overall form | Dice coefficient of the aligned ink, 2\|A∩B\| / (\|A\| + \|B\|) |
| `contour` | Path of the strokes, independent of pen width | Modified Hausdorff distance d between the skeletons, as exp(−d / 10 px) |
| `orientation` | Direction of the strokes in each region | Cosine similarity of HOG descriptors (12 orientations, 32 px cells) |
| `moments` | Global shape, invariant to position, scale and rotation | Hu moment distance I (OpenCV `matchShapes`, method I1), as exp(−I / 0.02) |
| `stroke` | Pen width and pressure | Intersection of the histograms of stroke width relative to letter size |

The combined score is the weighted mean of the five measures.

## Validation

The measures were tested on synthetic letters (A, N and H) written by three simulated hands that differ in slant, proportions, pen width, crossbar height and stroke curvature, with random variation between samples of the same hand. Fifteen samples per letter give 90 same-hand and 225 different-hand pairs.

![Distribution of the scores for same-hand and different-hand pairs](docs/validation.png)

| Measure | Mean, same hand | Mean, different hands | AUC |
|---|---|---|---|
| overlap | 0.86 | 0.38 | 1.00 |
| contour | 0.82 | 0.29 | 1.00 |
| orientation | 0.91 | 0.64 | 1.00 |
| moments | 0.86 | 0.44 | 0.92 |
| stroke | 0.78 | 0.06 | 1.00 |
| **similarity** | **0.85** | **0.36** | **1.00** |

AUC is the probability that a same-hand pair scores higher than a different-hand pair. The figures and the table are produced by `scripts/make_figures.py`.

## Limitations

- The validation uses synthetic letters. Real manuscripts add ink fading, abbreviations, ligatures, damage and variation within one scribe that these tests do not cover. Treat the score as one piece of evidence next to palaeographic judgement, not as an identification.
- Compare instances of the same letter. Scores between different letters are not meaningful for attribution.
- Binarisation assumes the letter stands out from the background. For very faded or stained manuscripts, enhance the contrast before running the tool, or use `--select` to exclude neighbouring letters and damage.
- Small letters lose detail. Compared with itself at full resolution, a synthetic letter downscaled to about 70 px in height scores 0.94, and to about 40 px 0.86, close to the typical same-hand score. Scan at a resolution where the letters are at least about 80 px high.

## Changes from version 1

Version 1 computed the score with `cv2.findContours` on the grayscale crop, without binarising it. With a light background, the "contour" found was the border of the selected rectangle, or a speck of noise, and not the letter. The score therefore measured the shape of the selection: two empty white rectangles of the same sizes as the two crops in the old example scored 83.9%, more than the two letters themselves (54.1%). Version 2 rewrites the tool:

- binarisation, cleaning and normalisation before any measure;
- alignment of the two letters;
- five measures instead of one, all bounded in [0, 1] (the old `(1 − I) × 100` could be negative);
- comparison of a whole folder with clustering;
- command line and Python package, synthetic examples, tests and continuous integration;
- a website that runs the whole analysis in the browser;
- example images generated by the tool itself instead of downloaded stock images.

## Development

```bash
pip install -e ".[test]"
pytest -q tests
python scripts/make_figures.py    # regenerate examples/ and docs/
```

The tests check invariance to position, scale and ink polarity, recovery of small rotations, removal of border bands, that same-hand pairs score higher than different-hand pairs, and the command line end to end. They run on Linux, macOS and Windows on every push.

```
letter_similarity/
├── preprocess.py   loading, binarisation, cleaning, normalisation, region selection
├── metrics.py      alignment and the five measures
├── plots.py        report and matrix figures
├── synth.py        synthetic handwritten letters
├── web.py          entry points used by the website
└── cli.py          letter-similarity command
web/
├── index.html, style.css, app.js   the page
└── worker.js                       loads Pyodide and runs letter_similarity in the background
```

## Citation

If you use this tool, please cite it as (see also `CITATION.cff`):

De Bona, A. (2024). *Letter Similarity: comparing handwritten letters for palaeographic analysis* (version 2.0). GitHub repository. https://github.com/ADeBona/Compare_Letters_Similarity

## License

MIT, see [LICENSE](LICENSE).
