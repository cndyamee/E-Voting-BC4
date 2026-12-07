import streamlit as st
import streamlit.components.v1 as components
from web3 import Web3
import plotly.express as px
import json
import os
import urllib.parse
import pandas as pd
from datetime import datetime

# --- KONFIGURASI HALAMAN ---
st.set_page_config(
    page_title="E-Voting Terdesentralisasi",
    page_icon="🗳️",
    layout="wide"
)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# --- CSS TEMA NAVY DARK MODE ---
st.markdown("""
    <style>
    .stApp, header[data-testid="stHeader"] { background-color: #0E1629 !important; }
    section[data-testid="stSidebar"] { background-color: #162038 !important; }
    
    h1, h2, h3, h4, p, label, li, strong, span, small,
    div[data-testid="stMarkdownContainer"],
    div[data-testid="stMetricValue"], div[data-testid="stMetricLabel"],
    div[data-testid="stCaptionContainer"] {
        color: #FFFFFF !important;
    }

    code {
        background-color: #1E293B !important;
        color: #38BDF8 !important;
        border: 1px solid #334155 !important;
        padding: 2px 6px !important;
        border-radius: 4px !important;
    }

    .stButton > button, div[data-testid="stFormSubmitButton"] > button, .stDownloadButton > button {
        background-color: #1E293B !important;
        border: 1px solid #38BDF8 !important;
    }
    .stButton > button p, .stButton > button span,
    div[data-testid="stFormSubmitButton"] > button p, div[data-testid="stFormSubmitButton"] > button span,
    .stDownloadButton > button p, .stDownloadButton > button span {
        color: #FFFFFF !important;
        font-weight: 700 !important;
    }

    .stTextInput input, .stTextArea textarea {
        color: #1E1E1E !important;
        background-color: #F1F5F9 !important;
        font-weight: 600 !important;
    }

    div[data-baseweb="select"] > div {
        background-color: #F1F5F9 !important;
    }
    div[data-baseweb="select"] span, div[data-baseweb="select"] div {
        color: #1E1E1E !important;
        font-weight: 600 !important;
    }
    ul[data-baseweb="menu"] li, ul[data-baseweb="menu"] li span {
        color: #1E1E1E !important;
        background-color: #FFFFFF !important;
    }

    section[data-testid="stFileUploaderDropzone"] {
        background-color: #1E293B !important;
        border: 1px dashed #38BDF8 !important;
    }
    section[data-testid="stFileUploaderDropzone"] span,
    section[data-testid="stFileUploaderDropzone"] small,
    section[data-testid="stFileUploaderDropzone"] div {
        color: #FFFFFF !important;
    }
    section[data-testid="stFileUploaderDropzone"] button {
        background-color: #0284C7 !important;
        color: #FFFFFF !important;
        border: none !important;
    }

    div[data-testid="stAlert"] {
        background-color: #1E293B !important;
        border-left: 5px solid #38BDF8 !important;
    }
    div[data-testid="stAlert"] p, div[data-testid="stAlert"] span, div[data-testid="stAlert"] div {
        color: #FFFFFF !important;
        font-weight: 600 !important;
    }
    </style>
""", unsafe_allow_html=True)

# --- INISIALISASI SESSION STATE ---
if "connected_wallet" not in st.session_state:
    st.session_state.connected_wallet = ""
if "confirm_vote_id" not in st.session_state:
    st.session_state.confirm_vote_id = None
if "pending_candidate" not in st.session_state:
    st.session_state.pending_candidate = None

# --- BACA QUERY PARAMS DARI METAMASK CONNECT ---
if "wallet" in st.query_params:
    qp_wallet = st.query_params["wallet"].strip()
    if Web3.is_address(qp_wallet):
        st.session_state.connected_wallet = Web3.to_checksum_address(qp_wallet)

# --- KONEKSI WEB3.PY KE SEPOLIA (SESUAI MODUL BAGIAN 2A) ---
try:
    SEPOLIA_RPC_URL = st.secrets["SEPOLIA_RPC_URL"]
    CONTRACT_ADDRESS = st.secrets["CONTRACT_ADDRESS"]
except Exception:
    st.error("Konfigurasi SEPOLIA_RPC_URL dan CONTRACT_ADDRESS belum ditemukan di .streamlit/secrets.toml atau Streamlit Secrets.")
    st.stop()

