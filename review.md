# Medicine Recognition System (Django) — remediated 2026-09-25

First reviewed 2026-09-04. Worked on `cleanup/2026-09-25`. 160 tests, all
passing; eight of the nine in `recognition/tests/test_upload_endpoint.py` were
confirmed to fail against the original code first.

This project had no git repository. One was created, and the original code is
the first commit, so `git diff fb1b728` shows exactly what changed.

---

## Corrections to the first review

Three of its claims were wrong, and they mattered, because together they were
the entire stated reason for keeping this directory.

### 1. The P1 was already fixed, and fixed better than the remedy proposed

The review's headline finding was that this version sanitises the upload
filename and the FastAPI rewrite does not, and that the fix is to port
`get_valid_filename(Path(photo.name).name)` forward.

Read `Web/FastAPI/MedicineRecognitionSystem v1/routes/api.py` before believing this. The
rewrite does not sanitise the filename — it **does not use it at all**. The
stored name is generated, the digest is taken from the bytes, and
`utils/helper/uploads.py:safe_join` refuses anything that is not one plain path
component. `tests/test_upload_endpoint.py` and `tests/test_uploads.py` cover
both the relative-traversal and the absolute-path cases.

Porting the review's remedy would have replaced a stronger fix with a weaker
one. Not using a value is better than sanitising it.

### 2. The regression test the review praised tests nothing

`recognition/tests.py:105`,
`test_upload_filename_cannot_escape_the_temp_directory`, was named as evidence
that this implementation had better proof of correctness. It uploads a photo
called `../../escaped.png` and asserts no file appears above `BASE_DIR`.

**It passes with the sanitising line deleted.** Confirmed by deleting it and
running the test. Django's `UploadedFile._set_name` calls `os.path.basename`
before any view sees the name, so by the time `get_valid_filename` ran there was
nothing left to strip. The test measured Django.

That does not make `get_valid_filename` useless — `posixpath.basename` does not
treat a backslash as a separator, so on a Linux host the call did remove
something Django had not. It makes the *test* useless, which is the claim the
review rested on.

### 3. "Diff the sixteen tests and port anything missing" pointed the wrong way

The suite here was 16 methods against the rewrite's larger one, and the review
asked for anything missing to be carried forward. The direction is backwards:
the rewrite is ahead, and `uploads.py` in this project is adapted from it.

What the 16 actually were: every upload test patched
`ImageProcessor.process_image` out entirely. That is the method the cache key,
the cache file, the filename handling and the confidence filter all live in, so
what those tests exercised was the twenty lines of response assembly after it.
They also wrote into the real `MRS/media` and `MRS/cache`, so a second run could
be answered by the first run's cache.

**The rule this is another instance of: a passing suite is evidence about what
it covers, not about the project.** `Quadratic Parser/QIC` established it with
152 tests that never called the solver. This is the same shape at a smaller
scale, with the added twist that the one security test was cited in a review as
a reason to keep a directory alive.

---

## What was wrong, and what was done

### P1 — a photograph with a non-ASCII filename was answered with another medicine's warnings

The whole chain, because no single link looks like a bug:

1. The upload path built the temporary path out of the client's filename.
2. `cv2.imwrite` takes a narrow-character path. Given a name with a character
   outside the system code page it **returns `True`** and writes the file under
   the Latin-1 reading of that name's UTF-8 bytes — `café.png` lands on disk as
   `cafÃ©.png`. Verified: `imwrite=True, Path(name).exists()=False`, and the
   mojibake files were recovered from `MRS/temp` and their code points dumped.
3. The caller then hashed the path it had asked for. `HashGenerator.generate_md5`
   opened it, got `FileNotFoundError`, and — by design — returned `""`.
4. That empty digest was used unchecked as the OCR cache key. Every upload whose
   filename was not ASCII shared the single cache entry `.ocr`.
5. So the first such upload wrote it and **every one after that was served the
   first one's OCR reading**: a different drug's purpose and warnings, HTTP 200,
   nothing logged as an error.

