import streamlit as st

st.set_page_config(page_title="AI UMKM AutoPilot", page_icon="🛍️", layout="wide")
st.title("🛍️ AI UMKM AutoPilot")
st.caption("Asisten sederhana untuk membantu UMKM melayani pelanggan dan membuat promosi.")

with st.sidebar:
    st.header("Profil usaha")
    business = st.text_input("Nama usaha", "Kedai Saya")
    category = st.selectbox("Jenis usaha", ["Makanan & minuman", "Fashion", "Kecantikan", "Jasa", "Lainnya"])
    products = st.text_area("Produk dan harga", "Contoh: Es kopi susu Rp15.000; Roti bakar Rp12.000")
    tone = st.selectbox("Gaya bahasa", ["Ramah dan santai", "Sopan dan profesional", "Ceria dan persuasif"])
    api_key = st.text_input("Gemini API key (opsional)", type="password", help="Kunci digunakan saat sesi ini berjalan. Jangan masukkan ke kode atau repository.")

def ask_ai(prompt):
    if not api_key:
        return None
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        return response.text
    except Exception as exc:
        st.error(f"Gemini belum bisa digunakan: {exc}")
        return None

reply_tab, promo_tab, report_tab = st.tabs(["Balas pelanggan", "Konten promosi", "Laporan penjualan"])

with reply_tab:
    st.subheader("Draf balasan WhatsApp")
    customer_message = st.text_area("Pesan pelanggan", placeholder="Kak, es kopi susunya masih ada?")
    if st.button("Buat balasan", type="primary"):
        if not customer_message.strip():
            st.warning("Masukkan pesan pelanggan terlebih dahulu.")
        else:
            prompt = f"Bertindak sebagai admin UMKM Indonesia. Usaha: {business}. Kategori: {category}. Produk dan harga: {products}. Gaya: {tone}. Pesan pelanggan: {customer_message}. Buat satu balasan WhatsApp singkat dan ramah. Jangan mengarang stok, harga, promo, atau fakta yang tidak tersedia."
            answer = ask_ai(prompt)
            if answer:
                st.text_area("Hasil draf", answer, height=150)
            else:
                st.info("Contoh balasan awal (template):")
                st.text_area("Hasil draf", f"Halo Kak! Terima kasih sudah menghubungi {business}. Boleh kami bantu cek informasinya dulu ya 😊", height=100)

with promo_tab:
    st.subheader("Buat teks promosi")
    product = st.text_input("Nama produk", key="promo_product")
    details = st.text_input("Promo atau keunggulan (opsional)")
    channel = st.selectbox("Platform", ["WhatsApp", "Instagram", "Facebook", "TikTok"])
    if st.button("Buat promosi", type="primary"):
        if not product.strip():
            st.warning("Masukkan nama produk.")
        else:
            prompt = f"Buat teks promosi {channel} untuk UMKM Indonesia. Usaha {business}, produk {product}, detail {details or 'tidak diberikan'}, harga/menu {products}, gaya {tone}. Singkat, menarik, tanpa klaim yang tidak diberikan, sertakan ajakan bertindak."
            answer = ask_ai(prompt)
            st.text_area("Materi promosi", answer or f"Yuk coba {product} dari {business}! Hubungi kami untuk info dan pemesanan 😊", height=180)

with report_tab:
    st.subheader("Ringkasan penjualan manual")
    col1, col2 = st.columns(2)
    with col1:
        orders = st.number_input("Jumlah pesanan", min_value=0, step=1)
    with col2:
        revenue = st.number_input("Omzet (Rp)", min_value=0, step=1000)
    if st.button("Hitung ringkasan"):
        average = revenue / orders if orders else 0
        st.metric("Total omzet", f"Rp{revenue:,.0f}".replace(",", "."))
        st.metric("Rata-rata per pesanan", f"Rp{average:,.0f}".replace(",", "."))
        st.success(f"{business}: {orders} pesanan dengan omzet Rp{revenue:,.0f}.".replace(",", "."))

st.divider()
st.caption("MVP: aplikasi membuat draf untuk diperiksa operator. Integrasi WhatsApp otomatis belum diaktifkan.")
