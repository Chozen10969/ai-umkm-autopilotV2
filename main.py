import os
from typing import Optional

import httpx
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from google import genai

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

app = FastAPI(title="AI UMKM AutoPilot", version="2.0.0")


class BusinessIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = "Lainnya"
    description: str = ""
    tone: str = "ramah"
    phone: str = ""
    address: str = ""


class ProductIn(BaseModel):
    business_id: str
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    price: float = Field(ge=0)
    image_url: Optional[str] = None


class OrderIn(BaseModel):
    business_id: str
    customer_name: str = ""
    customer_phone: str = ""
    total: float = Field(ge=0)
    status: str = "baru"
    notes: str = ""


class GenerateIn(BaseModel):
    business_id: str
    kind: str
    input_text: str = ""
    product_name: str = ""
    platform: str = "WhatsApp"


def require_config():
    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        raise HTTPException(503, "Konfigurasi Supabase belum dipasang di Render.")


def user_context(authorization: Optional[str]):
    require_config()
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Silakan masuk terlebih dahulu.")
    token = authorization.split(" ", 1)[1].strip()
    headers = {
        "apikey": SUPABASE_PUBLISHABLE_KEY,
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
    }
    try:
        response = httpx.get(SUPABASE_URL + "/auth/v1/user", headers=headers, timeout=15)
        if response.status_code != 200:
            raise HTTPException(401, "Sesi login tidak valid. Silakan masuk kembali.")
        user = response.json()
        return user, headers
    except httpx.HTTPError:
        raise HTTPException(502, "Tidak dapat menghubungi layanan autentikasi.")


def db_request(method: str, table: str, headers: dict, params=None, payload=None):
    url = SUPABASE_URL + "/rest/v1/" + table
    request_headers = dict(headers)
    request_headers["Prefer"] = "return=representation"
    try:
        response = httpx.request(method, url, headers=request_headers, params=params,
                                 json=payload, timeout=20)
    except httpx.HTTPError:
        raise HTTPException(502, "Koneksi database gagal.")
    if response.status_code >= 400:
        # Do not expose internal database details to end users.
        raise HTTPException(400, "Permintaan database gagal. Periksa data dan coba lagi.")
    if not response.text:
        return []
    try:
        return response.json()
    except ValueError:
        return []


@app.get("/health")
def health():
    return {"status": "ok", "service": "AI UMKM AutoPilot"}


@app.get("/api/config")
def public_config():
    require_config()
    return {"supabase_url": SUPABASE_URL, "supabase_key": SUPABASE_PUBLISHABLE_KEY}


@app.get("/api/dashboard")
def dashboard(authorization: Optional[str] = Header(default=None)):
    user, headers = user_context(authorization)
    uid = user["id"]
    businesses = db_request("GET", "umkm_businesses", headers,
                             {"select": "*", "user_id": "eq." + uid, "order": "created_at.desc"})
    products = db_request("GET", "umkm_products", headers,
                           {"select": "*", "user_id": "eq." + uid, "order": "created_at.desc"})
    orders = db_request("GET", "umkm_orders", headers,
                         {"select": "*", "user_id": "eq." + uid, "order": "created_at.desc", "limit": "50"})
    return {"businesses": businesses, "products": products, "orders": orders,
            "email": user.get("email", "")}


@app.post("/api/businesses")
def create_business(data: BusinessIn, authorization: Optional[str] = Header(default=None)):
    user, headers = user_context(authorization)
    payload = data.model_dump()
    payload["user_id"] = user["id"]
    return db_request("POST", "umkm_businesses", headers, payload=payload)


@app.patch("/api/businesses/{business_id}")
def update_business(business_id: str, data: BusinessIn, authorization: Optional[str] = Header(default=None)):
    user, headers = user_context(authorization)
    payload = data.model_dump()
    payload["user_id"] = user["id"]
    return db_request("PATCH", "umkm_businesses", headers,
                      {"id": "eq." + business_id, "user_id": "eq." + user["id"]},
                      payload=payload)


@app.post("/api/products")
def create_product(data: ProductIn, authorization: Optional[str] = Header(default=None)):
    user, headers = user_context(authorization)
    payload = data.model_dump()
    payload["user_id"] = user["id"]
    return db_request("POST", "umkm_products", headers, payload=payload)


