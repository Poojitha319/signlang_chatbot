# Unified Sign-Language Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the tangled two-backend repo into ONE clean Django REST Framework backend that serves both the existing learning features AND live sign-language translation (image→text via CNN, text→fingerspelling), wired to the Flutter app and runnable end-to-end.

**Architecture:** Consolidate everything onto the existing clean `sign/` DRF project. Delete the dead `backend/` folder (bytecode-only, source lost). Add two new DRF endpoints to the `signlang` app — `POST /api/sign/` (image → Sign-MNIST CNN → letter) and `POST /api/text_messages/` (message → fingerspelling breakdown + logged interaction). Wire the app's URLs into the project (currently missing), add CORS, make the Flutter base URL configurable.

**Tech Stack:** Django 4.2, Django REST Framework, TensorFlow/Keras (smnist.h5), Pillow, django-cors-headers, SQLite (dev), Flutter (http, image_picker).

**Working directory:** `D:\jay\poojitha\dream\projects\signlang_chatbot`
Backend root: `sign/` (this is where `manage.py` lives). All backend paths below are relative to `sign/`.

**Note on commits:** Poojitha runs her own git commits/pushes. Each "Commit" step is a suggested command to hand to her — do not push on her behalf.

---

## Task 0: Environment spike — confirm the model loads (DE-RISK FIRST)

The biggest risk is TensorFlow loading an old `.h5`. Do this before building anything around it.

**Files:** none (throwaway shell check)

- [ ] **Step 1: Create/activate a venv and install deps**

Run (from `sign/`):
```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install "tensorflow-cpu==2.15.*" pillow numpy django==4.2.* djangorestframework django-cors-headers
```
Expected: installs cleanly. (If `tensorflow-cpu` wheel fails on the Python version, use Python 3.10/3.11 for the venv — TF has no 3.12 wheels for older versions.)

- [ ] **Step 2: Load the model with compile=False**

Run:
```bash
python -c "from tensorflow.keras.models import load_model; m=load_model('signlang/dl_models/models/smnist.h5', compile=False); print(m.input_shape, m.output_shape)"
```
Expected: `(None, 28, 28, 1) (None, 24)`
If this fails, STOP and report the error before continuing — everything downstream depends on it.

- [ ] **Step 3: Commit the venv ignore + requirements**

Create `sign/requirements.txt`:
```
Django==4.2.10
djangorestframework==3.15.2
django-cors-headers==4.3.1
tensorflow-cpu==2.15.1
pillow==10.3.0
numpy==1.26.4
```
```bash
git add sign/requirements.txt
git commit -m "chore: pin backend requirements"
```

---

## Task 1: Delete the dead backend + wire the live app URLs

**Files:**
- Delete: `backend/` (entire folder — bytecode-only, source unrecoverable, confirmed lost)
- Modify: `sign/sign/urls.py`
- Modify: `sign/sign/settings.py`

- [ ] **Step 1: Remove the dead backend folder**

Run (from repo root):
```bash
git rm -r --cached backend 2>/dev/null; rm -rf backend
```

- [ ] **Step 2: Wire signlang URLs into the project**

Replace `sign/sign/urls.py` with:
```python
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('signlang.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

- [ ] **Step 3: Add CORS + MEDIA config to settings**

In `sign/sign/settings.py`, add `'corsheaders'` to `INSTALLED_APPS` and `'corsheaders.middleware.CorsMiddleware'` as the FIRST entry in `MIDDLEWARE`. Then append at the end of the file:
```python
CORS_ALLOW_ALL_ORIGINS = True  # dev only; restrict in production
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'
```

- [ ] **Step 4: Sanity-run the server**

Run (from `sign/`): `python manage.py migrate && python manage.py runserver`
Expected: server starts on `http://127.0.0.1:8000/` with no import errors. Ctrl-C to stop.

- [ ] **Step 5: Commit**
```bash
git add sign/sign/urls.py sign/sign/settings.py
git commit -m "refactor: remove dead backend, wire signlang urls, add CORS"
```

---

## Task 2: Sign-image → text endpoint (`POST /api/sign/`) — TDD

**Files:**
- Create: `sign/signlang/inference.py` (model loading + preprocessing)
- Modify: `sign/signlang/views.py` (add `SignPredictAPIView`)
- Modify: `sign/signlang/urls.py` (add route)
- Test: `sign/signlang/tests_translation.py`