w3 = Web3(Web3.HTTPProvider(SEPOLIA_RPC_URL))
if not w3.is_connected():
    st.error("RPC Sepolia tidak terhubung. Periksa SEPOLIA_RPC_URL Anda.")
    st.stop()

if w3.eth.chain_id != 11155111:
    st.error(f"Chain ID salah ({w3.eth.chain_id}). Aplikasi wajib terhubung ke Sepolia (11155111).")
    st.stop()

@st.cache_resource
def load_contract():
    abi_path = "contracts/EVotingHIMAFOR.json"
    if not os.path.exists(abi_path):
        abi_path = "artifacts/contracts/EVotingHIMAFOR.sol/EVotingHIMAFOR.json"
    with open(abi_path, "r") as f:
        artifact = json.load(f)
    abi = artifact["abi"]
    address = Web3.to_checksum_address(CONTRACT_ADDRESS)
    return w3.eth.contract(address=address, abi=abi), abi, address

try:
    contract, contract_abi, contract_address = load_contract()
except Exception as e:
    st.error(f"Gagal memuat ABI Smart Contract: {e}")
    st.stop()

# --- KOMPONEN BROWSER METAMASK & ETHERS.JS (SESUAI MODUL BAGIAN 2C) ---
def render_metamask_connector():
    html_code = """
    <div style="font-family: sans-serif; color: #FFFFFF;">
        <button id="connectBtn" onclick="connectMetaMask()" style="
            width: 100%;
            background: linear-gradient(90deg, #F6851B, #E2761B);
            color: white;
            border: none;
            padding: 10px 14px;
            border-radius: 8px;
            font-weight: bold;
            cursor: pointer;
            font-size: 14px;
        ">🦊 Hubungkan MetaMask</button>
        <div id="mmStatus" style="font-size: 12px; color: #94A3B8; margin-top: 8px; word-break: break-all;"></div>
    </div>
    <script>
    let eip6963Provider = null;
    function listenProviders(win) {
        try {
            win.addEventListener("eip6963:announceProvider", (event) => {
                if (event.detail && event.detail.provider) {
                    eip6963Provider = event.detail.provider;
                }
            });
            win.dispatchEvent(new Event("eip6963:requestProvider"));
        } catch (e) {}
    }
    listenProviders(window);
    try { if (window.parent && window.parent !== window) listenProviders(window.parent); } catch (e) {}

    function getEthereumProvider() {
        if (eip6963Provider) return eip6963Provider;
        if (typeof window.ethereum !== "undefined") return window.ethereum;
        try {
            if (window.parent && typeof window.parent.ethereum !== "undefined") {
                return window.parent.ethereum;
            }
        } catch (e) {}
        return null;
    }

    async function connectMetaMask() {
        const statusEl = document.getElementById("mmStatus");
        const eth = getEthereumProvider();
        if (!eth) {
            statusEl.innerHTML = "❌ Extension MetaMask tidak terdeteksi.";
            statusEl.style.color = "#F87171";
            return;
        }
        try {
            statusEl.innerHTML = "Meminta izin MetaMask...";
            const accounts = await eth.request({ method: "eth_requestAccounts" });
            const chainId = await eth.request({ method: "eth_chainId" });
            if (chainId !== "0xaa36a7") {
                statusEl.innerHTML = "⚠️ Pindahkan jaringan MetaMask ke Sepolia!";
                statusEl.style.color = "#FBBF24";
                try {
                    await eth.request({
                        method: "wallet_switchEthereumChain",
                        params: [{ chainId: "0xaa36a7" }],
                    });
                } catch (switchErr) {
                    return;
                }
            }
            const account = accounts[0];
            try { await navigator.clipboard.writeText(account); } catch (e) {}
            statusEl.innerHTML = `<span style="color:#4ADE80; font-weight:bold;">✅ Terhubung (Sepolia)!</span><br>
                <span style="color:#38BDF8;">${account}</span><br>
                <small style="color:#94A3B8;">Alamat otomatis disalin — tempel (Ctrl+V) di kotak bawah jika belum terisi.</small>`;
        } catch (err) {
            statusEl.innerHTML = "❌ Koneksi dibatalkan: " + err.message;
            statusEl.style.color = "#F87171";
        }
    }
    </script>
    """
    components.html(html_code, height=130)

