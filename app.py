import streamlit as st
import os
import time
import json
import subprocess
import requests
import pandas as pd
from pathlib import Path  # <--- FIXED: Restore this import
from datetime import datetime
from streamlit_lottie import st_lottie

# Import Backend
from config.config import config
from pipeline import BimanualTrackingPipeline
from core.sui_buyer import SuiBuyer
from storage.walrus_client import WalrusStorageClient

# ==========================================
# 0. SETUP & STATE
# ==========================================
REGISTRY_FILE = "global_registry.json"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
os.makedirs(DOWNLOADS_DIR, exist_ok=True)

st.set_page_config(
    page_title="PERCEPTA | MARKET",
    page_icon="⌖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize Helpers
if 'buyer' not in st.session_state:
    st.session_state['buyer'] = SuiBuyer(config)
if 'walrus' not in st.session_state:
    st.session_state['walrus'] = WalrusStorageClient(config.WALRUS_PUBLISHER, config.WALRUS_AGGREGATOR)
if 'licenses' not in st.session_state:
    st.session_state['licenses'] = {} 
if 'decryption_error' not in st.session_state:
    st.session_state['decryption_error'] = None

# ==========================================
# 1. HELPER FUNCTIONS
# ==========================================
class GlobalRegistry:
    @staticmethod
    def load():
        if not os.path.exists(REGISTRY_FILE): return []
        with open(REGISTRY_FILE, 'r') as f: return json.load(f)

    @staticmethod
    def add_entry(manifest, quality_score, task_annotations, listing_object_id):
        registry = GlobalRegistry.load()
        entry = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "task_id": task_annotations['task_id'],
            "task_name": task_annotations['task'],
            "category": task_annotations['category'],
            "quality": round(float(quality_score), 1),     
            "price_sui": 0.0,
            "blob_id": manifest.get('archive_blob_id', 'PENDING'),
            "encryption_scope": manifest.get('encryption_scope', 'N/A'),
            "listing_object_id": listing_object_id, 
            "download_url": manifest.get('archive_access_url', '#'),
            "verified": bool(quality_score > 70)           
        }
        registry.insert(0, entry)
        with open(REGISTRY_FILE, 'w') as f: json.dump(registry, f, indent=2)
        return entry

def run_decryption(blob_id, scope_id, license_id, task_id, listing_obj_id):
    enc_path = os.path.join(DOWNLOADS_DIR, f"{blob_id}.enc")
    zip_path = os.path.join(DOWNLOADS_DIR, f"{task_id}.zip")
    
    # 1. Download if needed
    if not os.path.exists(enc_path):
        with st.spinner("Downloading Encrypted Blob form Walrus..."):
            if not st.session_state['walrus'].download_blob(blob_id, enc_path):
                st.session_state['decryption_error'] = "Download Failed"
                return None
    
    # 2. Decrypt via Bridge
    with st.status("🔐 Seal Protocol: Decrypting...", expanded=True):
        priv_key = st.session_state['buyer'].get_private_key()
        
        cmd = [
            "npx", "ts-node", "utils/decrypt_bridge.ts",
            priv_key,
            config.SUI_PACKAGE_ID,
            scope_id,
            license_id,
            listing_obj_id, 
            enc_path,
            zip_path
        ]
        try:
            result = subprocess.run(cmd, check=True, capture_output=True, text=True)
            print("\n✅ [BRIDGE SUCCESS]")
            print(result.stdout)
            return zip_path
        except subprocess.CalledProcessError as e:
            error_msg = f"Decryption Failed!\nSTDERR: {e.stderr}\nSTDOUT: {e.stdout}"
            print("\n❌ [BRIDGE ERROR]")
            print(error_msg)
            st.session_state['decryption_error'] = error_msg
            return None

def save_uploaded_file(uploaded_file):
    temp_dir = Path(config.DATASET_DIR) / "videos" / "raw"
    os.makedirs(temp_dir, exist_ok=True)
    file_path = temp_dir / uploaded_file.name
    with open(file_path, "wb") as f: f.write(uploaded_file.getbuffer())
    return str(file_path)

# ==========================================
# 2. ASSET LOADER
# ==========================================
@st.cache_data(ttl=3600)
def load_lottieurl(url: str):
    try:
        r = requests.get(url, timeout=2)
        if r.status_code != 200: return None
        return r.json()
    except: return None

lottie_robot = load_lottieurl("https://assets3.lottiefiles.com/packages/lf20_x17ybolp.json")

