/** Kör dinleme sayfası: sesler karışık sırayla "Ses A, B, C…" olarak sunulur; "Göster" ile kimlikler açılır. */
type Row = {provider: string; model: string; voiceId: string; file: string; durationSeconds: number; wordsPerMinute: number; latencyMs: number};

const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]!);

export const renderBlindPage = (text: string, rows: Row[]) => {
  const shuffled = rows
    .map((r) => ({r, k: Math.random()}))
    .sort((a, b) => a.k - b.k)
    .map(({r}) => r);
  const items = shuffled
    .map(
      (r, i) => `<section>
  <h2>Ses ${String.fromCharCode(65 + i)}</h2>
  <audio controls preload="none" src="${esc(r.file)}"></audio>
  <label>Puan (1–5): <input type="number" min="1" max="5"></label>
  <p class="secret">${esc(r.provider)} · ${esc(r.model)} · ${esc(r.voiceId)} · ${r.durationSeconds} sn · ${r.wordsPerMinute} kel/dk · ${r.latencyMs} ms</p>
</section>`,
    )
    .join('\n');
  return `<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TTS Kör Dinleme</title>
<style>
body{font-family:system-ui,sans-serif;max-width:760px;margin:2rem auto;padding:0 16px;background:#0a0c0f;color:#ece8df}
section{border:1px solid #2a313b;border-radius:10px;padding:12px 16px;margin:12px 0}
audio{width:100%} .secret{display:none;color:#c9a24b;font-size:.9rem} body.reveal .secret{display:block}
blockquote{color:#9aa0a6;border-left:3px solid #c9a24b;margin:0;padding-left:12px}
button{background:#c9a24b;border:0;padding:8px 14px;border-radius:6px;font-weight:600;cursor:pointer}
</style></head><body>
<h1>TTS Kör Dinleme</h1>
<p>Ses seviyeleri eşitlendi (−16 LUFS). Önce dinleyip puan verin, sonra kimlikleri gösterin.</p>
<blockquote>${esc(text)}</blockquote>
${items}
<p><button onclick="document.body.classList.toggle('reveal')">Kimlikleri göster / gizle</button></p>
</body></html>
`;
};