def render_metamask_tx_button(button_label, function_name, args_list, unique_key):
    args_json = json.dumps(args_list)
    abi_json = json.dumps(contract_abi)
    html_code = f"""
    <div style="font-family: sans-serif; background-color: #1E293B; padding: 14px; border-radius: 8px; border: 1px solid #38BDF8;">
        <button id="txBtn_{unique_key}" onclick="executeTx_{unique_key}()" style="
            background: linear-gradient(90deg, #0284C7, #0369A1);
            color: #FFFFFF;
            border: 1px solid #38BDF8;
            padding: 10px 18px;
            border-radius: 6px;
            font-weight: bold;
            cursor: pointer;
            font-size: 14px;
        ">🦊 {button_label}</button>
        <div id="txStatus_{unique_key}" style="margin-top: 10px; font-size: 13px; color: #E2E8F0; word-break: break-all;"></div>
    </div>

    <script src="https://cdnjs.cloudflare.com/ajax/libs/ethers/6.13.4/ethers.umd.min.js"></script>
    <script>
    let eip6963TxProvider_{unique_key} = null;
    function listenTxProviders_{unique_key}(win) {{
        try {{
            win.addEventListener("eip6963:announceProvider", (event) => {{
                if (event.detail && event.detail.provider) {{
                    eip6963TxProvider_{unique_key} = event.detail.provider;
                }}
            }});
            win.dispatchEvent(new Event("eip6963:requestProvider"));
        }} catch (e) {{}}
    }}
    listenTxProviders_{unique_key}(window);
    try {{ if (window.parent && window.parent !== window) listenTxProviders_{unique_key}(window.parent); }} catch (e) {{}}

    function getTxEthereumProvider_{unique_key}() {{
        if (eip6963TxProvider_{unique_key}) return eip6963TxProvider_{unique_key};
        if (typeof window.ethereum !== "undefined") return window.ethereum;
        try {{
            if (window.parent && typeof window.parent.ethereum !== "undefined") {{
                return window.parent.ethereum;
            }}
        }} catch (e) {{}}
        return null;
    }}

    async function executeTx_{unique_key}() {{
        const statusEl = document.getElementById("txStatus_{unique_key}");
        const btn = document.getElementById("txBtn_{unique_key}");
        const eth = getTxEthereumProvider_{unique_key}();

        if (!eth) {{
            statusEl.innerHTML = "<span style='color:#F87171;'>❌ MetaMask tidak terdeteksi! Pastikan extension MetaMask aktif & diizinkan pada halaman ini.</span>";
            return;
        }}

        try {{
            btn.disabled = true;
            statusEl.innerHTML = "⏳ Menghubungkan ke MetaMask...";

            const provider = new ethers.BrowserProvider(eth);
            await provider.send("eth_requestAccounts", []);
            const network = await provider.getNetwork();

            if (Number(network.chainId) !== 11155111) {{
                statusEl.innerHTML = "<span style='color:#FBBF24;'>⚠️ Jaringan MetaMask bukan Sepolia (11155111). Silakan ubah jaringan ke Sepolia lalu coba lagi.</span>";
                btn.disabled = false;
                return;
            }}

            const signer = await provider.getSigner();
            const contract = new ethers.Contract("{contract_address}", {abi_json}, signer);
            const args = {args_json};

            statusEl.innerHTML = "🦊 Silakan konfirmasi transaksi di popup MetaMask...";
            const tx = await contract["{function_name}"](...args);

            statusEl.innerHTML = `⏳ Transaksi dikirim! Menunggu konfirmasi blok Sepolia...<br>Tx Hash: <a href="https://sepolia.etherscan.io/tx/${{tx.hash}}" target="_blank" style="color:#38BDF8;">${{tx.hash}}</a>`;
            const receipt = await tx.wait();

            statusEl.innerHTML = `<span style='color:#4ADE80; font-weight:bold;'>✅ Transaksi Berhasil (Block #${{receipt.blockNumber}})!</span><br>Tx Hash: <a href="https://sepolia.etherscan.io/tx/${{tx.hash}}" target="_blank" style="color:#38BDF8;">${{tx.hash}}</a><br><small style='color:#94A3B8;'>Klik tombol 'Refresh Data Blockchain' di Sidebar untuk memperbarui tampilan.</small>`;
            btn.disabled = false;
        }} catch (error) {{
            console.error(error);
            const msg = error.reason || error.shortMessage || error.message || "Transaksi gagal atau dibatalkan.";
            statusEl.innerHTML = `<span style='color:#F87171;'>❌ Gagal: ${{msg}}</span>`;
            btn.disabled = false;
        }}
    }}
    </script>
    """
    components.html(html_code, height=155)

