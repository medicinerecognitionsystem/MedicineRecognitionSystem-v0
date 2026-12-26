# Bugs fixed in v0

v0 was reviewed and repaired in September 2026. This page lists what was wrong and what still is. The tests are in
`recognition/tests/`. Eight of the nine tests in `test_upload_endpoint.py` failed on the code as it was before.

## Wrong or missing answers

- **A photo could get another medicine's warnings.** Photos whose file name had non-English characters, such as `café.png`,
  were saved under a different name than the program expected. They all ended up sharing one saved text result, so the second
  photo got the first one's answer. The file name is no longer used: photos are identified by the MD5 digest of their bytes.
- **Some valid photos were refused because of their name.** A photo called `blob` or `notes.txt` gave "Invalid image
  format". The format is now read from the file itself.
- **Two uploads with the same file name could mix.** They were written to the same temporary file. That file is gone.
- **Only the first photo with a given name was kept** in `MRS/media`. Photos are now stored under their digest.
- **The same photo was read twice** if it was sent as `.png` and `.jpg`, because the saved result depended on the extension.
- **An empty field from openFDA threw away the whole label,** and the user was told that no medicine was found.

## Errors

- **Saving the text could fail on Windows** if it had a character outside the system's encoding. The cache is now UTF-8.
- **A damaged cache file made a photo fail every time.** The photo is now read again instead.

## Security

- **`DEBUG` was on by default,** which shows source code and settings when a page fails. It is now off, so local use needs
  `DJANGO_DEBUG=1`.
- **The secret key was in the repository.** Without `DJANGO_SECRET_KEY`, a random key is now made at every start.
- **Uploads had no size limit.** The limit is now 10 MB (`MRS_MAX_UPLOAD_BYTES`).
- **Label text was put into the page as HTML.** It is now shown as plain text.
- `0.0.0.0` was removed from `ALLOWED_HOSTS`.

## Not fixed

- The openFDA address is built without quoting the medicine's name. None of the 22,251 names has a character that breaks it.
- `requirements.txt` still lists three packages that nothing uses: `python-dotenv`, `Levenshtein` and `python-Levenshtein`.
- `OCR_MIN_TEXT_LENGTH = 3` drops text of three letters, so four is the real minimum.
- `generic_name` allows 255 characters, but the longest names have 512. SQLite does not enforce this; other databases would.