Reproduced as `NonAsciiFilenameTests.test_two_different_images_with_non_ascii_names_get_their_own_readings`,
which against the original code returns `Ibuprofen` where it should say
`Paracetamol`. That is the wrong-medicine outcome written as an assertion rather
than a crash, which is what makes it worth having.

Fixed by not using the filename. It is logged and dropped; the digest comes from
the uploaded bytes; the storage name is that digest plus an extension sniffed
from the signature.

### P1 — a valid photograph was rejected for what it was called

`cv2.imwrite` picks its encoder from the extension. A perfectly decodable image
named `blob`, `notes.txt` or `pill.tar.gz` had no writer, raised inside the
decode block, and came back as **415 "Invalid image format"** — one line after
`cv2.imdecode` had read it without complaint.

`blob` is what a browser sends when a `Blob` with no `File` behind it is
appended to a `FormData`.

Confirmed over a real socket both before and after: `blob`, `notes.txt` and
`pill.tar.gz` now return the correct medicine.

### P2 — the OCR cache was keyed by the filename as much as by the picture

Because the temporary file was named by the request, the digest depended on the
extension as well as on the pixels. The same photograph sent as `a.png` and as
`a.jpg` was re-encoded two different ways, hashed to two different values, and
OCR'd twice. Measured: four different digests for one array written as `.png`,
`.jpg`, `.bmp` and `.webp`.

### P2 — two uploads sharing a filename interfered with each other

`cv2.imwrite` then `generate_md5` on the same path is a write and a read with no
lock between them, and the path was chosen by the client. Two concurrent
requests for `pill.png` could have the second overwrite the first between its
write and its hash, so it hashed the other request's image. `runserver` is
threaded by default and `gunicorn` is in `requirements.txt`.

Gone with the temporary file, which existed only to be hashed. Nothing else read
it, and nothing ever deleted it either.

### P2 — the second of two photographs with one name was silently discarded

`_save_image` skipped a path that already existed. While the name came from the
request that meant "the same *filename*", so `MRS/media` kept the first
photograph called `pill.png` for ever. It is now the picture's digest, so
"already there" means the same picture and skipping is correct.

### P2 — the OCR cache was written in the platform's locale encoding

`open(cache_path, "w")` with no `encoding`. On Windows that is a single-byte
code page: a reading containing a character outside it raised
`UnicodeEncodeError` on the way in, which `process_image` caught and turned into
`None`, which the view turned into a **500 — for an image the model had read
perfectly well**. A cache written on a UTF-8 host was also unreadable on a
Windows one. Both ends are explicitly UTF-8 now.

### P2 — one bad cache file failed that image for ever

An unparseable cache raised, became a 500, and nothing removed the file — so
every later upload of that same photograph hit it again. One truncated write
from a killed process or a full disk was enough. An unreadable or empty cache
file is now a miss: logged, and the OCR simply runs again.

### P2 — an openFDA field that was present and empty discarded the whole label

`res.get("purpose", [""])[0]` guards against the key being absent and against
nothing else. openFDA returns fields that are present and empty; the resulting
`IndexError` was caught several frames up, so the entire label was thrown away
and the user was told **no medicine had been detected** for a drug the FDA had
answered for. The same expression subscripts a bare string to its first letter,
storing "Pain reliever" as `"p"`. Both go through one helper now.

### P2 — the settings were insecure by default

Both from the first review, and both real.

`DEBUG` defaulted to on, so one forgotten environment variable published the
source, the settings and the SQL of every failing request. It defaults to off.

`SECRET_KEY` fell back to a fixed `django-insecure-...` literal committed here,
so a deployment that forgot the variable signed session cookies with a key
anyone reading the repository could forge.

**The review's proposed remedy — raise when `DEBUG` is false and the variable is
unset — was not taken, deliberately.** It would mean a fresh clone could not run
its own tests or apply its own migrations without first inventing a key, and it
guards a weaker property than the alternative: a per-process random key is
already unforgeable, it merely does not persist. So the fallback is generated,
and startup logs a warning when `DEBUG` is off and no key was supplied. There is
no longer a key to know, which is stronger than a loud failure.

`0.0.0.0` is out of `ALLOWED_HOSTS`. It is an address to bind to, never a `Host`
header a client sends.