@app.post("/api/orders")
def create_order(data: OrderIn, authorization: Optional[str] = Header(default=None)):
    user, headers = user_context(authorization)
    payload = data.model_dump()
    payload["user_id"] = user["id"]
    return db_request("POST", "umkm_orders", headers, payload=payload)


@app.post("/api/generate")
def generate(data: GenerateIn, authorization: Optional[str] = Header(default=None)):
    user, headers = user_context(authorization)
    business_rows = db_request("GET", "umkm_businesses", headers, {
        "select": "*", "id": "eq." + data.business_id, "user_id": "eq." + user["id"], "limit": "1"
    })
    if not business_rows:
        raise HTTPException(404, "Profil usaha tidak ditemukan.")
    business = business_rows[0]
    products = db_request("GET", "umkm_products", headers, {
        "select": "name,price,description", "business_id": "eq." + data.business_id,
        "user_id": "eq." + user["id"], "is_active": "eq.true"
    })
    product_text = "; ".join(
        f'{p["name"]} Rp{p["price"]:,.0f} {p.get("description") or ""}' for p in products
    ) or "Belum ada produk tersimpan."
    if data.kind not in ("promo", "reply"):
        raise HTTPException(400, "Jenis konten tidak dikenal.")
    if data.kind == "promo" and not data.product_name.strip():
        raise HTTPException(400, "Isi nama produk terlebih dahulu.")
    if not GEMINI_API_KEY:
        raise HTTPException(503, "Fitur AI belum aktif. Tambahkan GEMINI_API_KEY di Render.")
    if data.kind == "promo":
        prompt = (
            f"Buat teks promosi untuk {data.platform} dalam bahasa Indonesia. "
            f"Usaha: {business['name']}; kategori: {business.get('category')}; "
            f"produk: {data.product_name}; detail: {data.input_text or 'tidak diberikan'}; "
            f"daftar produk: {product_text}; gaya: {business.get('tone', 'ramah')}. "
            "Buat menarik dan ringkas, sertakan ajakan bertindak. Jangan mengarang diskon, "
            "stok, harga, atau klaim yang tidak diberikan."
        )
    else:
        prompt = (
            f"Buat satu draf balasan pelanggan WhatsApp yang singkat dan ramah. "
            f"Usaha: {business['name']}; kategori: {business.get('category')}; "
            f"produk: {product_text}; gaya: {business.get('tone', 'ramah')}; "
            f"pesan pelanggan: {data.input_text}. Jangan mengarang stok atau fakta."
        )
    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        result = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        output = (result.text or "").strip()
        if not output:
            raise ValueError("AI tidak menghasilkan teks.")
    except Exception:
        raise HTTPException(502, "AI sedang tidak dapat membuat konten. Coba lagi nanti.")
    db_request("POST", "umkm_ai_generations", headers, payload={
        "user_id": user["id"], "business_id": data.business_id,
        "generation_type": data.kind, "input_text": data.input_text or data.product_name,
        "output_text": output
    })
    return {"output": output}


