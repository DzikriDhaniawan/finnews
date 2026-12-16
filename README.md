---
title: FinNews
emoji: 📈
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# FinNews — Sistem RAG Berita Keuangan, Forex & Kalender Ekonomi

Aplikasi web terpisah (**FastAPI** + **React/Vite**) yang ringan, responsif (desktop & mobile), dan berjalan 100% lokal maupun di **Hugging Face Spaces (Docker)** untuk mengekstraksi berita keuangan/forex, kalender ekonomi live, analisis sentimen pasar, ringkasan harian otomatis, serta chatbot RAG kontekstual.

---

## Fitur Utama

1. **Chatbot RAG Kontekstual (Lokal)**
   - Menjawab pertanyaan seputar berita forex, penyebab pergerakan pasar, sentimen mata uang, perbandingan pair, dan kalender ekonomi dengan efek berpikir bertahap dan *token streaming*.
   - Dilengkapi *guard* ketat untuk menolak pertanyaan di luar topik keuangan/ekonomi secara sopan, chip sumber referensi minimalis (*citations*), serta panel inspeksi pipeline RAG.
2. **Ringkasan Harian Otomatis (*Daily Briefing*)**
   - Scheduler bawaan (`APScheduler`) yang secara otomatis menyusun ringkasan eksekutif harian, 5 sorotan berita utama, agenda *High-Impact* mendatang, dan outlook per mata uang.
3. **Analisis Sentimen & Radar Volatilitas Pasar**
   - Analisis sentimen otomatis (`Bullish` / `Bearish` / `Neutral`) per mata uang (`USD`, `EUR`, `GBP`, `JPY`, `XAU`, `AUD`, `CAD`, `CHF`, `NZD`), katalis dominan, berita pendorong sentimen, dan agenda mendatang per mata uang.
4. **Kalender Ekonomi Interaktif & Berita Keuangan Live**
   - Kalender bulanan interaktif lengkap dengan detail agenda harian (`Akan Datang` vs `Sudah Rilis`) dan berita keuangan terkait.
   - Menarik data live secara paralel setiap 15 menit dari 7 sumber RSS finansial dan kalender ekonomi Forex Factory (UTC presisi) dengan deduplikasi judul dan *recency boost*.

---

## Cara Menjalankan Secara Lokal

### 1. Backend (FastAPI)

```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

- API Docs (Swagger): `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm run dev
```

- Buka aplikasi di browser: `http://localhost:5173`
