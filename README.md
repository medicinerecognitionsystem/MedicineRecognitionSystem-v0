# Medicine Recognition System v0

Take a photo of a medicine packet to see what the medicine is for and who should avoid it.

This is the first version, built with Django and EasyOCR. It has a web page and an Android app,
[MedRec](medrec/README.md).

| Version | What is different |
| --- | --- |
| v0 (this one) | Django, EasyOCR |
| [v1](https://github.com/medicinerecognitionsystem/MedicineRecognitionSystem-v1) | FastAPI and our own name matching. Same web page and app |
| [v2](https://github.com/medicinerecognitionsystem/MedicineRecognitionSystem-v2) | RapidOCR, a new name list, a new page and new apps |
| [v3](https://github.com/medicinerecognitionsystem/MedicineRecognitionSystem-v3) | Rewritten in C++. The Android app reads the packet on the phone |

On our 143 test photos, v0 named every medicine correctly in 51 (36%). The
[website](https://medicinerecognitionsystem.github.io) compares all the versions. Claude, an AI model,
read the correct answers from the photos, and Manish Majhi then checked all 143.

**This is not medical advice.** The program can misread a packet or pick the wrong name, and a wrong
answer looks just like a right one. The label information is for US products, which may differ from
yours. Always read the packet, and ask a pharmacist or doctor if you are unsure.

## Requirements

- **Python 3.12.** Newer versions do not work, because some of the libraries have no builds for them.
- **Git LFS**, for the EasyOCR models in `MRS/model/`. If they are missing, run `git lfs pull`.
- An internet connection, to look up a medicine for the first time.

## Running it

```bash
./setup.sh            # or setup.bat on Windows
DJANGO_DEBUG=1 python manage.py runserver
```

In PowerShell, the second line is:

```powershell
$env:DJANGO_DEBUG = "1"; python manage.py runserver
```

Then open <http://localhost:8000>. The first scan is slow because the OCR models have to load.

`DJANGO_DEBUG=1` is needed on your own computer. Without it, Django uses its settings for a public
server and redirects every page to `https://`.

To set it up by hand:

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate          # source .venv/bin/activate on Linux/macOS
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata initial_medicines
```

## How it works

1. The upload is checked: it must be an image of at most 10 MB.
2. EasyOCR reads the text. The result is saved under the photo's MD5 digest, so the same photo is
   not read twice.
3. Unclear and very short readings are dropped.
4. The rest is compared with the FDA's list of 22,251 generic names, using `thefuzz`. A name that
   scores above 85 counts as a match.
5. Each medicine is looked up in the local database. If it is not there, the program asks openFDA and
   saves the answer.

Uploads are stored in `MRS/media/` and never deleted, so clear that folder yourself if you need to.

## The HTTP interface

| | |
| --- | --- |
| `GET /` | the page |
| `GET /health` | `{"status", "timestamp", "version"}` |
| `GET /favicon.ico` | redirects to the icon |
| `GET /admin/` | Django admin for the saved medicines; run `manage.py createsuperuser` first |
| `POST /api/upload` | reads a photo |

`POST /api/upload` takes `multipart/form-data` with a `photo` field. It is CSRF-protected, so send the
page's `csrfmiddlewaretoken` in an `X-CSRFToken` header.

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
| 500 | OCR or an unexpected error; the message does not include the exception |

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

If `DJANGO_SECRET_KEY` is not set, a random key is made each time the server starts, and sessions end
when it restarts. Set it on any real server:

```bash
export DJANGO_SECRET_KEY="$(python -c 'import secrets;print(secrets.token_urlsafe(64))')"
```

## Testing

```bash
python manage.py test
```

The 160 tests take about a second. They need no network and no OCR models, because a fake reader takes
EasyOCR's place.

| File | What it covers |
| --- | --- |
| `test_upload_endpoint.py` | uploads over HTTP, including bugs fixed earlier |
| `test_views.py` | pages, CSRF, and every status the API can return |
| `test_uploads.py` | naming and validation on their own |
| `test_image_processor.py` | the OCR cache, its file format, the filters |
| `test_drug_matcher.py` | matching, against a small list and the real one |
| `test_drug_information.py` | local-first lookup and the write-back |
| `test_fda_client.py` | the openFDA response shapes |
| `test_models.py` | the `Medicine` row and the digest helper |
| `test_settings.py` | that the default settings are secure |

The web page has its own tests, which need Node 22 or later:

```bash
node --test tests/label.test.mjs
```

v1 uses the same `app.css`, `app.js`, `label.js` and `speaker.js`. If you change one here, copy it there.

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

### Rebuilding the name list

`MRS/database/ndc_generic-names.txt` comes from the FDA's NDC data, a 245 MB file that is not in the
repository. Put it in `tools/` as `drug-ndc.json`, then:

```bash
cd tools
python extract_generic_names.py
```

This writes `ndc_generic-names.txt` in `tools/`. Move it to `MRS/database/`.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `runserver` redirects to `https://` and nothing answers | set `DJANGO_DEBUG=1` |
| `Missing staticfiles manifest entry` | `DJANGO_DEBUG=1` locally, or `python manage.py collectstatic` |
| `no such table: medicines` | `python manage.py migrate` |
| Upload returns 403 | add your origin, with scheme, to `DJANGO_CSRF_TRUSTED_ORIGINS` |
| `DisallowedHost` | add the hostname to `DJANGO_ALLOWED_HOSTS` |
| `ModuleNotFoundError: easyocr` on upload, pages fine | install it; it is only loaded when a photo is read |
| OCR errors about missing weights | confirm the `.pth` files are in `MRS/model/`; `git lfs pull` |
| `No matching distribution found` during install | you are not on Python 3.12: delete `.venv`, recreate with `py -3.12 -m venv .venv` |
| `gunicorn` missing on Windows | expected: pinned `sys_platform != "win32"` |
| First request very slow | expected: the OCR weights load on first use |
| Port in use | `python manage.py runserver 8001` |

## Licence

Free for personal, non-commercial use. You may use, study and modify the software for
yourself. You may not use it commercially, or share or publish it, modified or not. The full
terms are in [LICENSE](LICENSE).