PAGE = r"""<!doctype html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI UMKM AutoPilot</title><script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>
<style>
:root{font-family:Inter,system-ui,-apple-system,Segoe UI,sans-serif;color:#172033;background:#f5f7fb}
*{box-sizing:border-box}body{margin:0}.wrap{max-width:1100px;margin:auto;padding:24px}
header{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:22px}
.brand{font-weight:800;font-size:22px;color:#15213b}.muted{color:#69758b;font-size:14px}
.panel,.card{background:white;border:1px solid #e6eaf1;border-radius:16px;padding:20px;box-shadow:0 5px 20px #17203308}
.auth{max-width:430px;margin:8vh auto}.auth h1{margin-top:0}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:16px 0}
.stat strong{font-size:24px;display:block;margin-top:6px}.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:18px 0}
button,.tab{border:0;border-radius:10px;padding:11px 15px;background:#2458d3;color:white;font-weight:650;cursor:pointer}
button.secondary,.tab{background:#edf1f8;color:#34415b}.tab.active{background:#2458d3;color:white}
input,select,textarea{width:100%;padding:11px 12px;border:1px solid #d9dfeb;border-radius:9px;font:inherit;margin:6px 0 12px;background:white}
textarea{min-height:100px;resize:vertical}label{font-size:13px;font-weight:650;color:#44516a}
h2{font-size:19px;margin:0 0 14px}h3{font-size:16px;margin:0 0 10px}.hidden{display:none!important}
.item{padding:12px 0;border-bottom:1px solid #edf0f5}.item:last-child{border:0}.notice{padding:12px;border-radius:10px;background:#edf5ff;color:#234b91;margin:12px 0}
.error{background:#fff0ef;color:#a42c25}.success{background:#ecf9f0;color:#20643a}.actions{display:flex;gap:8px;align-items:center}
@media(max-width:680px){.wrap{padding:15px}.grid,.stats{grid-template-columns:1fr}.brand{font-size:18px}header{align-items:flex-start}}
</style></head><body><div class="wrap">
<header><div><div class="brand">🛍️ AI UMKM AutoPilot</div><div class="muted">Asisten digital untuk usaha kecil Indonesia</div></div><button id="logout" class="secondary hidden">Keluar</button></header>
<div id="auth" class="panel auth"><h1>Mulai kelola usaha</h1><p class="muted">Masuk atau buat akun untuk membuka dashboard UMKM.</p>
<label>Email</label><input id="email" type="email" placeholder="nama@email.com">
<label>Password</label><input id="password" type="password" placeholder="Minimal 6 karakter">
<div class="actions"><button id="login">Masuk</button><button id="signup" class="secondary">Daftar akun</button></div><div id="authmsg" class="muted"></div>
</div>
<div id="app" class="hidden"><div class="panel"><div class="muted" id="welcome"></div><h2 id="businessTitle">Dashboard usaha</h2>
<div id="businessEmpty" class="notice hidden">Tambahkan profil usaha pertama agar fitur produk, pesanan, dan AI bisa digunakan.</div>
<div class="stats"><div class="card"><span class="muted">Produk aktif</span><strong id="productCount">0</strong></div><div class="card"><span class="muted">Pesanan tercatat</span><strong id="orderCount">0</strong></div><div class="card"><span class="muted">Total omzet pesanan</span><strong id="revenue">Rp0</strong></div></div>
<label>Pilih usaha</label><select id="businessSelect"></select></div>
<div class="tabs"><button class="tab active" data-tab="business">Profil usaha</button><button class="tab" data-tab="products">Produk</button><button class="tab" data-tab="orders">Pesanan</button><button class="tab" data-tab="ai">Asisten AI</button></div>
<section id="tab-business" class="panel"><h2>Profil usaha</h2><div class="grid"><div><label>Nama usaha</label><input id="bname" placeholder="Contoh: Kedai Kopi Kita"></div><div><label>Kategori</label><select id="bcategory"><option>Makanan & minuman</option><option>Fashion</option><option>Kecantikan</option><option>Jasa</option><option>Lainnya</option></select></div><div><label>Nomor WhatsApp</label><input id="bphone" placeholder="08xxxxxxxxxx"></div><div><label>Alamat</label><input id="baddress" placeholder="Alamat usaha"></div></div><label>Deskripsi singkat</label><textarea id="bdescription" placeholder="Ceritakan usaha kamu..."></textarea><label>Gaya bahasa AI</label><select id="btone"><option value="ramah">Ramah dan santai</option><option value="profesional">Sopan dan profesional</option><option value="ceria">Ceria dan persuasif</option></select><button id="saveBusiness">Simpan profil usaha</button></section>
<section id="tab-products" class="panel hidden"><h2>Tambah produk</h2><div class="grid"><div><label>Nama produk</label><input id="pname" placeholder="Es kopi susu"></div><div><label>Harga (Rp)</label><input id="pprice" type="number" min="0" placeholder="15000"></div></div><label>Deskripsi produk</label><input id="pdesc" placeholder="Ukuran, varian, atau keterangan"><button id="saveProduct">Simpan produk</button><h3 style="margin-top:22px">Daftar produk</h3><div id="productList" class="muted">Belum ada produk.</div></section>
<section id="tab-orders" class="panel hidden"><h2>Catat pesanan</h2><div class="grid"><div><label>Nama pelanggan</label><input id="customer" placeholder="Nama pelanggan"></div><div><label>Nomor pelanggan</label><input id="customerPhone" placeholder="08xxxxxxxxxx"></div><div><label>Total pesanan (Rp)</label><input id="total" type="number" min="0" placeholder="30000"></div><div><label>Status</label><select id="orderStatus"><option value="baru">Baru</option><option value="diproses">Diproses</option><option value="selesai">Selesai</option><option value="dibatalkan">Dibatalkan</option></select></div></div><label>Catatan</label><input id="orderNotes" placeholder="Detail pesanan"><button id="saveOrder">Simpan pesanan</button><h3 style="margin-top:22px">Pesanan terbaru</h3><div id="orderList" class="muted">Belum ada pesanan.</div></section>
<section id="tab-ai" class="panel hidden"><h2>Asisten AI</h2><div class="grid"><div><h3>Balas pelanggan</h3><label>Pesan pelanggan</label><textarea id="customerMessage" placeholder="Kak, apakah produk ini masih tersedia?"></textarea><button id="makeReply">Buat draf balasan</button></div><div><h3>Konten promosi</h3><label>Nama produk</label><input id="promoProduct" placeholder="Nama produk"><label>Platform</label><select id="platform"><option>WhatsApp</option><option>Instagram</option><option>Facebook</option><option>TikTok</option></select><label>Detail / keunggulan</label><textarea id="promoDetails" placeholder="Keunggulan produk atau promo yang benar-benar berlaku"></textarea><button id="makePromo">Buat promosi</button></div></div><div id="aiResult" class="notice hidden" style="white-space:pre-wrap;margin-top:18px"></div><p class="muted">AI membuat draf untuk diperiksa sebelum dikirim. Pengiriman WhatsApp otomatis belum diaktifkan.</p></section>
<div id="message" class="notice hidden"></div></div></div>
<script>
let supabaseClient=null,session=null,data={businesses:[],products:[],orders:[]};
const el=id=>document.getElementById(id);
function msg(text,error=false){el("message").textContent=text;el("message").className="notice "+(error?"error":"success");el("message").classList.remove("hidden")}
function money(n){return "Rp"+Number(n||0).toLocaleString("id-ID")}
async function api(path,method="GET",body=null){const r=await fetch(path,{method,headers:{"Content-Type":"application/json","Authorization":"Bearer "+session.access_token},body:body?JSON.stringify(body):null});const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.detail||"Permintaan gagal");return j}
function selected(){return el("businessSelect").value}
async function load(){data=await api("/api/dashboard");el("welcome").textContent="Login sebagai "+data.email;el("businessSelect").innerHTML="";data.businesses.forEach(b=>{let o=document.createElement("option");o.value=b.id;o.textContent=b.name;el("businessSelect").appendChild(o)});const has=data.businesses.length>0;el("businessEmpty").classList.toggle("hidden",has);el("businessTitle").textContent=has?data.businesses[0].name:"Dashboard usaha";el("productCount").textContent=data.products.length;el("orderCount").textContent=data.orders.length;el("revenue").textContent=money(data.orders.filter(o=>o.status!=="dibatalkan").reduce((s,o)=>s+Number(o.total),0));renderLists();if(has)fillBusiness(data.businesses[0]);}
function fillBusiness(b){el("businessSelect").value=b.id;el("bname").value=b.name||"";el("bcategory").value=b.category||"Lainnya";el("bphone").value=b.phone||"";el("baddress").value=b.address||"";el("bdescription").value=b.description||"";el("btone").value=b.tone||"ramah";el("businessTitle").textContent=b.name}
function renderLists(){el("productList").innerHTML=data.products.map(p=>'<div class="item"><b>'+esc(p.name)+'</b><div class="muted">'+money(p.price)+' · '+esc(p.description||"")+'</div></div>').join("")||"Belum ada produk.";el("orderList").innerHTML=data.orders.map(o=>'<div class="item"><b>'+esc(o.customer_name||"Pelanggan")+'</b><div class="muted">'+money(o.total)+' · '+esc(o.status)+' · '+new Date(o.created_at).toLocaleDateString("id-ID")+'</div></div>').join("")||"Belum ada pesanan."}
function esc(s){return String(s||"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
async function refresh(){await load()}
async function boot(){try{const c=await fetch("/api/config").then(r=>r.json());supabaseClient=window.supabase.createClient(c.supabase_url,c.supabase_key);const {data:d}=await supabaseClient.auth.getSession();session=d.session;if(session)showApp();supabaseClient.auth.onAuthStateChange((_e,s)=>{session=s;if(s)showApp();else showAuth()})}catch(e){el("authmsg").textContent=e.message}}
function showAuth(){el("auth").classList.remove("hidden");el("app").classList.add("hidden");el("logout").classList.add("hidden")}
async function showApp(){el("auth").classList.add("hidden");el("app").classList.remove("hidden");el("logout").classList.remove("hidden");try{await load()}catch(e){msg(e.message,true)}}
el("login").onclick=async()=>{try{const {error}=await supabaseClient.auth.signInWithPassword({email:el("email").value,password:el("password").value});if(error)throw error;el("authmsg").textContent="Berhasil masuk."}catch(e){el("authmsg").textContent=e.message}};
el("signup").onclick=async()=>{try{const {data:d,error}=await supabaseClient.auth.signUp({email:el("email").value,password:el("password").value});if(error)throw error;el("authmsg").textContent=d.session?"Akun dibuat.":"Akun dibuat. Periksa email jika verifikasi diminta."}catch(e){el("authmsg").textContent=e.message}};
el("logout").onclick=()=>supabaseClient.auth.signOut();
document.querySelectorAll(".tab").forEach(b=>b.onclick=()=>{document.querySelectorAll(".tab").forEach(x=>x.classList.remove("active"));b.classList.add("active");["business","products","orders","ai"].forEach(t=>el("tab-"+t).classList.toggle("hidden",t!==b.dataset.tab))});
el("businessSelect").onchange=()=>{const b=data.businesses.find(x=>x.id===selected());if(b)fillBusiness(b)};
el("saveBusiness").onclick=async()=>{try{const payload={name:el("bname").value,category:el("bcategory").value,phone:el("bphone").value,address:el("baddress").value,description:el("bdescription").value,tone:el("btone").value};if(!payload.name.trim())throw Error("Isi nama usaha.");if(selected()){msg("Untuk versi awal, profil usaha dibuat sekali. Edit lanjutan akan ditambahkan berikutnya.",true);return}await api("/api/businesses","POST",payload);await refresh();msg("Profil usaha tersimpan.")}catch(e){msg(e.message,true)}};
el("saveProduct").onclick=async()=>{try{if(!selected())throw Error("Buat profil usaha terlebih dahulu.");await api("/api/products","POST",{business_id:selected(),name:el("pname").value,price:Number(el("pprice").value||0),description:el("pdesc").value});el("pname").value="";el("pprice").value="";el("pdesc").value="";await refresh();msg("Produk berhasil disimpan.")}catch(e){msg(e.message,true)}};
el("saveOrder").onclick=async()=>{try{if(!selected())throw Error("Buat profil usaha terlebih dahulu.");await api("/api/orders","POST",{business_id:selected(),customer_name:el("customer").value,customer_phone:el("customerPhone").value,total:Number(el("total").value||0),status:el("orderStatus").value,notes:el("orderNotes").value});await refresh();msg("Pesanan berhasil dicatat.")}catch(e){msg(e.message,true)}};
async function generate(kind){try{if(!selected())throw Error("Buat profil usaha terlebih dahulu.");const payload=kind==="reply"?{business_id:selected(),kind:"reply",input_text:el("customerMessage").value}:{business_id:selected(),kind:"promo",product_name:el("promoProduct").value,input_text:el("promoDetails").value,platform:el("platform").value};const d=await api("/api/generate","POST",payload);el("aiResult").textContent=d.output;el("aiResult").classList.remove("hidden")}catch(e){msg(e.message,true)}}
el("makeReply").onclick=()=>generate("reply");el("makePromo").onclick=()=>generate("promo");
boot();
</script></body></html>"""


@app.get("/", response_class=HTMLResponse)
def home():
    return PAGE