- [ ] **Step 1: Write the failing test**

Create `sign/signlang/tests_translation.py`:
```python
import io
from PIL import Image
from django.test import TestCase
from rest_framework.test import APIClient

def _fake_png():
    buf = io.BytesIO()
    Image.new('L', (200, 200), color=128).save(buf, format='PNG')
    buf.seek(0)
    return buf

class SignPredictTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_sign_predict_returns_letter_and_confidence(self):
        img = _fake_png()
        resp = self.client.post('/api/sign/', {'image': img}, format='multipart')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn('prediction', body)
        self.assertIn('confidence', body)
        self.assertEqual(len(body['prediction']), 1)          # single letter
        self.assertTrue(0.0 <= body['confidence'] <= 1.0)

    def test_sign_predict_missing_image_is_400(self):
        resp = self.client.post('/api/sign/', {}, format='multipart')
        self.assertEqual(resp.status_code, 400)
```

- [ ] **Step 2: Run test to verify it fails**

Run (from `sign/`): `python manage.py test signlang.tests_translation -v 2`
Expected: FAIL — 404 (route missing) / ImportError.

- [ ] **Step 3: Write the inference helper**

Create `sign/signlang/inference.py`:
```python
"""Sign-MNIST CNN inference: 28x28 grayscale image -> ASL letter (A-Y, no J)."""
import numpy as np
from functools import lru_cache
from pathlib import Path
from PIL import Image
from tensorflow.keras.models import load_model

MODEL_PATH = Path(__file__).resolve().parent / 'dl_models' / 'models' / 'smnist.h5'

# Sign-MNIST: 24 classes, letters A-Y excluding J (index skips motion letters J and Z).
LABELS = list("ABCDEFGHIKLMNOPQRSTUVWXY")  # 24 letters, no J, no Z


@lru_cache(maxsize=1)
def _model():
    return load_model(str(MODEL_PATH), compile=False)


def preprocess(pil_image):
    """PIL image -> (1, 28, 28, 1) float32 in [0, 1]."""
    arr = np.asarray(pil_image.convert('L').resize((28, 28)), dtype='float32') / 255.0
    return arr.reshape(1, 28, 28, 1)


def predict_letter(pil_image):
    """Return (letter, confidence)."""
    probs = _model().predict(preprocess(pil_image), verbose=0)[0]
    idx = int(np.argmax(probs))
    return LABELS[idx], float(probs[idx])
```

- [ ] **Step 4: Add the view**

In `sign/signlang/views.py`, add imports at top:
```python
from PIL import Image
from .inference import predict_letter
```
and append:
```python
class SignPredictAPIView(APIView):
    """POST an image of a hand sign -> predicted ASL letter."""
    def post(self, request):
        upload = request.FILES.get('image')
        if upload is None:
            return Response({'error': 'no image provided'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            image = Image.open(upload)
        except Exception:
            return Response({'error': 'invalid image'}, status=status.HTTP_400_BAD_REQUEST)
        letter, confidence = predict_letter(image)
        return Response({'prediction': letter, 'confidence': round(confidence, 4)})
```

- [ ] **Step 5: Add the route**

In `sign/signlang/urls.py`, import `SignPredictAPIView` and add to `urlpatterns`:
```python
    path('api/sign/', SignPredictAPIView.as_view(), name='sign_predict'),
```

- [ ] **Step 6: Run test to verify it passes**

Run: `python manage.py test signlang.tests_translation.SignPredictTests -v 2`
Expected: PASS (both tests). First run is slow — model loads once.

- [ ] **Step 7: Commit**
```bash
git add sign/signlang/inference.py sign/signlang/views.py sign/signlang/urls.py sign/signlang/tests_translation.py
git commit -m "feat: /api/sign/ image-to-letter inference endpoint"
```

---

## Task 3: Text → fingerspelling endpoint (`POST /api/text_messages/`) + interaction log — TDD

**Files:**
- Modify: `sign/signlang/models.py` (add `InteractionLog`)
- Create migration (generated)
- Modify: `sign/signlang/views.py` (add `TextMessageAPIView`)
- Modify: `sign/signlang/urls.py` (add route)
- Test: `sign/signlang/tests_translation.py` (append)