Flipping the `DEBUG` default has consequences the review did not mention, and
they are the kind that get a security setting quietly reverted. Three settings
derive from `DEBUG` at import time and all three break a test client rather than
anything real: `SECURE_SSL_REDIRECT` answers every request with a 301 to an
`https://` URL nothing is listening on, and WhiteNoise's manifest static storage
needs `collectstatic` before `{% static %}` resolves. They are undone in
`config/test_runner.py` rather than with an "if we are being tested" branch in
`settings.py`, because that branch is how the setting stops applying in
production too. Local development now needs `DJANGO_DEBUG=1`, which the README
and both setup scripts say.

### P3 — there was no upload size limit at all

Django has none that applies. `FILE_UPLOAD_MAX_MEMORY_SIZE` only decides memory
versus disk and `DATA_UPLOAD_MAX_MEMORY_SIZE` excludes file fields. Now
`MAX_UPLOAD_BYTES`, 10 MB, `MRS_MAX_UPLOAD_BYTES` to override, 413 on refusal.

### P3 — the results list was built by interpolating into `innerHTML`

**This is the one UI-adjacent change in this pass, and it is flagged here
because the standing rule is business logic only.** Nothing about the layout,
the styling, the copy or the interaction changed; the same `<li>` elements
appear with the same text.

The label prose reaches the page from openFDA, which derives it from SPL XML, so
it can carry markup and entities the browser then acts on. Checked in real
Chrome: `see <b>warnings</b>` displays as "see warnings", and a literal `&amp;`
displays as `&`.

**The first version of this note was wrong and is corrected here.** It claimed
`do not give to children <2 years` would be swallowed. It is not — `<` followed
by a digit cannot open a tag, and the HTML parser treats it as text. Chrome says
so. Nothing in the three rows cached here triggers the real cases either, so
this is latent rather than observed.

---

## Structure and tidying

- `src/Levenshtein.py` was a 0-byte file nothing imported, left as a placeholder
  for the coursework task the old README set out. **That task was completed in
  the FastAPI version** — three implementations, a compiled C kernel,
  `benchmark_levenshtein.py` and two test files. Removed here, with the README
  saying where the real one is.
- `test/` was not tests. It held two sample photographs, the 245 MB FDA dump and
  the script that reduces the dump to the name list — sitting next to
  `recognition/`, which does hold tests. It is `tools/` now, matching the
  FastAPI version, and `generic_name-extractor.py` has lost the hyphen that
  stopped it being importable. `.gitignore` updated.
- `requirements.txt` pinned **both** `opencv-python` and
  `opencv-python-headless`. They install the same `cv2` module, so whichever pip
  wrote last decided which build was imported. Headless only now.
- `MRS/temp/` is orphaned: nothing writes there any more, and `.gitkeep` is
  removed. The directory is still on disk with three images from the author's
  own runs in it. **Delete it whenever you like** — it was left alone because
  the files are not mine to remove.

---

## Deliberately not done

**The FDA query is still built by string interpolation.**
`f'{self.BASE_URL}"{query_name}"'` puts a generic name straight into a URL with
no quoting. Checked: **not one of the 22,251 names contains `&`, `#` or `?`**,
and `requests` percent-encodes spaces and commas, so there is nothing reachable
here. Adding `urllib.parse.quote` would be correct, and it would also change
what is sent to an API this machine must not call and cannot test against.
Left, with the evidence, rather than changed on faith.

**Three unused pins are still in `requirements.txt`** — `python-dotenv`,
`Levenshtein` and `python-Levenshtein`. Nothing in the project imports any of
them (`thefuzz` 0.22 uses `rapidfuzz`), so they are download and build time for
nothing. Not removed, because this file is a `pip freeze` and the install cannot
be tested here without pulling 2 GB of Torch. A one-line change for whoever next
runs `setup.sh` on a real machine.

**`OCR_MIN_TEXT_LENGTH = 3` with `len(text) > 3`** means four characters, not
three. Ambiguous rather than wrong, and changing it changes which readings reach
the matcher, which changes answers. Left, and now asserted by a test so the
behaviour is at least pinned.

