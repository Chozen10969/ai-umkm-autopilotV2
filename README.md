# AI UMKM AutoPilot V2

Aplikasi web gratis untuk membantu UMKM mengelola profil usaha, produk, pesanan, dan membuat draf promosi/balasan pelanggan dengan Gemini AI.

## Arsitektur tanpa hosting berbayar
- **GitHub Pages**: hosting tampilan web statis.
- **Supabase Auth + Database**: login dan penyimpanan data dengan Row Level Security (RLS).
- **Supabase Edge Functions**: backend aman untuk memanggil Gemini AI.
- **Gemini 2.5 Flash**: membuat draf konten AI.

## Deploy tampilan web
Workflow GitHub Actions ada di `.github/workflows/deploy-pages.yml`.
1. Buka repository GitHub → **Settings → Pages**.
2. Pada **Build and deployment**, pilih **Source: GitHub Actions**.
3. Buka tab **Actions** dan tunggu workflow **Deploy static site to GitHub Pages** selesai.
4. URL aplikasi akan berbentuk `https://chozen10969.github.io/ai-umkm-autopilotV2/`.

## Aktifkan AI (wajib)
1. Buka Supabase Dashboard → project `xmnbtzuscrpfyomtasak`.
2. Buka **Edge Functions → Secrets**.
3. Tambahkan secret:
   - Name: `GEMINI_API_KEY`
   - Value: API key dari https://aistudio.google.com/apikey
4. Pastikan Edge Function `umkm-ai` berstatus **ACTIVE**.

Jangan pernah memasukkan Gemini API key, Supabase service-role key, atau secret lain ke GitHub. Hanya Supabase publishable key yang digunakan di halaman web; data tetap dilindungi autentikasi dan RLS.

## Fitur
- Daftar dan masuk dengan email/password melalui Supabase Auth.
- Profil usaha.
- Daftar produk dan harga.
- Catatan pesanan dan total omzet.
- Draf promosi untuk WhatsApp, Instagram, Facebook, dan TikTok.
- Draf balasan pelanggan.
- Riwayat hasil AI disimpan ke Supabase.

## Catatan
- Aplikasi ini tidak membaca atau mengirim WhatsApp secara otomatis; hasil AI adalah draf untuk diperiksa dan dikirim sendiri.
- Penggunaan Gemini API mengikuti kuota, kebijakan, dan kemungkinan biaya Google.
- Hosting GitHub Pages gratis untuk repository publik; batas dan ketentuan GitHub tetap berlaku.
- File FastAPI lama tetap tersimpan sebagai alternatif, tetapi versi GitHub Pages menggunakan `index.html` dan Supabase Edge Function.
