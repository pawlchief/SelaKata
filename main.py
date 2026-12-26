import csv
import io
import json
import re
from pathlib import Path

import joblib
import numpy as np
import tensorflow as tf
import torch
from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel
from transformers import AutoModel, AutoTokenizer

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models" if (BASE_DIR / "models").exists() else BASE_DIR

with open(MODEL_DIR / "meta.json", "r", encoding="utf-8") as f:
    meta = json.load(f)

KAMUS = meta.get("kamus", {})
KAMUS_SALAH = {v.strip().lower(): k.strip().lower() for k, v in KAMUS.items()}

CSV_KAMUS_PATH = BASE_DIR / "kata-baku-tidak-baku.csv"
if CSV_KAMUS_PATH.exists():
    with open(CSV_KAMUS_PATH, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f, delimiter=";")
        next(reader, None)
        for row in reader:
            if len(row) >= 2:
                salah = row[0].strip().lower()
                baku = row[1].strip().lower()
                if salah and baku:
                    KAMUS_SALAH[salah] = baku

TEMPAT = meta.get("tempat", "")
MAX_LEN = meta.get("max_len", 60)

ml_model = joblib.load(MODEL_DIR / "ml_model.joblib")
dl_model = tf.keras.models.load_model(MODEL_DIR / "bilstm.keras")

tokenizer = None
word_index = meta.get("word_index") or meta.get("vocab")
if "tokenizer" in meta and isinstance(meta["tokenizer"], dict):
    tokenizer = tf.keras.preprocessing.text.tokenizer_from_json(
        json.dumps(meta["tokenizer"])
    )

# Load pre-trained IndoBERT (indobenchmark/indobert-base-p1)
BERT_MODEL_NAME = "indobenchmark/indobert-base-p1"
bert_tokenizer = AutoTokenizer.from_pretrained(BERT_MODEL_NAME)
bert_model = AutoModel.from_pretrained(BERT_MODEL_NAME, use_safetensors=True)
bert_model.eval()

app = FastAPI(title="SelaKata API")


def clean(teks: str) -> str:
    return re.sub(r"\s+", " ", (teks or "").strip())


def is_technical_token(word: str) -> bool:
    """Abaikan nama folder, path, URL, dan ekstensi file seperti .xlsx."""
    return bool(re.search(r"[/\\]|^https?://|^\.[a-z0-9]{2,5}$", word, flags=re.I))


def rapikan_spasi_tanda_baca(teks: str) -> str:
    """Rapikan spasi sebelum tanda baca TANPA merusak ekstensi seperti 'format .xlsx'."""
    teks = re.sub(r"\s+\.(?=\s|$)", ".", teks)
    teks = re.sub(r"\s+([,;:?!])", r"\1", teks)
    return teks


def pisah_dike(teks: str) -> str:
    if not TEMPAT:
        return teks
    return re.sub(rf"\b(di|ke)({TEMPAT})\b", r"\1 \2", teks, flags=re.I)


def is_judul(teks: str) -> bool:
    t = clean(teks)
    if not t:
        return True
    if re.fullmatch(r"[\d\s.,/-]+", t):
        return True
    if re.match(r"^\d+(\.\d+)+\s+[A-Z]", t) and len(t.split()) <= 10:
        return True
    if t.endswith(":"):
        return True
    if t.isupper() and len(t.split()) <= 10:
        return True
    if len(t.split()) <= 12 and t[-1] not in ".?!\"”":
        return True
    return False


def cek_aturan(teks: str):
    temuan = []
    tokens = teks.split()
    first_word = tokens[0] if tokens else ""

    if (
        teks
        and teks[0].isalpha()
        and not teks[0].isupper()
        and not is_technical_token(first_word)
    ):
        temuan.append("Huruf awal kalimat harus kapital.")

    if teks and not is_judul(teks) and teks[-1] not in ".?!\"”":
        temuan.append("Kalimat belum diakhiri tanda baca.")
    if re.search(r"\s+\.(?=\s|$)|\s+[,;:?!]", teks):
        temuan.append("Ada spasi sebelum tanda baca.")
    if TEMPAT:
        for m in re.finditer(rf"\b(di|ke)({TEMPAT})\b", teks, re.I):
            temuan.append(f"Penulisan dipisah: '{m[0]}' → '{m[1]} {m[2]}'.")
    for salah, baku in KAMUS_SALAH.items():
        if re.search(rf"\b{re.escape(salah)}\b", teks, re.I):
            # Jangan flag jika kata merupakan bagian dari path/URL/ekstensi
            if not any(is_technical_token(w) and re.search(re.escape(salah), w, re.I) for w in tokens):
                temuan.append(f"Kata tidak baku: '{salah}' → '{baku}'.")
    return temuan