- [ ] **Step 1: Write the failing test (append to tests_translation.py)**
```python
class TextMessageTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_text_message_returns_fingerspelling(self):
        resp = self.client.post('/api/text_messages/', {'message': 'Hi J'}, format='json')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['message'], 'Hi J')
        # letters map to sign image paths; non-letters (space) skipped; J unsupported -> flagged
        chars = [t['char'] for t in body['fingerspelling']]
        self.assertEqual(chars, ['H', 'I', 'J'])
        self.assertTrue(body['fingerspelling'][2]['unsupported'])  # J has no static sign

    def test_text_message_is_logged(self):
        from signlang.models import InteractionLog
        self.client.post('/api/text_messages/', {'message': 'AB'}, format='json')
        self.assertEqual(InteractionLog.objects.filter(message='AB').count(), 1)

    def test_text_message_empty_is_400(self):
        resp = self.client.post('/api/text_messages/', {'message': ''}, format='json')
        self.assertEqual(resp.status_code, 400)
```

- [ ] **Step 2: Run to verify it fails**

Run: `python manage.py test signlang.tests_translation.TextMessageTests -v 2`
Expected: FAIL — route missing / `InteractionLog` undefined.

- [ ] **Step 3: Add the model**

In `sign/signlang/models.py`, append:
```python
class InteractionLog(models.Model):
    message = models.TextField()
    response = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.message[:40]} @ {self.created_at:%Y-%m-%d %H:%M}"
```

- [ ] **Step 4: Make + run the migration**

Run (from `sign/`): `python manage.py makemigrations signlang && python manage.py migrate`
Expected: creates `signlang/migrations/000X_interactionlog.py`, applies cleanly.

- [ ] **Step 5: Add the view**

In `sign/signlang/views.py`, add import `from .models import InteractionLog` (extend the existing models import line), and append:
```python
SUPPORTED_LETTERS = set("ABCDEFGHIKLMNOPQRSTUVWXY")  # matches Sign-MNIST (no J, no Z)

class TextMessageAPIView(APIView):
    """POST {message} -> per-letter fingerspelling breakdown, and log the interaction."""
    def post(self, request):
        message = (request.data.get('message') or '').strip()
        if not message:
            return Response({'error': 'message is required'}, status=status.HTTP_400_BAD_REQUEST)
        fingerspelling = []
        for ch in message.upper():
            if ch.isalpha():
                supported = ch in SUPPORTED_LETTERS
                fingerspelling.append({
                    'char': ch,
                    'sign_image_url': f'/media/sign_language/alphabet/{ch}.png' if supported else None,
                    'unsupported': not supported,
                })
        body = {'message': message, 'fingerspelling': fingerspelling}
        InteractionLog.objects.create(message=message, response=body)
        return Response(body)
```

- [ ] **Step 6: Add the route**

In `sign/signlang/urls.py`, import `TextMessageAPIView` and add:
```python
    path('api/text_messages/', TextMessageAPIView.as_view(), name='text_messages'),
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `python manage.py test signlang.tests_translation -v 2`
Expected: PASS (all SignPredict + TextMessage tests).

- [ ] **Step 8: Register InteractionLog in admin (optional, nice for demo)**

In `sign/signlang/admin.py`, append:
```python
from .models import InteractionLog
admin.site.register(InteractionLog)
```

- [ ] **Step 9: Commit**
```bash
git add sign/signlang/models.py sign/signlang/views.py sign/signlang/urls.py sign/signlang/admin.py sign/signlang/migrations sign/signlang/tests_translation.py
git commit -m "feat: /api/text_messages/ fingerspelling + interaction logging"
```

---

## Task 4: Make the Flutter base URL configurable + point at the DRF backend

**Files:**
- Create: `lib/config.dart`
- Modify: `lib/screens/chat_screen.dart`

- [ ] **Step 1: Create the config**

Create `lib/config.dart`:
```dart
// Central API base URL. Override at build/run:
//   flutter run --dart-define=API_BASE_URL=http://192.168.1.20:8000
// Defaults: Android emulator reaches host localhost via 10.0.2.2.
const String kApiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://10.0.2.2:8000',
);
```

- [ ] **Step 2: Replace hardcoded URLs in chat_screen.dart**

Add near the top imports: `import '../config.dart';`
Then replace the two hardcoded URLs:
- `Uri.parse('http://127.0.0.1:8000/api/text_messages/')` → `Uri.parse('$kApiBaseUrl/api/text_messages/')`
- `Uri.parse('http://127.0.0.1:8000/api/sign/')` → `Uri.parse('$kApiBaseUrl/api/sign/')`

- [ ] **Step 3: Verify it compiles**

Run (from repo root): `flutter analyze lib/config.dart lib/screens/chat_screen.dart`
Expected: no errors (warnings about other files are fine).

- [ ] **Step 4: Commit**
```bash
git add lib/config.dart lib/screens/chat_screen.dart
git commit -m "refactor: configurable API base URL in Flutter client"
```

---

## Task 5: Repo hygiene — stop committing junk

**Files:**
- Create: `.gitignore` (repo root)

- [ ] **Step 1: Write .gitignore**

Create `.gitignore` at repo root:
```gitignore
# Python
__pycache__/
*.pyc
.venv/
*.sqlite3

