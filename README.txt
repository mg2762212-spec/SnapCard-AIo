SNAPCARD AI - CONTEXT-LIMIT FIX

1. Stop the currently running SnapCard AI server by clicking its CMD window and pressing Ctrl+C.
2. Extract this ZIP into a NEW folder.
3. Keep Ollama running. This version uses gemma4:e2b.
4. Double-click run.bat.
5. Open http://127.0.0.1:5000

This version splits extracted PDF text into small sections and generates cards section by section,
instead of sending the whole PDF to the model at once. It also requests a 4096-token context.
For scanned PDFs, install Tesseract OCR:
https://github.com/UB-Mannheim/tesseract/wiki