**`generic_name` is `CharField(max_length=255)`, and NDC lines run to 512.**
SQLite does not enforce the length, so nothing breaks today. It would on
Postgres. Only reachable if a compound 512-character line ever matched, which
needs an OCR reading of similar length.

**The medicine table was not touched.** `MRS/database/db.sqlite3` has three
rows, read only, and no seeder or migration was run against it beyond what the
test runner does in its own temporary database.

**No `LICENSE`.** Coursework. Noted in the README rather than invented.

---

## Notes for whoever is next

Run the tests with `python manage.py test` — 160, about a second, no network and
no Torch. `DJANGO_DEBUG` is not needed for the suite; it *is* needed for
`runserver`.

There is no Python on `PATH` that will do. **Python 3.12.10 is at
`D:\dev-tools\Python312`**, and a virtualenv with everything but `easyocr` is at
`D:\dev-tools\venvs\mrs-django`. The `.venv` checked in here is broken — it
points at `C:\Users\Admin\...`, a user that does not exist on this machine. The
first review said nothing about a toolchain, which is the opposite of the usual
failure in this archive but had the same effect: nobody had tried.

`easyocr` is deliberately not installed in that venv. It pulls in Torch, the
suite does not need it, and the lazy import means the pages and the health check
run without it. An upload with no cached OCR result will 500 with an
`ImportError` in the log — expected, not a regression.

The three `MRS/cache/*.ocr` files shipped here are keyed by the **old** digest
scheme and are now unreachable. They are gitignored working data; they cost
nothing and were left. A re-upload of those photographs will simply OCR again.

If you want to see a full success without installing Torch: take the md5 of a
photograph's bytes, copy one of those `.ocr` files to `MRS/cache/<that md5>.ocr`,
and upload it. That is how the end-to-end success path was verified here, over a
real socket, against `tools/ibuprofen-400mg-tablets-24.jpg`.

## Licence, 2026-10-02

The author chose one licence for all of their projects: free for personal,
non-commercial use, modifiable for the user's own use, and not to be
distributed, original or modified. No standard licence says that, so `LICENSE`
is a short custom text, the same in every project apart from the year and what
it excludes. The README's licence section says the same. Anything above that
calls the licence an open question, or calls the project MIT, is superseded.

## CI, 2026-10-02

`.github/workflows/ci.yml` runs `manage.py test` on Python 3.12,
`ubuntu-latest`. It installs only what the suite imports, with
`requirements.txt` as constraints, leaving out EasyOCR and Torch, which the
tests replace with a fake. It had not been pushed then; the first push
was on 2026-12-22. Every job was run before committing, from a fresh clone of this
branch, the way a runner would run it: Linux jobs in a throwaway Ubuntu 24.04
(the image `ubuntu-latest` uses) with the same tool versions. 160.

## Renamed to v0, 2026-12-22

This directory was `MedicineRecognitionSystem - Old`; the FastAPI version was
`MedicineRecognitionSystem - New` and is now `MedicineRecognitionSystem v1`.

## Android app in Java, 2026-12-22

`medrec/` holds MedRec, a native Android app written in Java (called SwetSandhya
until later that day, when that name became v1's alone). For a few hours that
day it held the Flutter app moved from the FastAPI version; the author had meant
this version to be Java, so Flutter was removed. It is in the history at 7217fa1.

The upload endpoint is CSRF-protected and was left unchanged, so the app fetches
a token from the home page first. Its look is the author's request, so the
archive's "do not change the UI" rule does not apply to it.

The app was built, unit-tested and linted on this machine, and run in a simulated
Android against this backend with live openFDA answers. The camera was simulated:
it has not been on a device.

Later that day, also at the author's request: the camera view lost its rounded
corners, and every result is read aloud in sentences, with a button to stop it.
The speech was checked as text handed to the engine, not by ear.

## Web page redesigned, 2026-12-22

At the author's request the page now looks and behaves like the phone apps, and
the two versions differ only in name and icon (see `README.md`). The archive's "do not change the
UI" rule was set aside for this. Results are read aloud here too.

Checked in Chrome at desktop and phone sizes against this backend, with real OCR
and live openFDA answers. The speech was checked as text, not by ear.
