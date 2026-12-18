# AI-Based Image Classification System Using DevOps

A production-grade, full-stack AI/ML image classification and automated segregation web application powered by **Google Gemini Vision API** with local **OWL-ViT Open-Vocabulary Object Detection** and **MobileNetV2 (ImageNet)** fallbacks. Built as an end-to-end BTech DevOps engineering project.

---

## 🌟 Key Capabilities

### 1. Single Image Classification
- Instant AI identification for uploaded images (JPG, JPEG, PNG, WEBP).
- Object detection for **Cars, Bikes/Motorcycles, Food, Humans, Documents, and Academic Marksheets/Report Cards**, with MobileNetV2 as a general ImageNet fallback.
- Detailed prediction breakdown with Top-3 candidates, confidence percentages, latency benchmarks, and bounding box visual overlays.
- Configurable confidence threshold to prevent false-certain predictions.

### 2. Bulk Image Classification & Automated Segregation
- Upload up to **10 images simultaneously** with intuitive drag-and-drop.
- Real-time batch progress tracking with zero-crash resilience (one faulty file will not break the batch).
- **Automatic folder-wise categorization**: Segregates images dynamically into discrete category buckets.
- **One-click ZIP Download**: Generates a ZIP archive organized neatly into category folders (`Car/`, `Dog/`, `Marksheet/`, etc.).
- **One-click CSV Report**: Exports a detailed audit spreadsheet including filename, predicted category, confidence score, status (`success` / `uncertain` / `failed`), and latency.

### 3. Enterprise DevOps Telemetry & Persistent Data Lake
- SQLite database logging every single inference, latency, and status.
- Real-time Analytics Dashboard showcasing success rate, average latency, average confidence, and class distribution charts.
- Full searchable history with per-record deletion and clear-all features.

---

## 🏗️ Technology Stack

| Domain | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5, Tailwind CSS, Lucide React, Axios, React Router 6 |
| **Backend** | Python 3.12, Flask 3.0, Werkzeug, SQLite3 |
| **AI / ML** | Google Gemini Vision (`gemini-2.0-flash`), HuggingFace Transformers (`google/owlvit-base-patch32`), MobileNetV2 (ImageNet), PyTorch, Pillow, SciPy |
| **DevOps & CI/CD** | Docker, Docker Compose, Nginx, GitHub Actions, Pytest |

---

## 🚀 Quick Start Guide

### Option A: Local Development (Windows / Linux / macOS)

#### 1. Backend Setup
```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env  # Add your free GEMINI_API_KEY if desired
python app.py
```
*Backend runs on `http://localhost:5000`*

When no Gemini API key is configured, the backend loads OWL-ViT during startup so the first classification request does not need to initialize the model.

#### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
*Frontend UI opens on `http://localhost:5173`*

#### Windows 1-Click Launch:
Double-click `run_all.bat` in the project root to spin up both frontend and backend instantly in parallel cmd windows!

---

### Option B: Docker Compose Deployment

```bash
# Build and run containers in detached mode
docker compose up --build -d

# Check health and logs
docker compose logs -f
```
- Web Application UI: `http://localhost:80`
- API Backend Health: `http://localhost:5000/api/health`

---

## 📡 REST API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health check & AI model status |
| `POST` | `/api/classify` | Single image inference |
| `POST` | `/api/classify/bulk` | Bulk classification & segregation (up to 10 images) |
| `GET` | `/api/download/zip/<session_id>` | Download category-segregated ZIP archive |
| `GET` | `/api/download/report/<session_id>` | Download CSV classification report |
| `GET` | `/api/history` | Paginated classification records from SQLite |
| `DELETE` | `/api/history/<id>` | Delete single record |
| `DELETE` | `/api/history` | Clear all records |
| `GET` | `/api/stats` | Aggregated dashboard KPIs and category distribution |

---

## 🧪 Automated Testing

Run the Pytest suite inside `backend/`:
```bash
cd backend
python -m pytest tests/ -v
```

---

## 🔄 GitHub Actions CI/CD Pipeline
Every pull request or push to `main` executes:
1. **Python Pytest Suite**: Validates health check, single image upload, bulk limits, and database insertion.
2. **Node.js Frontend Build**: Validates Tailwind compilation and Vite production bundling.
3. **Docker Multi-Stage Build**: Validates backend and Nginx-based frontend Docker images.

---

## 📝 License
This project is open-source and available under the **MIT License**.
