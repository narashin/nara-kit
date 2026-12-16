// Neutral themes for nara-presentation. Each theme = tokens, one shell, and CSS scoped with .T.
// Every theme here passed the 10-slide test deck in HTML and PPTX. Company themes never live in this file:
// build.mjs loads them at run time from a folder outside the skill (--themes-dir).
// shell page|split|toc|head; narrow: steps/cards/plan become rows; chart 'H': horizontal bars;
// hot: the latest actual bar takes the accent; pre: decoration HTML without text; frame tabs|footer; noPg: no page number.
export const THEMES = {
  swiss: { name: "스위스 그리드", tone: 'light', fit: "의사결정, 실적 보고", credit: "frontend-slides · Swiss Modern", shell: 'split', narrow: true, css: `
.T{--bg:#fff;--ink:#111;--dim:#555;--bar:#111;--accent:#e30613;--on-accent:#fff;--line:#111;--ts:56px;--th-bg:#111;--th-ink:#fff}
.T .side{padding-right:56px}.T .vr{display:block;position:absolute;right:0;top:0;bottom:0;width:2px;background:#111}
.T .deco{display:block;width:56px;height:56px;background:#e30613;margin-bottom:48px}
.T table{font-size:23px}.T th,.T td{padding:28px 14px}
.T .cover{padding-left:192px}.T .cover .deco{position:absolute;left:96px;top:96px}` },
  white: { name: "화이트 리포트", tone: 'light', fit: "업무 보고, 공유 문서", credit: "직접 추가", shell: 'page', css: `
.T{--bg:#fff;--ink:#171717;--dim:#6b6b6b;--line:#cfcfcf;--bar:#5b6470;--accent:#1f5fbf;--on-accent:#fff;--card:#f4f5f7;--ch:540px;--cp:32px 36px;--th-bg:#eef0f3;--th-ink:#171717;--gap:72px}
.T .rule{display:block;height:1px;background:#d9d9d9;margin-top:28px}
.T .crule{display:block;height:1px;background:#d9d9d9;margin-top:72px}.T .cm{margin-top:32px}` },
  paper: { name: "페이퍼 앤 잉크", tone: 'light', fit: "경험 공유, 회고", credit: "frontend-slides · Paper & Ink", shell: 'page', chart: 'H', css: `
.T{--bg:#faf2df;--ink:#392c24;--dim:#6d5a4c;--bar:#84624e;--accent:#9a3b24;--on-accent:#faf2df;--line:#cdb99b;--title:'Noto Serif KR',serif;--th-bg:#392c24;--th-ink:#faf2df}
.T .rule{display:block;height:2px;background:#392c24;margin-top:28px}
.T .frule{display:block;height:1px;background:#cdb99b;margin-top:24px}.T .frule+.note{margin-top:20px}
.T .crule{display:block;width:160px;height:2px;background:#392c24;margin-top:56px}.T .cm{margin-top:40px}` },
  signal: { name: "다크 시그널", tone: 'dark', fit: "성과 발표, 키노트", credit: "frontend-slides · Bold Signal", shell: 'split', narrow: true, css: `
.T{--bg:#172135;--ink:#f3f6ff;--dim:#b9c4dc;--line:#4a5878;--bar:#9bb3ce;--accent:#adf99e;--on-accent:#172135;--cols:1fr 1.7fr;--ts:54px;--th-bg:#adf99e;--th-ink:#172135}
.T .side{background:#adf99e;color:#172135}.T table{font-size:24px}.T th,.T td{padding:28px 14px}
.T.k-cover{--bg:#adf99e;--ink:#172135;--dim:#24452b}` },
  note: { name: "노트북 탭", tone: 'light', fit: "교육, 워크숍", credit: "frontend-slides · Notebook Tabs", shell: 'page', noPg: true, frame: 'tabs', tabColors: ['#98d4bb', '#c7b8ea', '#f4b8c5', '#a8d8ea', '#ffe6a7'], css: `
.T{--bg:#2d2a26;--ink:#1a1a1a;--dim:#5c5a55;--line:#1a1a1a;--bar:#5a7d6e;--accent:#5a7d6e;--on-accent:#fff;--card:#ece8de;--cp:28px 32px;--ch:440px;--pad:64px 72px;--ts:54px;--th-bg:#5a7d6e;--th-ink:#fff}
.T .sheet{position:absolute;left:72px;top:54px;right:120px;bottom:54px;background:#f8f6f1;border-radius:8px}
.T .tabs{position:absolute;right:36px;top:120px;display:flex;flex-direction:column;gap:14px}
.T .tabs span{width:84px;height:132px;border-radius:10px;font-size:22px;display:flex;align-items:center;justify-content:center;text-align:center;line-height:1.3;color:#1a1a1a}
.T .tabs span.on{font-weight:700}.T table{font-size:26px}.T th,.T td{padding:26px 16px}` },
  pastel: { name: "스플릿 파스텔", tone: 'light', fit: "정책 변경, 개선안", credit: "frontend-slides · Split Pastel", shell: 'split', narrow: true, css: `
.T{--bg:#e4dff0;--ink:#1f1b2d;--dim:#514a66;--line:#1f1b2d;--bar:#7c6aad;--accent:#5b4a8f;--on-accent:#fff;--br:12px;--cols:1fr 1.7fr;--ts:54px;--th-bg:#5b4a8f;--th-ink:#fff}
.T .side{background:#f5e6dc;justify-content:center}.T table{font-size:24px}.T th,.T td{padding:28px 14px}
.T.k-cover{--bg:#f5e6dc}` },
  term: { name: "터미널 그린", tone: 'dark', fit: "개발 도구 데모", credit: "frontend-slides · Terminal Green", shell: 'page', chart: 'H', pre: '<div class="dots"><i></i><i></i><i></i></div>', css: `
.T{--bg:#0d1117;--ink:#d6e2d9;--dim:#8fa396;--line:#30363d;--bar:#39d353;--accent:#39d353;--on-accent:#0d1117;--card:#161b22;--cp:28px 28px;--ch:540px;--body:'Nanum Gothic Coding',monospace;--ts:52px;--th-bg:#161b22;--th-ink:#39d353}
.T h1,.T .ct{color:#39d353}.T .dots{display:flex;gap:14px;margin-bottom:36px}.T .dots i{width:22px;height:22px;border-radius:50%;background:#30363d}
.T .hchart .b{height:36px}.T .ct{font-size:80px}.T .nm{font-size:30px}.T .ds{font-size:25px}.T table{font-size:26px}.T th,.T td{padding:28px 14px}` },
  sol: { name: "솔라라이즈드 라이트", tone: 'light', fit: "긴 기술 해설, 코드 읽기", credit: "reveal.js · Solarized", shell: 'page', css: `
.T{--bg:#fdf6e3;--ink:#586e75;--dim:#839496;--line:#93a1a1;--bar:#268bd2;--accent:#268bd2;--on-accent:#fdf6e3;--card:#eee8d5;--cp:32px 36px;--ch:540px;--th-bg:#eee8d5;--th-ink:#073642}
.T h1,.T .ct,.T .nm,.T .pn,.T .ch{color:#073642}` },
  gaia: { name: "가이아 브리핑", tone: 'light', fit: "절차 설명, 기술 브리핑", credit: "Marp · Gaia", shell: 'page', chart: 'H', css: `
.T{--bg:#fff8e1;--ink:#455a64;--dim:#607d8b;--line:#b0bec5;--bar:#0288d1;--accent:#0288d1;--on-accent:#fff;--ts:68px;--th-bg:#455a64;--th-ink:#fff8e1}
.T .hchart .b{height:48px}.T .ct{font-size:104px}` },
  center: { name: "센터 스테이지", tone: 'light', fit: "비전 발표, 장 전환", credit: "Marp · Uncover", shell: 'page', css: `
.T{--bg:#fdfcff;--ink:#202228;--dim:#6a6d78;--line:#c9cad2;--bar:#202228;--accent:#202228;--on-accent:#fdfcff;--card:#f1f0f5;--cp:32px 32px;--ch:500px;--ts:68px;--pad:96px 160px;--gap:64px;--th-bg:#202228;--th-ink:#fdfcff}
.T h1{font-weight:400;text-align:center}.T .cover{align-items:center;text-align:center}.T .ct{font-weight:400}
.T .nm{font-size:32px}.T .ds{font-size:26px}` },
  toc: { name: "목차 동행", tone: 'light', fit: "긴 강의, 기술 세미나", credit: "Touying · Dewdrop", shell: 'toc', css: `
.T{--bg:#fff;--ink:#16212b;--dim:#5b6873;--line:#c5ccd3;--bar:#0c6291;--accent:#0c6291;--on-accent:#fff;--card:#eef2f5;--ch:540px;--cp:28px 28px;--ts:54px;--pad:80px;--th-bg:#0c6291;--th-ink:#fff;--br:50%}
.T .wrap{height:100%;display:grid;grid-template-columns:340px 1fr}
.T nav{background:#eef2f5;padding:96px 40px;display:flex;flex-direction:column;gap:22px;font-size:24px;color:#6b7783}
.T nav div{display:flex;gap:14px;align-items:center}.T nav i{flex:none;width:14px;height:14px;border-radius:50%;background:#c5ccd3}
.T nav .on{color:#0c6291;font-weight:700}.T nav .on i{background:#0c6291}
.T .vchart .b,.T .hchart .b{border-radius:0}.T table{font-size:25px}.T th,.T td{padding:28px 16px}.T .nm{font-size:32px}.T .ds{font-size:25px}
.T .cover{padding-left:160px}.T .cover .deco{display:block;position:absolute;left:0;top:0;bottom:0;width:64px;background:#0c6291}` },
  metro: { name: "진행 막대", tone: 'light', fit: "기술 발표, 순서가 긴 보고", credit: "Touying · Metropolis", shell: 'head', css: `
.T{--bg:#fafafa;--ink:#23373b;--dim:#5a6b6e;--line:#23373b;--bar:#23373b;--accent:#eb811b;--on-accent:#fff;--card:#eceeee;--cp:32px 36px;--ch:480px;--ts:48px;--pad:56px 96px 72px;--th-bg:#23373b;--th-ink:#fafafa;display:flex;flex-direction:column}
.T .head{background:#23373b;color:#fafafa;padding:36px 96px}.T .prog{height:8px;background:#d9dedf}.T .prog i{display:block;height:100%;background:#eb811b}
.T .pad{height:auto;flex:1;min-height:0}.T .body{margin-top:0}.T .cover{--pad:96px}
.T .cover .deco{display:block;width:240px;height:8px;background:#eb811b;margin-bottom:48px}` },
  spec: { name: "웜 스펙트럼", tone: 'light', fit: "데이터 보고, 시장 분석", credit: "SenseNova · 완성형 조합 1", shell: 'page', pre: `<div class="strip">${['#d8402e', '#e2742c', '#efbe2e', '#3c9a52', '#4da0c6', '#2c44a0', '#7a3c90'].map((c) => `<i style="background:${c}"></i>`).join('')}</div>`, css: `
.T{--bg:#e9e4d6;--ink:#14130f;--dim:#6a6557;--line:#14130f;--bar:#2c44a0;--accent:#2c44a0;--on-accent:#e9e4d6;--title:'Noto Serif KR',serif;--th-bg:#14130f;--th-ink:#e9e4d6}
.T .strip{display:flex;height:14px;margin-bottom:48px}.T .strip i{flex:1}
.T .frule{display:block;height:1px;background:#c4bfae;margin-top:24px}.T .frule+.note{margin-top:20px}` },
  lime: { name: "콜드 화이트 라임", tone: 'light', fit: "조사 보고, 경쟁 분석", credit: "SenseNova · 완성형 조합 2", shell: 'split', narrow: true, css: `
.T{--bg:#fff;--ink:#12160c;--dim:#5d6554;--line:#12160c;--bar:#86d62b;--accent:#3f7a00;--on-accent:#fff;--title:'Noto Serif KR',serif;--cols:1fr 1.7fr;--ts:54px;--th-bg:#12160c;--th-ink:#e9fbc6}
.T .side{background:#e9fbc6;justify-content:flex-end}.T .deco{display:block;width:36px;height:36px;border-radius:50%;background:#86d62b;margin-bottom:auto}
.T table{font-size:24px}.T th,.T td{padding:28px 14px}
.T.k-cover{--bg:#e9fbc6}.T .cover .deco{margin-bottom:48px}` },
  growth: { name: "크림 그로스", tone: 'light', fit: "성장 회고, 사업 계획", credit: "SenseNova · 완성형 조합 3", shell: 'page', hot: true, css: `
.T{--bg:#f8ece2;--ink:#1b1108;--dim:#6b5a4b;--line:#1b1108;--bar:#cdbba9;--accent:#1b1108;--on-accent:#f8ece2;--hl:#e22a0c;--card:#f1dfd0;--ch:540px;--cp:32px 36px;--ts:56px;--th-bg:#1b1108;--th-ink:#f8ece2}
/* the title band spans the row: a box shrunk to its text clips the last glyphs in PPTX */
.T h1{background:#1b1108;color:#f8ece2;padding:20px 40px}
.T .b.hot{background:#e22a0c}.T .after .chr,.T .pbar{background:#e22a0c}
.T .ct{background:#1b1108;color:#f8ece2;padding:24px 48px}` },
  mag: { name: "딥 블루 매거진", tone: 'dark', fit: "브랜드 이야기, 심층 주제", credit: "SenseNova · 완성형 조합 4", shell: 'page', pre: '<div class="tick"></div>', css: `
.T{--bg:#0a1230;--ink:#f2f5ff;--dim:#aab6dc;--line:#3b4a86;--bar:#4a86ff;--accent:#46e3c6;--on-accent:#0a1230;--card:#121c44;--cp:32px 36px;--radius:20px;--ch:500px;--title:'Noto Serif KR',serif;--pad:80px 96px;--th-bg:#4a86ff;--th-ink:#0a1230}
.T .tick{width:120px;height:6px;background:#46e3c6;margin-bottom:28px}
.T.k-bar .panel,.T.k-bignum .panel,.T.k-table .panel{background:#121c44;border-radius:20px;padding:36px 44px}` },
  code: { name: "코드 투톤", tone: 'dark', fit: "기술 방안, 아키텍처", credit: "SenseNova · 완성형 조합 6", shell: 'split', narrow: true, css: `
.T{--bg:#f3f2ee;--ink:#161513;--dim:#6b6964;--line:#161513;--bar:#5f8f0c;--accent:#4a7208;--on-accent:#fff;--title:'Nanum Gothic Coding',monospace;--cols:1fr 1.7fr;--ts:48px;--th-bg:#161513;--th-ink:#f3f2ee}
.T .side{background:#161513;color:#f3f2ee}.T .vr{display:block;position:absolute;right:0;top:0;bottom:0;width:12px;background:#6e85ff}
.T .n{font-family:var(--body)}.T .pm{font-family:var(--body)}.T table{font-size:24px}.T th,.T td{padding:28px 14px}
.T.k-cover{--bg:#161513;--ink:#f3f2ee;--dim:#a9a7a1}.T .ct{font-size:76px}` },
  atlas: { name: "다크 아틀라스", tone: 'dark', fit: "지표가 많은 전략 보고", credit: "SenseNova · 완성형 조합 7", shell: 'page', css: `
.T{--bg:#26261f;--ink:#f4f1e6;--dim:#b9b6a6;--line:#5a5a50;--bar:#c8f135;--accent:#c8f135;--on-accent:#26261f;--card:#34342f;--ch:540px;--cp:32px 36px;--radius:24px;--br:10px;--ts:56px;--th-bg:#c8f135;--th-ink:#26261f;--pad:80px}
.T.k-bar .panel,.T.k-bignum .panel,.T.k-table .panel{background:#34342f;border-radius:24px;padding:36px 44px}
.T .cover .deco{display:block;width:120px;height:12px;border-radius:6px;background:#c8f135;margin-bottom:48px}` },
  index: { name: "블루 인덱스", tone: 'light', fit: "금융 데이터, 연간 순위", credit: "SenseNova · 완성형 조합 11 (사진 없는 판)", shell: 'page', chart: 'H', css: `
.T{--bg:#f2f3f6;--ink:#0d0e11;--dim:#5b6070;--line:#b9bdc9;--bar:#5479e8;--accent:#3559c9;--on-accent:#fff;--title:'Noto Serif KR',serif;--pad:100px 160px;--th-bg:#0d0e11;--th-ink:#f2f3f6}
.T h1,.T .ct{font-weight:400}.T .rule{display:block;height:2px;background:#b08d4c;margin-top:28px}.T .hchart .b{height:30px}
.T .crule{display:block;width:200px;height:2px;background:#b08d4c;margin-top:56px}.T .cm{margin-top:40px}
.T .nm{font-size:32px}.T .ds{font-size:26px}` },
  soft: { name: "소프트 카드", tone: 'light', fit: "제품 소개, 가벼운 발표", credit: "SenseNova · 완성형 조합 5", shell: 'page', css: `
.T{--bg:#eceef4;--ink:#2b2b30;--dim:#6a6b74;--line:#c9cbd6;--bar:#7a5ae0;--accent:#7a5ae0;--on-accent:#fff;--card:#eceef4;--cp:28px 32px;--radius:18px;--br:18px;--ch:380px;--ts:54px;--pad:72px 96px;--th-bg:#7a5ae0;--th-ink:#fff}
.T .panel{background:#f8f9fc;border-radius:36px;padding:44px 56px;box-shadow:0 18px 40px #b9bdd040}.T .body{margin-top:32px}
.T .nm{font-size:32px}.T .ds{font-size:26px}` },
  univ: { name: "강의 푸터", tone: 'light', fit: "강의, 반복 안내가 필요한 교육", credit: "Touying · University", shell: 'page', noPg: true, frame: 'footer', css: `
.T{--bg:#fff;--ink:#04364a;--dim:#4e6b77;--line:#04364a;--bar:#176b87;--accent:#176b87;--on-accent:#fff;--card:#e9f4f5;--cp:32px 36px;--ch:460px;--ts:56px;--pad:72px 96px 48px;--th-bg:#04364a;--th-ink:#fff;display:flex;flex-direction:column}
.T .pad{height:auto;flex:1;min-height:0}.T .cover{--pad:96px}
.T .foot{display:grid;grid-template-columns:1.4fr 1fr 220px;font-size:22px;color:#fff}.T .foot span{padding:16px 32px}
.T .foot span:nth-child(1){background:#04364a}.T .foot span:nth-child(2){background:#176b87}.T .foot span:nth-child(3){background:#64ccc5;color:#04364a;text-align:right}
.T .cover .deco{display:block;width:120px;height:10px;background:#64ccc5;margin-bottom:48px}` },
};