# ==========================================
# 3. STYLING
# ==========================================
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Mono:ital,wght@0,400;0,700;1,400&display=swap');
    * { font-family: 'Space Mono', monospace !important; }
    .stApp { background-color: #ffffff; background-image: linear-gradient(#e5e5e5 1px, transparent 1px), linear-gradient(90deg, #e5e5e5 1px, transparent 1px); background-size: 40px 40px; }
    .market-card { border: 2px solid #000; padding: 20px; background: white; margin-bottom: 20px; }
    div.stButton > button { border: 2px solid #000 !important; border-radius: 0px !important; font-weight: 700; text-transform: uppercase; }
    .error-box { border: 2px solid red; background-color: #ffe6e6; padding: 15px; margin-bottom: 20px; color: red; }
</style>
""", unsafe_allow_html=True)

# ==========================================
# 4. MAIN LAYOUT
# ==========================================
with st.sidebar:
    st.title("PERCEPTA")
    st.caption("v3.1.3 MARKET")
    st.markdown("---")
    category = st.selectbox("CATEGORY", ["Household", "Industrial", "Medical"])
    st.markdown("**NETWORK: TESTNET**")

st.title("EMBODIED AI MARKETPLACE")
tab1, tab2, tab3 = st.tabs(["// DATA_FACTORY", "// GLOBAL_LEDGER", "// MY_DOWNLOADS"])

# --- TAB 1: SELLER ---
with tab1:
    c_form, c_visual = st.columns([1.5, 1], gap="large")
    with c_form:
        st.subheader("01 DATA INGESTION")
        uploaded_file = st.file_uploader("UPLOAD VIDEO", type=['mp4'])
        
        st.markdown("<br>", unsafe_allow_html=True)
        with st.container():
            st.subheader("02 METADATA ENRICHMENT")
            m1, m2 = st.columns(2)
            task_name = m1.text_input("TASK NAME", "Placing Object")
            m2.text_input("TIMESTAMP", value=time.strftime("%H:%M:%S"), disabled=True)
            
            recipient = st.text_input("SELLER WALLET (0x...)", help="Funds sent here")
            
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("PROCESS & LIST"):
                if uploaded_file and recipient:
                    path = save_uploaded_file(uploaded_file)
                    pipeline = BimanualTrackingPipeline(config)
                    task_id = config.get_task_id(category, task_name)
                    ann = {'category': category, 'task': task_name, 'task_id': task_id, 'notes': ''}
                    
                    with st.status("Processing...", expanded=True):
                        res = pipeline.run(path, ann, True, recipient)
                        
                        if res.get('walrus_manifest'):
                            obj_id = res.get('sui_listing_id', 'UNKNOWN')
                            GlobalRegistry.add_entry(
                                res['walrus_manifest'], 
                                res['quality_report']['quality_score'], 
                                ann,
                                obj_id 
                            )
                            st.success("✅ LISTED")
                            st.rerun()

    with c_visual:
        st.markdown("<div style='margin-top: 55px;'></div>", unsafe_allow_html=True)
        if lottie_robot:
            st_lottie(lottie_robot, height=200, key="idle_robot")
        st.info("ℹ️ Data encrypted locally.")

# --- TAB 2: MARKETPLACE ---
with tab2:
    items = GlobalRegistry.load()
    if not items: st.info("MARKETPLACE EMPTY")
    
    for item in items:
        with st.container():
            listing_obj_id = item.get('listing_object_id', 'MISSING')
            st.markdown(f"""
            <div class="market-card">
                <div style="display:flex; justify-content:space-between;">
                    <h3>{item.get('task_name', item['task_id'])}</h3>
                    <span style="background:black; color:white; padding:2px 8px;">{item['category']}</span>
                </div>
                <div style="font-size:0.8em; color:#666;">LISTING: {listing_obj_id}</div>
            </div>
            """, unsafe_allow_html=True)
            
            c1, c2, c3 = st.columns([1, 1, 2])
            c1.metric("QUALITY", item['quality'])
            c2.metric("PRICE", f"{item['price_sui']} SUI")
            
            with c3:
                if item['task_id'] in st.session_state['licenses']:
                    st.success("🔓 LICENSE OWNED")
                else:
                    disabled = listing_obj_id == "MISSING" or listing_obj_id == "UNKNOWN"
                    if st.button(f"CLAIM LICENSE", key=f"buy_{item['task_id']}", disabled=disabled):
                        with st.status("Processing Transaction..."):
                            lic_id = st.session_state['buyer'].buy_license(
                                listing_obj_id, 
                                int(item['price_sui'] * 1_000_000_000)
                            )
                            if lic_id:
                                st.session_state['licenses'][item['task_id']] = lic_id
                                st.rerun()

# --- TAB 3: DOWNLOADS ---
with tab3:
    st.subheader("DECRYPTED ASSETS")
    if st.session_state['decryption_error']:
        st.markdown(f"""<div class="error-box"><strong>❌ DECRYPTION ERROR:</strong><pre>{st.session_state['decryption_error']}</pre></div>""", unsafe_allow_html=True)
        if st.button("DISMISS"): 
            st.session_state['decryption_error'] = None
            st.rerun()

    owned_tasks = st.session_state['licenses'].keys()
    for task_id in owned_tasks:
        item = next((i for i in GlobalRegistry.load() if i['task_id'] == task_id), None)
        if not item: continue
        
        local_path = os.path.join(DOWNLOADS_DIR, f"{task_id}.zip")
        file_ready = os.path.exists(local_path)
        
        with st.container():
            st.markdown(f"### 🔓 {item.get('task_name', task_id)}")
            if file_ready:
                with open(local_path, "rb") as f:
                    st.download_button("⬇️ SAVE ZIP", f, f"{task_id}.zip", "application/zip", key=f"s_{task_id}")
            else:
                if st.button(f"🔐 DECRYPT", key=f"d_{task_id}"):
                    st.session_state['decryption_error'] = None
                    result_path = run_decryption(
                        item['blob_id'], 
                        item['encryption_scope'], 
                        st.session_state['licenses'][task_id], 
                        task_id,
                        item.get('listing_object_id', '')
                    )
                    if result_path: st.rerun()
            st.markdown("---")