# MedRec

The Android app for the Django version (v0) of the Medicine Recognition System,
written in Java. Point the camera at a medicine package; the photo goes to the
Django backend, which returns what the medicine is used for and who should avoid
it. That information comes from the FDA's drug labels, through the backend: the
app itself never talks to the FDA.

Java 17, Android views with Material 3, and CameraX. Runs on Android 9 (API 28)
and later. The FastAPI version (v1) has
SwetSandhya instead, in Kotlin and Swift: the same app with another name and icon.

## Running

Start the backend first, from the project root:

```powershell
$env:DJANGO_DEBUG = "1"; $env:DJANGO_ALLOWED_HOSTS = "10.0.2.2"
python manage.py runserver 0.0.0.0:8000
```

`DJANGO_ALLOWED_HOSTS` must name the host the app connects to, or Django answers
400: `10.0.2.2` for the emulator, the computer's LAN address for a phone.

Then open this directory in Android Studio, or:

```bash
./gradlew installDebug                                         # emulator
./gradlew installDebug -PmrsBaseUrl=http://192.168.1.5:8000    # phone, same network
```

The menu button (three lines) points an installed app at a computer on the same Wi-Fi, without
rebuilding: type that computer's address, such as `192.168.1.5`. Start the backend
with the same address in `DJANGO_ALLOWED_HOSTS`, so that other devices can reach it:

```powershell
$env:DJANGO_DEBUG = "1"; $env:DJANGO_ALLOWED_HOSTS = "192.168.1.5"
python manage.py runserver 0.0.0.0:8000
```

Set `JAVA_HOME` to a JDK 17, and `ANDROID_HOME` to the SDK. Debug builds allow
plain HTTP. **Release builds do not**, so give them an HTTPS address.

## Tests

```bash
./gradlew testDebugUnitTest
```

They cover response parsing, the spoken sentences, the upload with its CSRF token and error messages,
photo format detection, the scan states and the viewfinder geometry. The camera
itself needs a real device and is not covered.

## Structure

```
app/src/main/java/np/edu/mrs/medrec/
  data/
    ServerAddress      the address typed in the app, or the built-in one
    MedicineApi        the upload, the CSRF token, statuses to messages
    ScanResult         the backend's parallel fields to a list of Medicine
    Medicine           one medicine, and how its label text is shown
    SpokenResult       a result as sentences to read aloud
    Photo, ImageFormat bytes ready to upload, converted to JPEG if needed
  ui/
    MainActivity       the one screen
    ScannerViewModel   the scan: photo in, medicines or a message out
    CameraSession      CameraX: start, take a photo, light
    ResultSheet        what was found
    ServerSheet        asks for the server address
    Speaker            text-to-speech: speak, stop, and whether it is speaking
    NameView           a name that shrinks rather than break a word
    ViewfinderView     dimming and corner brackets
    ShutterView        the shutter, which is also the progress indicator
```

## Behaviour worth knowing

**`/api/upload` is CSRF-protected.** The app loads the home page once for the
`csrftoken` cookie and sends it back with each upload, as the web page does. A
403 means the token went stale, so it fetches a new one and tries once more.

**The server's address can be changed in the app.** The menu button (three lines) opens a
sheet from the bottom with one box. An empty box means the address built into the app, and
the port is 8000 unless one is typed, as in `192.168.1.5:8001`. The address is remembered,
and saving it says at once whether the server answers. If Django answers 400, the
app says to add the address to `DJANGO_ALLOWED_HOSTS`.

**The button right of the shutter is the light.** It is hidden if the camera has no flash,
as in the Android emulator's usual room scene; start the emulator with
`-camera-back emulated` to see it.

**The response is three parallel fields**, not a list of objects:

```json
{
  "genericName": "Ibuprofen, Aspirin",
  "purpose":     ["Pain reliever", "Fever reducer"],
  "do_not_use":  ["If allergic to NSAIDs", "Stomach ulcers"]
}
```

`ScanResult` zips them into one entry per medicine. A short, missing or
wrongly-typed field gives a blank section rather than a failed scan.

**Every result is read aloud** with the phone's own text-to-speech, in English
because the labels are. The button beside the name stops it, or starts it again;
the next scan speaks again. It also stops when the result is closed or the app is
left. On Android the button is hidden if the phone has no English voice.

`SpokenResult` turns the label text into sentences: "The medicine you scanned is
Ibuprofen. It is commonly used as a pain reliever or fever reducer. However, do
not use it if ..." It adds joining words and leaves nothing out. openFDA runs a
label's separate points together, so it also puts back a break where a known point
starts. A point it does not know is read as it came.

## Design

White surfaces that warm to the orange of a low sun towards the bottom of the
screen, as on the web page. The tokens are
defined once, in `res/values/colors.xml` and `res/values/themes.xml`.

| Role | Value |
|---|---|
| Buttons and orange text | `#C24A00` |
| The shutter, icons and shapes, never text | `#F26A0F` |
| The no-camera view | `#8A3600` on `#FFF0E5` |
| The warning block | `#6B2A00` on `#FFE0C9` |
| Text, and quiet text | `#2B1B12`, `#705C51` |

Every text colour has a contrast of at least 4.5:1 on its background.

**Type.** The platform's own font. The medicine name is the one loud line (32,
bold); everything else is 14 to 22, told apart by weight before size.

**The interface says it, not a sentence.** The viewfinder is live the whole time,
also behind a result. Brackets show where to aim; they turn orange and breathe
while scanning. The photo taken sits beside the name, so you can check it is the
box in your hand. The purpose is a quiet line under the name, and the warning is
the only block. With several medicines, only the first gets the large name.

**The camera view is edge to edge with square corners**, like the phone's own
camera. The brackets are rounded, and one rounded shape inside another looked bad.

Nothing looks like a button unless it is one. Keep messages to a few words.

Still no home screen, and no scan line pulling the eye off the label.

The apps in v1 share this design. Only the name and the icon differ.
