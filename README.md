# Medicine Recognition System — Django implementation

Photograph the packaging of a medicine; get back what it is for and what not to
take it with.

The application reads the photograph with OCR, fuzzy-matches the text it finds
against the FDA's list of 22,251 NDC generic names, and looks the matched drug
up — in a local SQLite table first, and in the openFDA label API only if the
table has never seen it.

## Which version of this project is this?

There are two implementations. This is v0, and it is not the current one.

| | |
| --- | --- |
| **This directory (v0)** | the Django implementation, with MedRec, a Java Android app, in `medrec/`. Complete, tested, runnable. |
| **`Web/FastAPI/MedicineRecognitionSystem v1/`** | the FastAPI rewrite, with native Kotlin and Swift apps. This is the live one. |

The versions share one front end and differ in name and icon:

| | v0 (Django) | v1 (FastAPI) |
| --- | --- | --- |
| Web page | Medicine Recognition System | RxIntel |
| Phone apps | MedRec (Java) | SwetSandhya (Kotlin, Swift) |
| Icon | a capsule | a medicine bottle under a magnifying glass |

They share the pipeline and the data, and they diverge in the plumbing. Keep
this one if you want the Django version; it is not a stub and nothing in it is
half-finished. What it is not is the place to add features.

One thing that used to be said about this directory is no longer true, and is
worth stating because it was the stated reason to keep it. Its `review.md`
claimed the Django version fixed a path-traversal bug the FastAPI rewrite had
reintroduced, and that this version alone had the regression test for it. The
rewrite fixed that itself, more thoroughly, and the test here turned out to
prove nothing — see `review.md` for the evidence.

## Requirements

**Python 3.12 exactly — not 3.13 or newer.** `torch`, `opencv-python-headless`
and `scikit-image` publish no wheels for newer Pythons, so
`pip install -r requirements.txt` fails partway through with a confusing
"No matching distribution found". Check `python --version` before anything else.
`setup.bat` and `setup.sh` check it for you and stop if it is wrong.

Everything else is in `requirements.txt`. The EasyOCR weights are bundled in
`MRS/model/` (tracked with Git LFS — `git lfs pull` if they are missing), so
nothing is downloaded at runtime. The network is used only the first time a
particular drug is looked up.

## Running it

```bash
./setup.sh            # or setup.bat on Windows
DJANGO_DEBUG=1 python manage.py runserver
```

Then open <http://localhost:8000>.

**`DJANGO_DEBUG=1` is not optional for local use.** `DEBUG` defaults to *off*,
so that a deployment which sets no environment variables is not the insecure
one. With it off, Django redirects every request to `https://`, which nothing is
serving locally, and asks for a static-files manifest that `collectstatic` has
not built yet. Both are correct for a deployment and both make `runserver`
useless. The test suite handles this for itself (see below).