# --- FUNGSI FOTO & BACA DATA BLOCKCHAIN (WEB3.PY) ---
def get_candidate_photo(candidate_id, name):
    for ext in ["png", "jpg", "jpeg"]:
        local_path = os.path.join(UPLOAD_DIR, f"kandidat_{candidate_id}.{ext}")
        if os.path.exists(local_path):
            return local_path
    encoded = urllib.parse.quote(name)
    return f"https://ui-avatars.com/api/?name={encoded}&background=0284C7&color=FFFFFF&size=256&bold=true"

def fetch_blockchain_data():
    candidates = []
    votes = []
    voted_wallets = set()

    try:
        total_candidates = contract.functions.candidateCount().call()

        for i in range(1, total_candidates + 1):
            rec_id, nama, visi, misi, jumlah_suara = (
                contract.functions.getCandidate(i).call()
            )
            candidates.append({
                "ID": rec_id,
                "Nama Kandidat": nama,
                "Visi & Misi": f"Visi: {visi} | Misi: {misi}",
                "Foto": get_candidate_photo(rec_id, nama),
                "Waktu Daftar": "Tercatat di Sepolia",
                "Pendaftar": "Admin HIMAFOR",
                "Suara": jumlah_suara
            })

        try:
            vote_events = contract.events.VoteCast.get_logs(
                from_block=0,
                to_block="latest"
            )
        except Exception:
            latest_block = w3.eth.block_number
            vote_events = contract.events.VoteCast.get_logs(
                from_block=max(0, latest_block - 9),
                to_block="latest"
            )

        for event in vote_events:
            candidate_id = event["args"]["candidateId"]
            voter = event["args"]["voter"]

            candidate_name = next(
                (c["Nama Kandidat"] for c in candidates if c["ID"] == candidate_id),
                "Tidak diketahui"
            )

            block = w3.eth.get_block(event["blockNumber"])
            waktu = datetime.fromtimestamp(block["timestamp"]).strftime("%Y-%m-%d %H:%M:%S")

            votes.append({
                "Tx ID": event["transactionHash"].hex(),
                "ID Kandidat": candidate_id,
                "Nama Kandidat": candidate_name,
                "Wallet Pemilih": voter,
                "Waktu Voting": waktu
            })
            voted_wallets.add(voter.lower())

    except Exception as e:
        st.error(f"Gagal membaca data dari Smart Contract: {repr(e)}")

    return candidates, votes, voted_wallets

candidates_data, votes_data, voted_wallets_set = fetch_blockchain_data()

# --- SIDEBAR ---
with st.sidebar:
    st.title("🗳️ E-Voting DApp")
    menu = st.radio(
        "Navigasi Halaman:",
        ["1. Dashboard", "2. Candidate List & Detail", "3. Form Input Kandidat", "4. Voting Page", "5. Results & Verification", "6. Admin Panel"]
    )
    st.markdown("---")
    st.subheader("🔌 Status Jaringan")
    st.success("🟢 Sepolia Connected (11155111)")
    st.caption(f"Contract: `{contract_address[:12]}...`")

    st.markdown("---")
    st.subheader("👛 Koneksi Wallet MetaMask")
    render_metamask_connector()

    manual_wallet = st.text_input(
        "Atau tempel Alamat Wallet aktif:",
        value=st.session_state.connected_wallet,
        placeholder="0x..."
    ).strip()

    if manual_wallet != st.session_state.connected_wallet:
        st.session_state.connected_wallet = manual_wallet

    user_wallet = st.session_state.connected_wallet
    wallet_valid = False

    if user_wallet:
        if w3.is_address(user_wallet):
            wallet_valid = True
            st.info(f"Wallet: `{user_wallet[:6]}...{user_wallet[-4:]}` ✅")
            try:
                bal = w3.from_wei(w3.eth.get_balance(Web3.to_checksum_address(user_wallet)), "ether")
                st.caption(f"Saldo: **{bal:.4f} SepoliaETH**")
            except Exception:
                pass
        else:
            st.error("Alamat wallet tidak valid!")

    st.markdown("---")
    if st.button("🔄 Refresh Data Blockchain"):
        st.rerun()