# Flutter/Dart
.dart_tool/
build/
.flutter-plugins
.flutter-plugins-dependencies

# Platform build dirs (keep source, drop generated)
ios/Pods/
macos/Pods/
windows/flutter/ephemeral/
linux/flutter/ephemeral/

# Model binaries (too large for git; document how to obtain in README)
*.h5
*.hdf5

# IDE / OS
.idea/
.vscode/
.DS_Store

# Secrets
*.env
lib/firebase_options.dart
```

- [ ] **Step 2: Untrack already-committed junk (keeps local files)**

Run (from repo root):
```bash
git rm -r --cached --quiet __pycache__ build .idea 2>/dev/null
git rm --cached --quiet lib/firebase_options.dart 2>/dev/null
git ls-files '*.pyc' '*.h5' '*.hdf5' | xargs -r git rm --cached --quiet
```
NOTE: this untracks the `.h5` models from git going forward. They stay on disk for local runs. The README must tell others where to get them.

- [ ] **Step 3: Commit**
```bash
git add .gitignore
git commit -m "chore: add .gitignore, untrack build artifacts and model binaries"
```

---

## Task 6: Manual end-to-end smoke test (do this before the README)

**Files:** none

- [ ] **Step 1: Start the backend**

Run (from `sign/`, venv active): `python manage.py runserver`

- [ ] **Step 2: Hit the text endpoint**
```bash
curl -s -X POST http://127.0.0.1:8000/api/text_messages/ -H "Content-Type: application/json" -d "{\"message\":\"HI\"}"
```
Expected: JSON with `fingerspelling` for H and I.

- [ ] **Step 3: Hit the sign endpoint with a real test image**
```bash
curl -s -X POST http://127.0.0.1:8000/api/sign/ -F "image=@<path-to-a-sign-image>.png"
```
Expected: `{"prediction":"<letter>","confidence":<0..1>}`

- [ ] **Step 4: (If a device/emulator is handy) run the app**

Run: `flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000`
Send a text message and upload a sign image; confirm responses render.
Record a short screen-capture GIF here for the README.

---

## Task 7: README with architecture + mermaid diagrams

Written LAST, describing only what now actually runs. See separate follow-up — includes: project overview, the unified architecture (Flutter ↔ DRF ↔ CNN + SQLite), a mermaid component diagram, a mermaid request-sequence for both endpoints, endpoint reference table, setup/run steps, model-download note, and an honest "Production Considerations / Future Work" section (env config, auth on endpoints, model serving/async, Postgres, containerization, tests, CI). Draft this after Task 6 passes so every claim is true.

---

## Self-Review Notes

- **Spec coverage:** unified backend (Tasks 1–3), image→text (T2), text→sign (T3), Flutter wiring (T4), cleanup (T5), run (T6), docs (T7). ✓
- **Scope honesty:** No "deployed/production" claims. `/api/sign/` uses the real `smnist.h5`. Text endpoint is deterministic fingerspelling, not an over-promised "chat AI."
- **Risk:** TensorFlow load (Task 0) is the gate — if it fails, fall back to a Python 3.10/3.11 venv before proceeding.
- **Label map caveat:** `LABELS` assumes the standard Sign-MNIST ordering (A–Y minus J). Verify against your training notebook in Task 6; if predictions are consistently off-by-one around J, that's the cause.