def perbaiki(teks: str) -> str:
    t = clean(teks)
    t = rapikan_spasi_tanda_baca(t)

    # Ganti kata tidak baku per token agar path/URL/ekstensi tidak ikut berubah
    tokens = t.split()
    new_tokens = []
    for w in tokens:
        if is_technical_token(w):
            new_tokens.append(w)
        else:
            updated = w
            for salah, baku in KAMUS_SALAH.items():
                updated = re.sub(rf"\b{re.escape(salah)}\b", baku, updated, flags=re.I)
            new_tokens.append(updated)
    t = " ".join(new_tokens)

    t = pisah_dike(t)
    if t and t[0].isalpha() and not is_technical_token(t.split()[0]):
        t = t[:1].upper() + t[1:]
    if t and not is_judul(t) and t[-1] not in ".?!:;\"”":
        t += "."
    return t


def replace_text_preserve_format(paragraph, new_text: str, highlight_color=None):
    """Ganti teks paragraf tanpa menghapus logo/gambar, lalu beri highlight jika perlu."""
    xml = paragraph._p.xml
    if "<w:drawing" in xml or "<w:pict" in xml or not paragraph.text.strip():
        return

    if paragraph.runs:
        paragraph.runs[0].text = new_text
        if highlight_color is not None:
            paragraph.runs[0].font.highlight_color = highlight_color
        for r in paragraph.runs[1:]:
            r.text = ""
    else:
        r = paragraph.add_run(new_text)
        if highlight_color is not None:
            r.font.highlight_color = highlight_color


def highlight_only(paragraph, highlight_color):
    """Beri highlight ke teks paragraf yang sudah ada tanpa mengubah isinya."""
    xml = paragraph._p.xml
    if "<w:drawing" in xml or "<w:pict" in xml or not paragraph.text.strip():
        return
    for r in paragraph.runs:
        if r.text.strip():
            r.font.highlight_color = highlight_color


def get_indobert_info(teks: str):
    inputs = bert_tokenizer(
        teks,
        return_tensors="pt",
        truncation=True,
        max_length=128,
    )
    with torch.no_grad():
        outputs = bert_model(**inputs)
    tokens = bert_tokenizer.convert_ids_to_tokens(inputs["input_ids"][0])
    return {
        "model": BERT_MODEL_NAME,
        "token_count": len(tokens),
        "tokens_preview": tokens[:15],
        "embedding_dim": int(outputs.last_hidden_state.shape[-1]),
    }


def predict_scores(kalimat_list):
    if not kalimat_list:
        return np.array([]), np.array([])
    p_ml = ml_model.predict_proba(kalimat_list)[:, 1]

    if tokenizer is not None:
        seq = tokenizer.texts_to_sequences(kalimat_list)
        pad = tf.keras.preprocessing.sequence.pad_sequences(
            seq, maxlen=MAX_LEN, padding="post"
        )
        p_dl = dl_model.predict(pad, verbose=0).ravel()
    elif isinstance(word_index, dict):
        seq = [
            [word_index.get(w, 0) for w in k.lower().split()]
            for k in kalimat_list
        ]
        pad = tf.keras.preprocessing.sequence.pad_sequences(
            seq, maxlen=MAX_LEN, padding="post"
        )
        p_dl = dl_model.predict(pad, verbose=0).ravel()
    else:
        p_dl = dl_model.predict(np.array(kalimat_list, dtype=object), verbose=0).ravel()

    return p_ml, p_dl


def split_baris(text: str):
    return [clean(line) for line in (text or "").splitlines() if clean(line)]


class CheckRequest(BaseModel):
    text: str


class SingleCheckRequest(BaseModel):
    sentence: str


@app.get("/")
def home():
    return FileResponse(BASE_DIR / "landing.html")


@app.get("/app")
def dashboard():
    return FileResponse(BASE_DIR / "index.html")


@app.get("/logo.png")
def get_logo():
    return FileResponse(BASE_DIR / "logo.png")


@app.get("/mascot.png")
def get_bear():
    return FileResponse(BASE_DIR / "mascot.png")


@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    content = await file.read()
    filename = file.filename or "dokumen"
    if filename.lower().endswith(".docx"):
        doc = Document(io.BytesIO(content))
        lines = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        text = "\n".join(lines)
    else:
        text = content.decode("utf-8", errors="ignore")
    return {"filename": filename, "text": text}


