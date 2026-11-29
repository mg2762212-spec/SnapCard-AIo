import os
import json
import tempfile
import requests
import fitz
import pytesseract
from PIL import Image
from flask import Flask, request, render_template_string, flash, redirect, url_for

app = Flask(__name__)
app.secret_key = "snapcard-local-key"

MODEL = "gemma4:e2b"
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MAX_PAGES = 80
CHUNK_CHARS = 2800
MAX_SOURCE_CHARS = 24000

TESSERACT_EXE = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(TESSERACT_EXE):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_EXE

HTML = r"""
<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SnapCard AI — PDF to Flashcards</title>
<style>
:root{--bg:#0b1020;--text:#edf2ff;--muted:#9aa8c7;--mint:#55d6be;--line:#263452}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 15% 0%,#202451 0,transparent 38%),var(--bg);color:var(--text);font:15px/1.55 "Segoe UI",Arial,sans-serif}
.wrap{max-width:1050px;margin:auto;padding:30px 20px 60px}.top{display:flex;justify-content:space-between;align-items:center;margin-bottom:48px}.logo{font-size:21px;font-weight:800}.logo span{color:var(--mint)}.pill{border:1px solid var(--line);border-radius:30px;padding:6px 12px;color:var(--muted);font-size:12px}
.hero{text-align:center;max-width:720px;margin:auto}.eyebrow{color:var(--mint);font-size:11px;font-weight:800;letter-spacing:2px;text-transform:uppercase}h1{font-size:clamp(34px,6vw,55px);line-height:1.08;letter-spacing:-2px;margin:12px 0}.grad{background:linear-gradient(90deg,#a99dff,#58e0c4);color:transparent;background-clip:text}.sub{color:var(--muted);font-size:16px}
.panel{max-width:760px;margin:30px auto;background:#121a2eee;border:1px solid var(--line);border-radius:22px;padding:25px}.drop{display:block;border:1.5px dashed #59658a;border-radius:16px;padding:34px 18px;text-align:center;background:#151e34;cursor:pointer}.drop:hover{border-color:#8b7cff}.drop strong{display:block;font-size:17px;margin:9px}.drop small,.hint{color:var(--muted)}input[type=file]{display:none}.file-name{color:var(--mint);font-size:13px;margin-top:12px;min-height:20px}
button{border:0;border-radius:12px;background:linear-gradient(100deg,#8b7cff,#6b8cff);color:white;padding:13px 20px;font-weight:750;cursor:pointer}.submit{width:100%;margin-top:18px}.submit:disabled{opacity:.6}.hint{text-align:center;font-size:12px;margin-top:12px}.alert{max-width:760px;margin:16px auto;padding:12px 15px;border-radius:12px;background:#3a2530;border:1px solid #784253;color:#ffdce5;overflow-wrap:anywhere}
.results{max-width:900px;margin:40px auto}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(245px,1fr));gap:15px;margin-top:20px}.card{height:220px;perspective:1000px;cursor:pointer}.inner{height:100%;position:relative;transform-style:preserve-3d;transition:transform .55s}.card.flipped .inner{transform:rotateY(180deg)}.face{position:absolute;inset:0;backface-visibility:hidden;border:1px solid var(--line);border-radius:17px;background:linear-gradient(145deg,#192541,#121a2e);padding:20px;display:flex;flex-direction:column;justify-content:space-between}.back{transform:rotateY(180deg);background:linear-gradient(145deg,#1c3440,#142432)}.tag{font-size:10px;color:var(--mint);text-transform:uppercase;letter-spacing:1.5px;font-weight:800}.cardtext{font-size:17px;font-weight:650;overflow:auto}.tap{font-size:11px;color:var(--muted)}footer{text-align:center;color:#7885a4;font-size:12px;margin-top:50px}
</style></head><body><div class="wrap">
<header class="top"><div class="logo">✦ SnapCard<span> AI</span></div><div class="pill">LOCAL AI · PRIVATE BY DESIGN</div></header>
<section class="hero"><div class="eyebrow">Study smarter, not longer</div><h1>Turn your PDFs into<br><span class="grad">revision flashcards.</span></h1><p class="sub">Upload a chapter. Let AI find the important ideas. Revise with interactive cards.</p></section>
{% with messages=get_flashed_messages() %}{% if messages %}{% for m in messages %}<div class="alert">{{m}}</div>{% endfor %}{% endif %}{% endwith %}
<section class="panel"><form action="/generate" method="post" enctype="multipart/form-data" id="form">
<label class="drop" for="pdf"><div style="font-size:34px">📄</div><strong>Drop your PDF here or browse files</strong><small>Normal PDFs and scanned PDFs · Up to 80 pages</small><div class="file-name" id="fileName">No file selected</div></label>
<input id="pdf" name="pdf" type="file" accept=".pdf,application/pdf" required>
<button class="submit" id="submit" type="submit">Generate my flashcards →</button><div class="hint">Long PDFs are processed in smaller sections to fit your local AI model.</div></form></section>
{% if cards %}<section class="results"><div class="eyebrow">Your revision deck</div><h2>{{title}}</h2><p class="hint">{{cards|length}} flashcards · Click a card to reveal its answer</p><div class="grid">
{% for c in cards %}<div class="card" tabindex="0" onclick="this.classList.toggle('flipped')" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();this.classList.toggle('flipped')}"><div class="inner"><div class="face"><div class="tag">Question {{loop.index}}</div><div class="cardtext">{{c.question}}</div><div class="tap">Click to reveal answer ↻</div></div><div class="face back"><div class="tag">Answer</div><div class="cardtext">{{c.answer}}</div><div class="tap">Click to see question ↻</div></div></div></div>{% endfor %}</div></section>{% endif %}
<footer>SnapCard AI · Powered by Ollama · Built for focused revision</footer></div>
<script>
const f=document.getElementById('pdf'),n=document.getElementById('fileName'),form=document.getElementById('form'),b=document.getElementById('submit');
f.addEventListener('change',()=>n.textContent=f.files.length?f.files[0].name:'No file selected');
form.addEventListener('submit',()=>{b.disabled=true;b.textContent='Reading PDF and creating cards… Please wait'});
</script></body></html>
"""

