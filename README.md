# AI UMKM AutoPilot V2

Aplikasi web responsif untuk membantu UMKM Indonesia mengelola profil usaha, produk, pesanan, dan membuat draf konten dengan Gemini AI.

## Teknologi
- FastAPI + halaman web responsif
- Supabase Auth untuk login dan pendaftaran
- Supabase Database dengan Row Level Security (RLS)
- Gemini 2.5 Flash untuk generator balasan dan promosi
- Render untuk hosting

## Menjalankan lokal
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SUPABASE_URL="https://PROJECT_REF.supabase.co"
export SUPABASE_PUBLISHABLE_KEY="sb_publishable_..."
export GEMINI_API_KEY="..."
uvicorn main:app --reload
``

Buka http://127.0.0.1:8000.

## Deploy ke Render
1. Buat Web Service dari repository GitHub ini, atau gunakan Blueprint dari `render.yaml`.
2. Tambahkan environment variables:
   - `SUPABASE_URL`: URL proyek Supabase.
   - `SUPABASE_PUBLISHABLE_KEY`: publishable key Supabase (bukan service role).
   - `GEMINI_API_KEY`: Gemini API key.
3. Deploy. Periksa endpoint `/health`.

Jangan pernah memasukkan API key Gemini atau Supabase secret/service-role key ke GitHub. Publishable key boleh digunakan di browser; akses data tetap dibatasi oleh autentikasi dan RLS.

## Catatan fitur
- Login dan pendaftaran email/password menggunakan Supabase Auth.
- Data profil usaha, produk, pesanan, dan riwayat generasi disimpan di Supabase.
- Draf balasan pelanggan dan teks promosi dibuat oleh Gemini.
- Pengiriman atau pembacaan WhatsApp otomatis belum tersedia; hasil AI harus diperiksa dan dikirim sendiri.
- Versi awal mendukung satu profil usaha per akun; pengeditan profil dan fitur multi-usaha akan disempurnakan pada iterasi berikutnya.