# --- HALAMAN 1: DASHBOARD ---
if menu == "1. Dashboard":
    st.title("📊 Dashboard E-Voting Terdesentralisasi")
    st.markdown("Sistem pemungutan suara digital transparan di jaringan **Ethereum Sepolia** menggunakan **Web3.py** dan **MetaMask**.")
    st.markdown("---")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Jumlah Kandidat", f"{len(candidates_data)} Paslon")
    col2.metric("Total Suara Masuk", f"{len(votes_data)} Suara")
    col3.metric("Total Pemilih Unik", f"{len(voted_wallets_set)} Wallet")
    col4.metric("Status Pemilihan", "🟢 Aktif Berlangsung" if candidates_data else "🟡 Menunggu Kandidat")
    st.markdown("---")
    st.write(f"- **Network:** `Ethereum Sepolia Testnet (Chain ID: 11155111)`")
    st.write(f"- **Alamat Contract:** `{contract_address}`")
    st.markdown(f"- **Sepolia Etherscan:** [Lihat Smart Contract di Etherscan](https://sepolia.etherscan.io/address/{contract_address})")

# --- HALAMAN 2: CANDIDATE LIST & DETAIL ---
elif menu == "2. Candidate List & Detail":
    st.title("👥 Daftar Kandidat & Detail Data")
    st.markdown("---")
    if not candidates_data:
        st.warning("Belum ada kandidat terdaftar.")
    else:
        cols = st.columns(min(len(candidates_data), 3))
        for idx, c in enumerate(candidates_data):
            with cols[idx % 3]:
                with st.container(border=True):
                    st.image(c["Foto"], width=150)
                    st.markdown(f"### Kandidat #{c['ID']}")
                    st.markdown(f"#### **{c['Nama Kandidat']}**")
                    st.write(f"**Visi & Misi:** {c['Visi & Misi']}")
                    st.caption(f"Perolehan: **{c['Suara']} Suara**")
        st.markdown("---")
        st.dataframe(pd.DataFrame(candidates_data)[["ID", "Nama Kandidat", "Visi & Misi", "Suara", "Waktu Daftar"]], use_container_width=True, hide_index=True)

        selected_id = st.selectbox("Pilih ID Kandidat untuk detail:", options=[c["ID"] for c in candidates_data])
        detail = next(c for c in candidates_data if c["ID"] == selected_id)
        with st.container(border=True):
            c_img, c_info = st.columns([1, 3])
            with c_img:
                st.image(detail["Foto"], width=160)
            with c_info:
                st.write(f"**ID Blockchain:** `{detail['ID']}`")
                st.write(f"**Nama Kandidat:** {detail['Nama Kandidat']}")
                st.write(f"**Visi & Misi:** {detail['Visi & Misi']}")
                st.write(f"**Jumlah Suara:** {detail['Suara']} Suara")
                st.write(f"**Pendaftar:** `{detail['Pendaftar']}`")

# --- HALAMAN 3: FORM INPUT KANDIDAT ---
elif menu == "3. Form Input Kandidat":
    st.title("➕ Form Pendaftaran Kandidat Baru")
    st.markdown("---")

    if not wallet_valid:
        st.warning("Hubungkan wallet admin via MetaMask di Sidebar terlebih dahulu.")
    else:
        admin_address = contract.functions.admin().call()
        if user_wallet.lower() != admin_address.lower():
            st.error("Akses ditolak! Hanya wallet admin yang dapat mendaftarkan kandidat.")
        else:
            with st.form("form_input_kandidat"):
                nama_baru = st.text_input("Nama Lengkap Kandidat / Paslon *")
                visi_baru = st.text_area("Visi Kandidat *")
                misi_baru = st.text_area("Misi Kandidat *")
                foto_file = st.file_uploader(
                    "Upload Foto Kandidat (JPG / PNG)",
                    type=["jpg", "jpeg", "png"]
                )
                submit_btn = st.form_submit_button("Siapkan Transaksi Kandidat")

                if submit_btn:
                    if not nama_baru.strip() or not visi_baru.strip() or not misi_baru.strip():
                        st.error("Nama, Visi, dan Misi wajib diisi!")
                    else:
                        if foto_file is not None:
                            next_id = contract.functions.candidateCount().call() + 1
                            ext = foto_file.name.split(".")[-1].lower()
                            save_path = os.path.join(UPLOAD_DIR, f"kandidat_{next_id}.{ext}")
                            with open(save_path, "wb") as f:
                                f.write(foto_file.getbuffer())
                        st.session_state.pending_candidate = {
                            "nama": nama_baru.strip(),
                            "visi": visi_baru.strip(),
                            "misi": misi_baru.strip()
                        }

            if st.session_state.pending_candidate:
                cand = st.session_state.pending_candidate
                st.info(f"Siap mendaftarkan kandidat **{cand['nama']}** ke Sepolia. Klik tombol di bawah untuk menandatangani via MetaMask:")
                render_metamask_tx_button(
                    f"Kirim Transaksi Daftar Kandidat ({cand['nama']})",
                    "registerCandidate",
                    [cand["nama"], cand["visi"], cand["misi"]],
                    "reg_candidate"
                )

