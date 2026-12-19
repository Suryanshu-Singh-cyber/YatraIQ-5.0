"use client";

// Genuine in-browser OCR fallback using the maintained tesseract.js library.
// Used only when the server-side Tesseract binary is unavailable (for example on
// hosted runtimes). Extracted text is always sent through /api/ocr/parse-text and
// the passenger must review and confirm before the journey is updated.

const TESSERACT_JS_URL = "https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js";

let loader: Promise<any> | null = null;

function loadTesseract(): Promise<any> {
  if (typeof window === "undefined") return Promise.reject(new Error("Browser OCR needs a browser."));
  const w = window as any;
  if (w.Tesseract) return Promise.resolve(w.Tesseract);
  if (!loader) {
    loader = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = TESSERACT_JS_URL;
      script.async = true;
      script.onload = () => (w.Tesseract ? resolve(w.Tesseract) : reject(new Error("OCR library failed to load.")));
      script.onerror = () => reject(new Error("Could not load the in-browser OCR library. Check your connection."));
      document.head.appendChild(script);
    });
  }
  return loader;
}

export async function browserOcr(file: File, onProgress?: (pct: number) => void): Promise<string> {
  const Tesseract = await loadTesseract();
  let worker: any = null;
  try {
    try {
      worker = await Tesseract.createWorker("eng+hin", 1, {
        logger: (m: any) => {
          if (m?.status === "recognizing text" && onProgress) onProgress(Math.round((m.progress || 0) * 100));
        },
      });
    } catch {
      worker = await Tesseract.createWorker("eng", 1, {
        logger: (m: any) => {
          if (m?.status === "recognizing text" && onProgress) onProgress(Math.round((m.progress || 0) * 100));
        },
      });
    }
    const { data } = await worker.recognize(file);
    return String(data?.text || "").trim();
  } finally {
    if (worker) {
      try { await worker.terminate(); } catch { /* ignore */ }
    }
  }
}