def extract_pdf_text(pdf_path):
    doc = fitz.open(pdf_path)
    if len(doc) > MAX_PAGES:
        raise ValueError(f"This PDF has {len(doc)} pages. Please use a PDF with {MAX_PAGES} pages or fewer.")
    pages = []
    for page_no, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        if len(text) < 35:
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            try:
                text = pytesseract.image_to_string(image)
            except Exception as exc:
                raise RuntimeError("Scanned PDF OCR failed. Install Tesseract OCR from https://github.com/UB-Mannheim/tesseract/wiki") from exc
        if text:
            pages.append(f"Page {page_no}: {text}")
    doc.close()
    return "\n\n".join(pages).strip()

def split_into_chunks(text, limit=CHUNK_CHARS):
    # Prefer splitting at paragraph or sentence boundaries.
    chunks, current = [], ""
    paragraphs = text.splitlines()
    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        while len(paragraph) > limit:
            if current:
                chunks.append(current)
                current = ""
            chunks.append(paragraph[:limit])
            paragraph = paragraph[limit:]
        if len(current) + len(paragraph) + 1 > limit:
            if current:
                chunks.append(current)
            current = paragraph
        else:
            current = (current + "\n" + paragraph).strip()
    if current:
        chunks.append(current)
    return chunks

def parse_json_response(raw):
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
        if raw.endswith("```"):
            raw = raw[:-3]
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("The AI response was not valid JSON.")
    return json.loads(raw[start:end + 1])

def generate_cards(full_text):
    full_text = full_text[:MAX_SOURCE_CHARS]
    chunks = split_into_chunks(full_text)
    all_cards = []
    topic_title = "Your revision deck"

    for index, chunk in enumerate(chunks, start=1):
        prompt = f"""Create 3 concise study revision flashcards from this textbook section.
Focus on important concepts, definitions, steps, causes, effects or examples.
These are revision cards, not multiple-choice questions. Use ONLY the section.
Return ONLY valid JSON, no markdown:
{{"title":"short topic title","cards":[{{"question":"one clear question","answer":"concise answer"}}]}}
SECTION {index} OF {len(chunks)}:
{chunk}
"""
        try:
            response = requests.post(
                OLLAMA_URL,
                json={
                    "model": MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                    "options": {"num_ctx": 4096, "temperature": 0.2}
                },
                timeout=600
            )
        except requests.exceptions.ConnectionError as exc:
            raise RuntimeError("Cannot connect to Ollama. Make sure Ollama is running.") from exc
        except requests.exceptions.Timeout as exc:
            raise RuntimeError("Ollama took too long to respond. Try again with a shorter PDF.") from exc

        if response.status_code != 200:
            raise RuntimeError(f"Ollama returned HTTP {response.status_code}: {response.text[:1000]}")

        try:
            data = parse_json_response(response.json().get("response", ""))
        except Exception as exc:
            raise RuntimeError(f"Could not read flashcards from section {index}. Details: {exc}") from exc

        if index == 1:
            topic_title = str(data.get("title", topic_title))
        for item in data.get("cards", []):
            q = str(item.get("question", "")).strip()
            a = str(item.get("answer", "")).strip()
            if q and a:
                all_cards.append({"question": q, "answer": a})

    if not all_cards:
        raise RuntimeError("The AI did not create any flashcards. Try another PDF.")
    return topic_title, all_cards

@app.route("/", methods=["GET"])
def home():
    return render_template_string(HTML, cards=None, title="")

@app.route("/generate", methods=["POST"])
def generate():
    uploaded = request.files.get("pdf")
    if uploaded is None or not uploaded.filename:
        flash("Please select a PDF file.")
        return redirect(url_for("home"))
    if not uploaded.filename.lower().endswith(".pdf"):
        flash("Please upload a PDF file.")
        return redirect(url_for("home"))

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp:
            uploaded.save(temp.name)
            temp_path = temp.name
        text = extract_pdf_text(temp_path)
        if len(text) < 80:
            raise ValueError("Not enough readable text was found. Check that the PDF pages are clear.")
        title, cards = generate_cards(text)
        return render_template_string(HTML, cards=cards, title=title)
    except Exception as exc:
        flash(str(exc))
        return redirect(url_for("home"))
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)

if __name__ == "__main__":
    print("SnapCard AI is starting at http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False)