# --- HALAMAN 4: VOTING PAGE ---
elif menu == "4. Voting Page":
    st.title("🗳️ Bilik Pemungutan Suara")
    st.markdown("---")

    if not wallet_valid:
        st.warning("Wallet belum terhubung. Klik 'Connect MetaMask' di Sidebar.")
    else:
        try:
            registered, verified, already_voted = (
                contract.functions.getVoterStatus(
                    Web3.to_checksum_address(user_wallet)
                ).call()
            )

            if not registered:
                st.warning("Wallet belum terdaftar sebagai pemilih.")
            elif not verified:
                st.warning("Wallet belum diverifikasi oleh admin.")
            elif already_voted:
                st.error("Wallet ini sudah menggunakan hak pilih.")
            else:
                election_open = contract.functions.electionOpen().call()

                if not election_open:
                    st.warning("Pemilihan belum dibuka atau sudah ditutup.")
                else:
                    st.success("Wallet terverifikasi dan dapat melakukan voting.")

                    for c in candidates_data:
                        with st.container(border=True):
                            col_foto, col_detail = st.columns([1, 4])
                            with col_foto:
                                st.image(c["Foto"], width=130)
                            with col_detail:
                                st.subheader(f"Kandidat #{c['ID']} - {c['Nama Kandidat']}")
                                st.write(c["Visi & Misi"])
                                st.write(f"Jumlah suara: **{c['Suara']}**")

                                if st.button(f"Pilih Kandidat #{c['ID']}", key=f"vote_{c['ID']}"):
                                    st.session_state.confirm_vote_id = c["ID"]

                    if st.session_state.confirm_vote_id is not None:
                        target = next(
                            (item for item in candidates_data if item["ID"] == st.session_state.confirm_vote_id),
                            None
                        )
                        if target:
                            st.warning(f"Konfirmasi pilihan Anda untuk **{target['Nama Kandidat']}**:")
                            render_metamask_tx_button(
                                f"Tandatangani Suara untuk {target['Nama Kandidat']}",
                                "vote",
                                [int(target["ID"])],
                                f"vote_tx_{target['ID']}"
                            )
                            if st.button("Batal"):
                                st.session_state.confirm_vote_id = None
                                st.rerun()

        except Exception as e:
            st.error(f"Gagal memeriksa status pemilih: {e}")

