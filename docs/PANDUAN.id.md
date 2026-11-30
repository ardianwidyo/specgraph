# Panduan Melanjutkan SpecGraph (Bahasa Indonesia)

Deadline Devpost: **Jumat 11 Des 2026 18:00 PST = Sabtu 12 Des 2026 09:00 WIB**.
Target aman: submit **Kamis 10 Des malam WIB**.

## 1. Setup lokal (VS Code atau Antigravity)

```bash
cd specgraph
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e '.[dev,viz]'
pytest                             # harus 9 passed
cd examples/todo-api && specgraph ingest && specgraph gaps && cd ../..
```

Opsional, untuk MCP dan skill Relate:

```bash
curl -sSfL https://relatedb.ai/install.sh | bash      # Windows: irm https://relatedb.ai/install.ps1 | iex
relate skill install --agent antigravity                # atau claude-code
```

## 2. Inisialisasi git & GitHub (wajib untuk lomba)

```bash
git init && git add -A && git commit -m "T001: project skeleton (FR-001)"
gh repo create specgraph --public --source=. --push
gh repo edit --add-topic relate --add-topic relate-neo4j-hackathon
```

Topic `relate` **wajib** ada sampai pengumuman pemenang (Rules Section 3).

## 3. Cara kerja dengan agent

Di Antigravity atau VS Code (Claude Code/Copilot), cukup minta:

> "Baca AGENTS.md, lalu kerjakan task berikutnya dari `specgraph next`."

AGENTS.md sudah berisi alur kerjanya: ingest, lalu next, claim, impact, implement, tick task, trace, lalu commit.
Kalau mau memakai Spec Kit CLI secara penuh (`/speckit.specify`, `/speckit.plan`, dll.), jalankan
`specify init --here` lalu pilih agent kamu (cek opsinya di `specify init --help`). Commit dulu sebelum
menjalankannya, lalu cek `git diff` setelahnya untuk memastikan `specs/` dan `.specify/memory/constitution.md`
tidak tertimpa template.

## 4. Rencana 11 hari (urut berdasarkan dampak ke skor)

| Tanggal | Task | Kenapa penting |
|---|---|---|
| 30 Nov – 1 Des | T014 CI, T013 test git, T019 test concurrency | Functionality 25 + Reproducibility 15 |
| 2 – 4 Des | **T025–T026 explorer WASM di GitHub Pages** | Juri cukup klik link, tanpa install. Ini dampak terbesar ke skor "Relate 30" |
| 5 – 6 Des | T016 GitHub Action komentar PR | Kegunaan nyata, demo kuat |
| 7 Des | T022 verifikasi MCP + docs/mcp.md | Memperlihatkan fitur MCP Relate |
| 8 Des | T023 rekam sesi agent (next, claim, impact, trace) | Bahan video |
| 9 Des | T028 README: screenshot, GIF, diagram | Dokumentasi 15 |
| 10 Des | T029 video ≤ 2 menit, isi form Devpost | Submit |
| (kalau sempat) | T017 tree-sitter TS/JS, T020 claim expiry, T027 suggest-links | Kreativitas |

Untuk WASM (T025), mulai dari dokumentasi WebAssembly di relatedb.ai/docs. Kalau ternyata terlalu
sulit, fallback-nya `specgraph viz --out web/index.html`, lalu deploy HTML statis itu ke GitHub Pages.
Cara ini tetap memberi juri link demo.

## 5. Hal yang perlu dijaga

- Jangan pakai kode, SQL, atau data dari klien. Rules Section 8 melarang memakai informasi rahasia employer.
- Fitur inti jangan bergantung pada API key. Juri memakai key mereka sendiri (Rules Section 4).
- Sebutkan penggunaan AI tools di submission. Bagian "Hackathon disclosure" di README sudah ada, tinggal disesuaikan.
- Video maksimal 2 menit, bisa diakses tanpa login, dan musiknya harus berlisensi.
## 6. Perintah yang sering dipakai

```bash
specgraph ingest . --exclude examples     # SpecGraph melacak dirinya sendiri
specgraph status
specgraph next
specgraph impact src/specgraph/queries.py
specgraph viz --out specgraph.html        # buka di browser
```
