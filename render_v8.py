from pathlib import Path
import render_v7
import render_jury
p=Path('index.html');s=p.read_text().replace('v0.7 · TESTNET DEMO','v0.8 · TESTNET DEMO',1).replace('<section id="portfolio">','<section><h2>Independent AI council</h2><p>Replay two locally executed independent LLM advisers across captured and synthetic scenarios. The safety gate, not the models, governs the disposition. No signing or transfer.</p><p><a href="/jury">Open interactive jury demo</a></p></section><section id="portfolio">',1);p.write_text(s)