# --- HALAMAN 5: RESULTS & VERIFICATION ---
elif menu == "5. Results & Verification":
    st.title("📈 Hasil Voting & Verifikasi")
    st.markdown("---")

    try:
        election_open = contract.functions.electionOpen().call()

        if election_open:
            st.warning("Pemilihan masih berlangsung. Hasil akhir belum tersedia.")
        else:
            st.success("Pemilihan telah ditutup. Hasil akhir tersedia.")

        if not election_open:
            result_ids, result_names, result_votes = contract.functions.getResults().call()

            if result_ids:
                hasil = []
                for candidate_id, jumlah_suara in zip(result_ids, result_votes):
                    candidate = contract.functions.getCandidate(candidate_id).call()
                    hasil.append({
                        "ID Kandidat": candidate_id,
                        "Nama Kandidat": candidate[1],
                        "Jumlah Suara": jumlah_suara
                    })

                df_hasil = pd.DataFrame(hasil)
                st.subheader("Hasil Akhir Pemilihan")
                st.dataframe(df_hasil, use_container_width=True, hide_index=True)

                fig = px.bar(
                    df_hasil,
                    x="Nama Kandidat",
                    y="Jumlah Suara",
                    color="Nama Kandidat",
                    text_auto=True
                )
                fig.update_layout(
                    paper_bgcolor="#0E1629",
                    plot_bgcolor="#162038",
                    font_color="#FFFFFF"
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Belum ada hasil pemilihan.")

        st.markdown("---")
        st.subheader("Status Pemilih Saat Ini")

        if wallet_valid:
            registered, verified, already_voted = (
                contract.functions.getVoterStatus(
                    Web3.to_checksum_address(user_wallet)
                ).call()
            )
            st.write(f"**Wallet:** `{user_wallet}`")
            st.write(f"**Terdaftar:** {'Ya' if registered else 'Tidak'}")
            st.write(f"**Terverifikasi:** {'Ya' if verified else 'Tidak'}")
            st.write(f"**Sudah Voting:** {'Ya' if already_voted else 'Belum'}")
        else:
            st.info("Hubungkan wallet di Sidebar untuk melihat status.")

        st.markdown("---")
        st.subheader("Riwayat Transaksi Voting")

        if votes_data:
            st.dataframe(pd.DataFrame(votes_data), use_container_width=True, hide_index=True)
        else:
            st.info("Belum ada transaksi voting.")

    except Exception as e:
        st.error(f"Gagal mengambil hasil voting: {e}")

# --- HALAMAN 6: ADMIN PANEL ---
elif menu == "6. Admin Panel":
    st.title("⚙️ Admin Panel HIMAFOR")
    st.markdown("---")

    if not wallet_valid:
        st.warning("Hubungkan wallet admin terlebih dahulu via MetaMask di Sidebar.")
    else:
        try:
            admin_address = contract.functions.admin().call()

            if user_wallet.lower() != admin_address.lower():
                st.error("Akses ditolak! Halaman ini hanya untuk admin.")
            else:
                st.success("Admin berhasil terhubung.")
                election_open = contract.functions.electionOpen().call()

                st.write(f"**Alamat Admin:** `{admin_address}`")
                st.write(f"**Status Pemilihan:** {'🟢 Terbuka' if election_open else '🔴 Tertutup'}")

                st.markdown("---")
                st.subheader("1. Registrasi Pemilih")
                voter_address = st.text_input("Alamat Wallet Pemilih", key="register_voter").strip()

                if voter_address:
                    if not w3.is_address(voter_address):
                        st.error("Alamat wallet tidak valid!")
                    else:
                        checksum_voter = Web3.to_checksum_address(voter_address)
                        reg, ver, vot = contract.functions.getVoterStatus(checksum_voter).call()
                        if reg:
                            st.warning("⚠️ Alamat wallet ini sudah terdaftar sebelumnya!")
                        else:
                            render_metamask_tx_button(
                                f"Daftarkan Pemilih ({checksum_voter[:8]}...)",
                                "registerVoter",
                                [checksum_voter],
                                "reg_voter"
                            )

                st.markdown("---")
                st.subheader("2. Verifikasi Pemilih")
                verify_address = st.text_input("Alamat Wallet untuk Diverifikasi", key="verify_voter").strip()

                if verify_address:
                    if not w3.is_address(verify_address):
                        st.error("Alamat wallet tidak valid!")
                    else:
                        checksum_verify = Web3.to_checksum_address(verify_address)
                        reg, ver, vot = contract.functions.getVoterStatus(checksum_verify).call()
                        if not reg:
                            st.warning("⚠️ Wallet belum terdaftar! Daftarkan terlebih dahulu di bagian Registrasi Pemilih.")
                        elif ver:
                            st.info("ℹ️ Wallet ini sudah terverifikasi sebelumnya.")
                        else:
                            render_metamask_tx_button(
                                f"Verifikasi Pemilih ({checksum_verify[:8]}...)",
                                "verifyVoter",
                                [checksum_verify],
                                "ver_voter"
                            )

                st.markdown("---")
                st.subheader("3. Pengaturan Pemilihan")

                if not election_open:
                    render_metamask_tx_button(
                        "🟢 Buka Pemilihan (openElection)",
                        "openElection",
                        [],
                        "open_election"
                    )
                else:
                    render_metamask_tx_button(
                        "🔴 Tutup Pemilihan (closeElection)",
                        "closeElection",
                        [],
                        "close_election"
                    )

        except Exception as e:
            st.error(f"Terjadi kesalahan: {e}")