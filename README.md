# SignLang Chatbot — Sign-Language Translation & Learning

A full-stack application that bridges communication for the hearing-impaired. A **Flutter** mobile client talks to a **Django REST Framework** backend that (1) recognises a hand-sign image and returns the letter using a trained **CNN**, (2) breaks a typed message into its fingerspelling, and (3) serves a small sign-language **learning** API (alphabet, numbers, words, exercises, progress).

> **Status:** Working prototype, run locally (Django dev server + Flutter). Not yet deployed. See **Production Considerations** below for the path to production.

---

## What it does

| Capability | How | Endpoint |
|---|---|---|
| **Sign → Text** | Upload a hand-sign image → 28×28 grayscale → Sign-MNIST CNN → predicted letter + confidence | `POST /api/sign/` |
| **Text → Sign** | Type a message → per-letter fingerspelling breakdown (with sign-image references); each request is logged | `POST /api/text_messages/` |
| **Learning API** | Alphabet / number / word lessons, math & science exercises, learner progress, teaching videos | `GET /api/alphabet/<letter>/`, `GET /api/word/<word>/`, `GET /api/progress/<id>/`, … |

The CNN recognises **24 static letters (A–Y, excluding J and Z**, which require motion), from the [Sign Language MNIST](https://www.kaggle.com/datamunge/sign-language-mnist) dataset. Voice output on the client is handled by `flutter_tts`.

---

## Architecture

```mermaid
flowchart LR
    subgraph Client["📱 Flutter App"]
        UI["Chat Screen<br/>(text + image picker)"]
        TTS["flutter_tts<br/>(voice output)"]
        CFG["config.dart<br/>(API base URL)"]
    end

    subgraph Server["🌐 Django REST Framework"]
        URLS["signlang/urls.py<br/>(routing)"]
        subgraph Views["signlang/views.py"]
            SV["SignPredictAPIView"]
            TV["TextMessageAPIView"]
            LV["Learning APIViews"]
        end
        INF["inference.py<br/>(preprocess + predict)"]
        MODEL["smnist.h5<br/>(Keras CNN)"]
        DB[("SQLite<br/>InteractionLog, lessons…")]
        MEDIA["/media/<br/>(sign images, videos)"]
    end

    UI -- "HTTP POST /api/sign/ (image)" --> URLS
    UI -- "HTTP POST /api/text_messages/ (message)" --> URLS
    UI -- "HTTP GET /api/... (lessons)" --> URLS
    URLS --> SV & TV & LV
    SV --> INF --> MODEL
    TV --> DB
    LV --> DB
    LV --> MEDIA
    CFG -. configures .-> UI
    UI -. speaks response .-> TTS
```

### Sign → Text request flow

```mermaid
sequenceDiagram
    participant U as User
    participant F as Flutter (chat_screen.dart)
    participant D as DRF (SignPredictAPIView)
    participant I as inference.py
    participant M as Keras CNN (smnist.h5)

    U->>F: Pick hand-sign image
    F->>D: POST /api/sign/ (multipart: image)
    D->>I: predict_letter(image)
    I->>I: convert → grayscale, resize 28×28, /255
    I->>M: model.predict((1,28,28,1))
    M-->>I: 24-class softmax
    I-->>D: (letter, confidence)
    D-->>F: {"prediction":"G","confidence":0.50}
    F-->>U: Render bot reply (+ optional TTS)
```

### Text → Sign request flow

```mermaid
sequenceDiagram
    participant U as User
    participant F as Flutter (chat_screen.dart)
    participant D as DRF (TextMessageAPIView)
    participant DB as SQLite (InteractionLog)

    U->>F: Type "HI"
    F->>D: POST /api/text_messages/ {message:"HI"}
    D->>D: Split into letters, map each to a sign image URL
    D->>DB: create InteractionLog(message, response)
    D-->>F: {"message":"HI","fingerspelling":[{H…},{I…}]}
    F-->>U: Render fingerspelling
```

---

## Tech stack

- **Mobile:** Flutter, Dart (`http`, `image_picker`, `flutter_tts`, Firebase Auth)
- **Backend:** Python, Django 4.2, Django REST Framework, django-cors-headers
- **ML:** TensorFlow / Keras (Sign-MNIST CNN), Pillow, NumPy
- **Database:** SQLite (development)

---

## Project structure

```
signlang_chatbot/
├── lib/                       # Flutter app
│   ├── config.dart            # configurable API base URL
│   └── screens/chat_screen.dart
├── sign/                      # Django backend (run from here)
│   ├── manage.py
│   ├── requirements.txt
│   ├── sign/                  # project settings + root urls
│   └── signlang/              # the app
│       ├── views.py           # translation + learning endpoints
│       ├── inference.py       # CNN load + preprocess + predict
│       ├── urls.py
│       ├── models.py          # lessons, progress, InteractionLog
│       └── dl_models/models/  # smnist.h5 lives here (see note)
└── README.md
```

> **Third-party note:** `sign/signlang/dl_models/sign_language_translator/` is a vendored copy of the open-source [`sign-language-translator`](https://pypi.org/project/sign-language-translator/) library and is **not** part of this project's original code.

---

## Running locally

### 1. Backend

```bash
cd sign
python -m venv .venv && .venv\Scripts\activate       # Windows
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver                            # http://127.0.0.1:8000
```

Quick check:
```bash
curl -X POST http://127.0.0.1:8000/api/text_messages/ -H "Content-Type: application/json" -d "{\"message\":\"HI\"}"
```

### 2. Flutter app

```bash
flutter pub get
# Android emulator reaches host localhost via 10.0.2.2 (the default).
# For a physical device, pass your PC's LAN IP:
flutter run --dart-define=API_BASE_URL=http://<your-pc-ip>:8000
```

### Model files

The `.h5` model weights are **not committed** (too large for git — see `.gitignore`). Place the trained model at:
```
sign/signlang/dl_models/models/smnist.h5
```
The CNN expects input shape `(28, 28, 1)` and outputs 24 classes (A–Y, no J).

---

## Tests

```bash
cd sign
python manage.py test signlang.tests_translation
```
Covers both translation endpoints: prediction shape/confidence, fingerspelling mapping (including the unsupported letter J), interaction logging, and input validation.

---

## Production Considerations / Future Work

This is an honest list of what would take the prototype to production:

- **Config & secrets:** move `SECRET_KEY`, `DEBUG`, and `ALLOWED_HOSTS` to environment variables; restrict `CORS_ALLOW_ALL_ORIGINS`.
- **AuthN/Z:** the translation endpoints are currently open — add token/session auth and per-user rate limiting.
- **Model serving:** inference runs synchronously in the request handler. For scale, move it behind a task queue or a dedicated model-serving service, and store weights in object storage rather than on disk.
- **Database:** migrate SQLite → PostgreSQL.
- **Delivery:** containerise (Docker), add CI (run the test suite on push), and deploy the API + a Flutter Web build for a public demo.
- **Model quality:** Sign-MNIST is a constrained dataset (single static letters). A production system would use a larger, real-world dataset and dynamic (video) recognition for motion letters (J, Z) and words.