Setting up by hand, if you would rather not run the script:

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate          # source .venv/bin/activate on Linux/macOS
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata initial_medicines
```

## What it does with a photograph

1. The upload is read into memory and refused if it is empty or over
   `MAX_UPLOAD_BYTES` (10 MB by default) — Django itself imposes no such limit.
2. OpenCV decodes it. This, and nothing about the filename, decides whether the
   upload is an image.
3. Its MD5 digest is taken **from the uploaded bytes**. That digest is the
   image's identity for the rest of the request: it names the stored copy in
   `MRS/media/` and keys the OCR cache in `MRS/cache/`.
4. If `MRS/cache/<digest>.ocr` exists it is read; otherwise EasyOCR runs and the
   result is written there. This is why the second upload of the same photograph
   is immediate, and the first is slow.
5. Readings below `OCR_MIN_CONFIDENCE` or shorter than `OCR_MIN_TEXT_LENGTH` are
   dropped; the rest are lowercased.
6. Each reading is compared against every NDC generic name with
   `thefuzz.fuzz.ratio`; anything scoring above `DRUG_MATCH_THRESHOLD` is taken
   as a drug. About 0.2 s for a typical reading.
7. Each drug is looked up in the `medicines` table, and in openFDA only on a
   miss — in which case the answer is written back to the table.

**The client's filename is logged and then discarded.** It names nothing on
disk. It used to name everything, and `review.md` describes at length what that
cost; the short version is that a photograph with a non-ASCII filename was
answered with a different medicine's warnings.

## The HTTP interface

| | |
| --- | --- |
| `GET /` | the page |
| `GET /health` | `{"status", "timestamp", "version"}` |
| `GET /favicon.ico` | redirect to the hashed static asset |
| `GET /admin/` | Django admin over the cached medicines — `manage.py createsuperuser` first |
| `POST /api/upload` | the one that does the work |

`POST /api/upload` takes `multipart/form-data` with a `photo` field and is
CSRF-protected: send the page's `csrfmiddlewaretoken` as an `X-CSRFToken`
header. The bundled JavaScript already does.

On success:

```json
{
  "genericName": "Ibuprofen",
  "purpose": ["Pain reliever/fever reducer"],
  "do_not_use": ["If you have ever had an allergic reaction..."]
}
```

`genericName` is one comma-joined string; the other two are lists with one entry
per medicine found. Every failure is `{"error": "..."}` with one of:

| Status | Meaning |
| --- | --- |
| 405 | not a POST |
| 406 | no `photo` field in the request |
| 413 | larger than `MAX_UPLOAD_BYTES` |
| 415 | empty, or bytes OpenCV cannot decode as an image |
| 422 | decoded fine, but no text, no drug matched, or nothing known about it |
| 500 | OCR or an unexpected error — the message never contains the exception |

## Configuration

Tuning lives in `config/settings.py`:

| Setting | Default | Meaning |
| --- | --- | --- |
| `OCR_MIN_CONFIDENCE` | `25.00` | drop readings below this percentage |
| `OCR_MIN_TEXT_LENGTH` | `3` | drop readings this short or shorter |
| `OCR_LANGUAGES` | `["en"]` | EasyOCR language codes |
| `OCR_USE_GPU` | `False` | CUDA for OCR |
| `DRUG_MATCH_THRESHOLD` | `85` | minimum similarity for a match |
| `FDA_API_TIMEOUT` | `10` | seconds before an FDA request gives up |
| `MAX_UPLOAD_BYTES` | 10 MB | largest photograph accepted |

Deployment is by environment variable:

| Variable | Default | Meaning |
| --- | --- | --- |
| `DJANGO_DEBUG` | `0` | `1` for local development, and only there |
| `DJANGO_SECRET_KEY` | generated per process | see below |
| `MRS_MAX_UPLOAD_BYTES` | `10485760` | overrides `MAX_UPLOAD_BYTES` |
| `DJANGO_ALLOWED_HOSTS` | localhost only | comma-separated hostnames |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | localhost only | comma-separated, **with scheme** |
| `DJANGO_SECURE_SSL` | `1` | `0` if your host serves plain HTTP |

**On `DJANGO_SECRET_KEY`.** If it is unset, a random key is generated when the
process starts, and startup logs a warning saying so. Nothing breaks, but
nothing signed with it survives a restart and no two workers agree — so sessions
and password-reset links are unreliable until you set it. Set it in any real
deployment:

```bash
export DJANGO_SECRET_KEY="$(python -c 'import secrets;print(secrets.token_urlsafe(64))')"
```

There used to be a fixed fallback key committed in `settings.py`. Any
deployment that forgot the variable came up signing session cookies with a key
that anyone reading this repository could forge.

## Testing

```bash
python manage.py test
```

160 tests, about a second, no network and no OCR weights — `easyocr` is imported
only where it is used, so the suite never loads Torch. A fake reader is injected
where `easyocr.Reader` would be, which means `ImageProcessor` runs for real:
the cache is genuinely written to a temporary directory and genuinely read back.

`DJANGO_DEBUG` is not needed here. `config/test_runner.py` turns off the three
settings that `DEBUG=0` implies and that a test client cannot satisfy, and its
docstring says which and why.

Where the tests live:

| File | What it covers |
| --- | --- |
| `test_upload_endpoint.py` | the defects this project was fixed for, over HTTP |
| `test_views.py` | pages, CSRF, and every status the API can return |
| `test_uploads.py` | naming and validation on their own |
| `test_image_processor.py` | the OCR cache, its file format, the filters |
| `test_drug_matcher.py` | matching, against a small list and the real one |
| `test_drug_information.py` | local-first lookup and the write-back |
| `test_fda_client.py` | the openFDA response shapes |
| `test_models.py` | the `Medicine` row and the digest helper |
| `test_settings.py` | that the insecure defaults are gone |

The page has its own tests, for how label text is shown and spoken. They need
Node 22 or later and nothing else:

```bash
node --test tests/label.test.mjs
```

`app.css`, `app.js`, `label.js` and `speaker.js` are byte for byte the same in both
versions. Change one, and copy it to the other.

Eight of the nine tests in `test_upload_endpoint.py` were confirmed to fail
against the original code before any of it was changed. That is what makes them
worth keeping.

## Layout

```
├── manage.py
├── config/              settings, URLconf, WSGI/ASGI, the test runner
├── recognition/         the app: model, views, URLs, admin, migrations,
│   │                    fixtures, and tests/
│   └── fixtures/        initial_medicines.json — three seed rows
├── utils/
│   ├── image_processor.py   EasyOCR wrapper and the OCR cache
│   └── helper/
│       ├── uploads.py       what an upload is and what to call it
│       ├── hash_generator.py
│       ├── drug_matcher.py
│       ├── drug_information.py
│       ├── fda_client.py
│       └── medicine_database.py
├── templates/home.html
├── static/              the page's CSS and JavaScript, and the icons
├── tests/               the page's own tests, in JavaScript
├── MRS/
│   ├── database/        db.sqlite3 and ndc_generic-names.txt
│   ├── model/           EasyOCR .pth weights (Git LFS)
│   ├── cache/           <digest>.ocr — one per photograph seen
│   └── media/           <digest>.<ext> — one per photograph seen
├── tools/               sample photographs, the FDA dump, and the script
│                        that reduces the dump to the name list
├── medrec/              MedRec, the Android app in Java; see its own README
└── logs/application.log rotating, 5 MB × 3
```

`MRS/cache/` and `MRS/media/` are gitignored working data and grow without
bound; nothing prunes them. Both are keyed by content, so re-uploading the same
photograph adds nothing.

### Regenerating the drug name list

`MRS/database/ndc_generic-names.txt` is derived from the FDA's 245 MB NDC dump,
which is gitignored:

```bash
cd tools
python extract_generic_names.py
```

The script reads `drug-ndc.json` and writes `ndc_generic-names.txt` in the
current directory, so run it from inside `tools/` and move the result. The
shipped list has 22,251 lines and 17,252 distinct ones: the extractor
lowercases names after de-duplicating them, so names differing only in case
survive as duplicates. Harmless — it costs a little time per lookup.

## Two things this does not do

**It is not medical advice, and the page does not say so.** It reads packaging
and repeats what the FDA's label database says. It has no idea whether the
reading was right, and a bad photograph that OCRs into a real drug name will
produce a confident answer about the wrong medicine.

**It keeps every photograph it is given.** Uploads are written to `MRS/media/`
and never deleted.

## The Levenshtein coursework

Earlier versions of this README set out a task: replace `thefuzz` with three
hand-written Levenshtein implementations in `src/Levenshtein.py`, compare them,
and write up the analysis.

That was done — in the FastAPI version, not this one. `Web/FastAPI/MedicineRecognitionSystem v1/src/`
has the iterative, recursive and memoised implementations
plus a compiled C kernel, `benchmark_levenshtein.py` has the comparison, and
`tests/test_levenshtein.py` and `tests/test_levenshtein_native.py` cover them.
Here it only ever existed as an empty placeholder file, which has been removed.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `runserver` redirects to `https://` and nothing answers | set `DJANGO_DEBUG=1` |
| `Missing staticfiles manifest entry` | `DJANGO_DEBUG=1` locally, or `python manage.py collectstatic` |
| `no such table: medicines` | `python manage.py migrate` |
| Upload returns 403 | add your origin, with scheme, to `DJANGO_CSRF_TRUSTED_ORIGINS` |
| `DisallowedHost` | add the hostname to `DJANGO_ALLOWED_HOSTS` |
| `ModuleNotFoundError: easyocr` on upload, pages fine | expected shape — it is imported lazily; install it |
| OCR errors about missing weights | confirm the `.pth` files are in `MRS/model/`; `git lfs pull` |
| `No matching distribution found` during install | you are not on Python 3.12 — delete `.venv`, recreate with `py -3.12 -m venv .venv` |
| `gunicorn` missing on Windows | expected: pinned `sys_platform != "win32"` |
| First request very slow | expected: the OCR weights load on first use |
| Port in use | `python manage.py runserver 8001` |

## Licence

Free for personal, non-commercial use. You may use, study and modify this
software for yourself, but you may not use it commercially, and you may not
share or publish it, in its original form or modified. See [LICENSE](LICENSE)
for the full terms.