@app.post("/api/check")
def check_document(req: CheckRequest):
    baris_list = split_baris(req.text)
    if not baris_list:
        return {
            "n_kalimat": 0, "n_perlu": 0, "n_curiga": 0, "persentase": 0,
            "decision": "PENDEK", "calls": [], "rows": [],
            "temuan": [], "curiga": [], "versi_rapi": ""
        }

    p_ml_all, p_dl_all = predict_scores(baris_list)
    rows, temuan, curiga, rapi_lines = [], [], [], []
    n_kalimat = 0

    for idx, kalimat in enumerate(baris_list, start=1):
        skor = float((p_ml_all[idx - 1] + p_dl_all[idx - 1]) / 2.0)
        masalah = cek_aturan(kalimat)
        judul_flag = is_judul(kalimat)

        if not judul_flag:
            n_kalimat += 1

        if masalah:
            status = "PERLU_DIPERBAIKI"
            saran = perbaiki(kalimat)
            temuan.append({
                "no": idx,
                "kalimat": kalimat,
                "masalah": masalah,
                "saran": saran,
                "skor": 1.0,
            })
            rapi_lines.append(saran)
        elif not judul_flag and skor >= 0.5:
            status = "CURIGA"
            curiga.append({
                "no": idx,
                "kalimat": kalimat,
                "skor": round(skor, 4),
            })
            rapi_lines.append(kalimat)
        elif judul_flag:
            status = "JUDUL"
            rapi_lines.append(kalimat)
        else:
            status = "OK"
            rapi_lines.append(kalimat)

        rows.append({"no": idx, "kalimat": kalimat, "status": status})

    n_perlu = len(temuan)
    n_curiga = len(curiga)
    persentase = round((n_perlu / n_kalimat) * 100) if n_kalimat > 0 else 0

    calls = []
    if n_perlu == 0 and n_curiga == 0:
        decision = "BERSIH"
        calls.append({"type": "ok", "text": "Semua baris terlihat rapi dan sesuai aturan dasar."})
    elif n_perlu > 0:
        decision = "TOOLS"
        calls.append({"type": "warn", "text": f"Ditemukan <b>{n_perlu} baris</b> yang perlu diperbaiki otomatis."})
        if n_curiga > 0:
            calls.append({"type": "warn", "text": f"Ada <b>{n_curiga} baris</b> yang perlu dicek manual oleh penulis."})
        calls.append({"type": "ok", "text": "Klik <b>Terapkan Semua</b> untuk merapikan teks otomatis."})
    else:
        decision = "ESKALASI"
        calls.append({"type": "warn", "text": f"Tidak ada salah aturan baku, tapi <b>{n_curiga} baris</b> perlu dicek manual."})
        calls.append({"type": "ok", "text": "Siap mengekspor hasil rapi ke format <b>.docx</b>."})

    return {
        "n_kalimat": n_kalimat,
        "n_perlu": n_perlu,
        "n_curiga": n_curiga,
        "persentase": persentase,
        "decision": decision,
        "calls": calls,
        "rows": rows,
        "temuan": temuan,
        "curiga": curiga,
        "versi_rapi": "\n".join(rapi_lines),
    }


@app.post("/api/check-one")
def check_one(req: SingleCheckRequest):
    s = clean(req.sentence)
    if not s:
        return {"status": "KOSONG", "temuan": [], "saran": "", "p_ml": 0.0, "p_dl": 0.0, "indobert": None}
    p_ml, p_dl = predict_scores([s])
    temuan = cek_aturan(s)
    saran = perbaiki(s)
    skor = float((p_ml[0] + p_dl[0]) / 2.0)
    status = "PERLU_DIPERBAIKI" if temuan else ("CURIGA" if skor >= 0.5 else "OK")
    return {
        "status": status,
        "temuan": temuan,
        "saran": saran,
        "p_ml": float(p_ml[0]),
        "p_dl": float(p_dl[0]),
        "indobert": get_indobert_info(s),
    }


@app.post("/api/export-docx")
async def export_docx(
    file: UploadFile = File(...),
    replacements: str = Form("{}"),
    suspects: str = Form("[]"),
):
    content = await file.read()
    doc = Document(io.BytesIO(content))
    rep_map: dict = json.loads(replacements)
    suspect_set: set = set(json.loads(suspects))

    def process_paragraph(p):
        txt = clean(p.text)
        if txt in rep_map and rep_map[txt] != txt:
            replace_text_preserve_format(p, rep_map[txt], WD_COLOR_INDEX.BRIGHT_GREEN)
        elif txt in suspect_set:
            highlight_only(p, WD_COLOR_INDEX.YELLOW)

    # 1. Paragraf utama
    for p in doc.paragraphs:
        process_paragraph(p)

    # 2. Paragraf di dalam tabel
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    process_paragraph(p)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": 'attachment; filename="selakata_hasil_rapi.docx"'},
    )