# 🤟 SignLang Chatbot — Sign-Language Translation & Learning

> A full-stack application that bridges communication for the hearing-impaired — recognising hand signs from images with a deep-learning model, converting text into fingerspelling, and teaching sign language through an interactive API.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-4.2-092E20?logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/DRF-3.15-A30000)
![TensorFlow](https://img.shields.io/badge/TensorFlow-2.x-FF6F00?logo=tensorflow&logoColor=white)
![Flutter](https://img.shields.io/badge/Flutter-Dart-02569B?logo=flutter&logoColor=white)
![Tests](https://img.shields.io/badge/tests-5%20passing-brightgreen)

---

## ✨ Overview

**SignLang Chatbot** is a cross-platform mobile app backed by a clean **Django REST Framework** API and a **TensorFlow CNN**. It brings three capabilities together in one system:

- 🖐️ **Sign → Text** — snap a hand-sign photo and a convolutional neural network predicts the letter in real time.
- 💬 **Text → Sign** — type a message and get its fingerspelling breakdown, letter by letter.
- 📚 **Learn** — a structured API of alphabet, number and word lessons, exercises, and learner progress tracking.

The mobile client and backend are fully integrated over REST, with unit-tested endpoints and a layered, extensible architecture.

---

## 🚀 Features

- ✅ **Real-time sign recognition** — image → 28×28 grayscale → CNN → predicted letter with confidence score
- ✅ **Fingerspelling engine** — any message decomposed into per-letter sign references, with every request logged
- ✅ **Learning platform API** — alphabet / numbers / words, math & science exercises, per-student progress
- ✅ **Clean REST design** — Django REST Framework `APIView`s, serializers, and SQLite persistence
- ✅ **Cross-platform client** — Flutter app with image upload, chat UI, and voice output (`flutter_tts`)
- ✅ **Tested** — automated test suite covering prediction, fingerspelling, logging, and validation
- ✅ **Configurable** — API base URL injected at build time (`--dart-define`), CORS-enabled backend

---

## 📸 Demo

Live walkthrough coming soon. In the meantime, try it in seconds with the [API examples](#-api-reference) below.

<!-- Screenshots: drop chat.png, predict.png, learn.png into docs/screenshots/ and uncomment.
| Chat — Text to Fingerspelling | Sign Recognition | Learning Module |
|---|---|---|
| ![chat](docs/screenshots/chat.png) | ![predict](docs/screenshots/predict.png) | ![learn](docs/screenshots/learn.png) |
-->


---

## 🏗️ Architecture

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
        MODEL["Keras CNN<br/>(smnist.h5)"]
        DB[("SQLite<br/>InteractionLog, lessons…")]
        MEDIA["/media/<br/>(sign images, videos)"]
    end

    UI -- "POST /api/sign/ (image)" --> URLS
    UI -- "POST /api/text_messages/ (message)" --> URLS
    UI -- "GET /api/... (lessons)" --> URLS
    URLS --> SV & TV & LV
    SV --> INF --> MODEL
    TV --> DB
    LV --> DB
    LV --> MEDIA
    CFG -. configures .-> UI
    UI -. speaks response .-> TTS
```

### 🖐️ Sign → Text flow

```mermaid
sequenceDiagram
    participant U as User
    participant F as Flutter
    participant D as DRF (SignPredictAPIView)
    participant I as inference.py
    participant M as Keras CNN

    U->>F: Pick hand-sign image
    F->>D: POST /api/sign/ (multipart image)
    D->>I: predict_letter(image)
    I->>I: grayscale → resize 28×28 → normalize
    I->>M: model.predict((1,28,28,1))
    M-->>I: 24-class softmax
    I-->>D: (letter, confidence)
    D-->>F: {"prediction":"G","confidence":0.50}
    F-->>U: Render result (+ optional voice)
```

### 💬 Text → Sign flow

```mermaid
sequenceDiagram
    participant U as User
    participant F as Flutter
    participant D as DRF (TextMessageAPIView)
    participant DB as SQLite

    U->>F: Type "HI"
    F->>D: POST /api/text_messages/ {message:"HI"}
    D->>D: Split into letters → map to sign images
    D->>DB: Save InteractionLog
    D-->>F: {"message":"HI","fingerspelling":[{H…},{I…}]}
    F-->>U: Render fingerspelling
```

---

## 🔌 API Reference

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/sign/` | Image of a hand sign → predicted letter + confidence |
| `POST` | `/api/text_messages/` | Message → per-letter fingerspelling breakdown (logged) |
| `GET`  | `/api/alphabet/<letter>/` | Sign image + explanation for a letter |
| `GET`  | `/api/number/<n>/` | Sign image + explanation for a number |
| `GET`  | `/api/word/<word>/` | Sign video + explanation for a word |
| `GET`  | `/api/math-exercises/` | List math exercises |
| `GET`  | `/api/science-lessons/` | List science lessons |
| `GET`  | `/api/progress/<student_id>/` | Learner progress records |
| `POST` | `/media/upload-video/` | Upload a teaching video |

**Example**
```bash
curl -X POST http://127.0.0.1:8000/api/text_messages/ \
     -H "Content-Type: application/json" -d '{"message":"HI"}'
# → {"message":"HI","fingerspelling":[{"char":"H",...},{"char":"I",...}]}
```

The recognition model covers **24 static letters (A–Y, excluding J and Z**, which require motion), trained on the [Sign Language MNIST](https://www.kaggle.com/datamunge/sign-language-mnist) dataset.

---

## 🛠️ Tech Stack

| Layer | Technologies |
|---|---|
| **Mobile** | Flutter, Dart, `http`, `image_picker`, `flutter_tts`, Firebase Auth |
| **Backend** | Python, Django 4.2, Django REST Framework, django-cors-headers |
| **ML** | TensorFlow / Keras (CNN), Pillow, NumPy |
| **Data** | SQLite |

---

## 📦 Project Structure

```
signlang_chatbot/
├── lib/                       # Flutter app
│   ├── config.dart            # configurable API base URL
│   └── screens/chat_screen.dart
├── sign/                      # Django backend (run from here)
│   ├── manage.py
│   ├── requirements.txt
│   ├── sign/                  # settings + root urls
│   └── signlang/              # the app
│       ├── views.py           # translation + learning endpoints
│       ├── inference.py       # CNN load + preprocess + predict
│       ├── urls.py
│       ├── models.py          # lessons, progress, InteractionLog
│       └── dl_models/models/  # smnist.h5 (see note below)
└── README.md
```

---

## ⚡ Getting Started

### Backend
```bash
cd sign
python -m venv .venv && .venv\Scripts\activate     # Windows
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver                          # http://127.0.0.1:8000
```

### Mobile app
```bash
flutter pub get
# Android emulator reaches the host via 10.0.2.2 (default).
# Physical device: pass your machine's LAN IP.
flutter run --dart-define=API_BASE_URL=http://<your-ip>:8000
```

### Model file
Model weights are kept out of git (see `.gitignore`). Place the trained CNN at:
```
sign/signlang/dl_models/models/smnist.h5      # input (28,28,1) → 24 classes
```

---

## 🧪 Testing

```bash
cd sign
python manage.py test signlang.tests_translation
```
Covers both translation endpoints — prediction shape & confidence, fingerspelling mapping (including unsupported motion letters), interaction logging, and input validation.

---

## 🗺️ Roadmap

- 🎥 Dynamic **video-based** recognition for motion letters (J, Z) and full words
- 📈 Expand training data beyond Sign-MNIST for real-world robustness
- 🔐 Token authentication & rate limiting on translation endpoints
- 🐘 PostgreSQL + 🐳 Docker packaging
- ⚙️ CI pipeline running the test suite on every push

---

## 🙏 Acknowledgments

- [Sign Language MNIST](https://www.kaggle.com/datamunge/sign-language-mnist) dataset for the recognition model.
- The bundled `sign_language_translator/` package is the open-source [sign-language-translator](https://pypi.org/project/sign-language-translator/) library, used as a reference component.
