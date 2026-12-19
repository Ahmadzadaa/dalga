"use strict";
/* Dalğa practice app. Every screen is drawn from /catalog and the account the assistant returns.
   Purchases never happen here: buttons only start a chat turn, the quote and consent stay in the dialogue. */
const $ = id => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";

function h(spec, attrs, ...kids){
  const [tag, ...cls] = spec.split(".");
  const el = document.createElement(tag || "div");
  if (cls.length) el.className = cls.join(" ");
  for (const [k, v] of Object.entries(attrs || {})){
    if (v == null || v === false) continue;
    if (k === "on") for (const [e, f] of Object.entries(v)) el.addEventListener(e, f);
    else if (k === "text") el.textContent = v;
    else if (typeof v === "boolean") el[k] = v;
    else el.setAttribute(k, v);
  }
  for (const kid of kids.flat(Infinity)) if (kid != null && kid !== false) el.append(kid);
  return el;
}
function icon(name){
  const s = document.createElementNS(SVG, "svg"), u = document.createElementNS(SVG, "use");
  u.setAttribute("href", "#i-" + name);
  s.setAttribute("aria-hidden", "true");
  s.append(u);
  return s;
}
const mascot = () => $("tpl-bot").content.firstElementChild.cloneNode(true);
function waves(){
  const s = document.createElementNS(SVG, "svg");
  s.setAttribute("class", "waves");
  s.setAttribute("viewBox", "0 0 400 260");
  s.setAttribute("preserveAspectRatio", "none");
  s.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 28; i++){
    const p = document.createElementNS(SVG, "path");
    p.setAttribute("d", `M-10 ${150 + i * 3} C120 ${280 + i * 2} 230 ${10 + 5 * i} 420 ${30 + 2 * i}`);
    s.append(p);
  }
  return s;
}

const dec = n => String(Math.round(n * 100) / 100);
const azn = q => (q / 100).toFixed(2).replace(".", ",") + " ₼";
const short = q => (q % 100 ? (q / 100).toFixed(2).replace(".", ",") : String(q / 100)) + " ₼";
const vol = mb => mb >= 1000 ? dec(mb / 1000) + " GB" : mb + " MB";
const period = d => d === 1 ? "24 saat" : d + " gün";
const group = n => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, "\u00a0");

const FIXTURES = [
  ["split", "Bölünmüş ödəniş", "Paket mobil balans və pulqabı ilə ödənilir", "wallet"],
  ["standard", "Standart hesab", "Mobil balans paket üçün kifayət edir", "user"],
  ["weekly", "Aktiv həftəlik paket", "2 GB həftəlik paket işləyir", "net"],
  ["used94", "94% istifadə", "6 GB paket, kiçik paketə keçid hələ bağlıdır", "chart"],
  ["used95", "95% istifadə", "6 GB paket, kiçik paketə keçid açıqdır", "chart"],
  ["low", "Çatışmayan 1 qəpik", "İki balansın cəmi 2 GB-a 1 qəpik çatmır", "alert"],
  ["exact", "Dəqiq məbləğ", "Balanslar paket qiymətinə tam bərabərdir", "check"],
  ["wallet", "Yalnız pulqabı", "Mobil balans boşdur", "wallet"],
  ["blocked", "Birtərəfli bağlı xətt", "Ödənişli xidmətlər aktivləşmir", "alert"],
  ["offline", "Rominq deaktivdir", "Xaricdə şəbəkə tapılmır", "plane"],
  ["lost_once", "Ödəniş cavabı itir", "Nəticə bilinməyəndə ödəniş təkrarlanmır", "refresh"],
  ["reject_once", "İlk alış rədd edilir", "Xidmət ilk cəhdi qəbul etmir", "close"]
];
const S = {cat: null, acc: null, fixture: "split", handle: "", busy: false, tab: "home", seg: "net",
           family: "DigiMax", plan: null, open: null, sources: {}, back: null};
try { const f = localStorage.getItem("dalga.fixture"); if (FIXTURES.some(x => x[0] === f)) S.fixture = f; } catch {}
const fixtureName = () => FIXTURES.find(f => f[0] === S.fixture)[1];
const planOf = id => S.cat?.plans.find(p => p.id === id);
const note = id => S.cat?.notes[id];

/* ---------- shared pieces ---------- */
const appm = q => (q / 100).toFixed(2) + " ₼";                      // app chrome, as in the reference app: 12.00 ₼
const apps = q => (q % 100 ? (q / 100).toFixed(2) : String(q / 100)) + " ₼";
function label(text, more, act){
  return h("div.label", null, h("span", {text}), more && h("button", {on: {click: act}}, more, icon("next")));
}
function infoBtn(id){
  return h("button.info", {"aria-label": "Mənbə: " + id, on: {click: e => { e.stopPropagation(); openSource(id); }}}, icon("info"));
}
function row(ic, k, v, tone = "", sub = "", src = null){
  return h("div.r" + (tone ? "." + tone : ""), null, icon(ic),
    h("div.k", null, h("span", {text: k}), src && infoBtn(src), sub && h("small", {text: sub})), h("span.v", {text: v}));
}
function planRows(p){
  const extra = x => x.label === "Yazışma"
    ? h("div.r", null, icon("net"), h("div.k", null, h("span", {text: "Yazışma"}), h("span.wa", {"aria-label": "WhatsApp"}, icon("bubble")),
        h("small", {text: x.detail})), h("span.v", {text: vol(x.mb)}))
    : row(x.label === "Rominq" ? "roam" : "net", x.label, vol(x.mb), x.label === "Rominq" ? "violet" : "", x.detail);
  return h("div.rows", null,
    row("net", "İnternet", vol(p.mb)),
    row("call", "Ölkədaxili zənglər", group(p.minutes) + " dəq.", "violet", "", p.id),
    row("sms", "Ölkədaxili SMS", group(p.sms) + " SMS", "teal", "", p.id),
    p.extras.map(extra),
    row("cal", "İstifadə müddəti", p.days === 1 ? "1 g." : p.days + " g.", "cal"));
}
function banner(text, bad, src){
  return h(src ? "button.banner" : "div.banner" + (bad ? ".bad" : ""),
    {class: src ? "banner" + (bad ? " bad" : "") : null, on: src ? {click: () => openSource(src)} : null},
    bad && icon("alert"), h("span", {text}));
}
function srcChip(id){
  // Code plus a short title, so the user sees what a source is about before opening it.
  const title = S.sources[id]?.title || "";
  const short = title.length > 26 ? title.slice(0, 25).trimEnd() + "…" : title;
  return h("button.src", {title, "aria-label": "Mənbə " + id + (title ? ": " + title : ""),
    on: {click: () => openSource(id)}}, h("b", {text: id}), short ? h("span", {text: short}) : null);
}
const srcLine = ids => h("div.srcline", null, ids.map(srcChip));
const firstSentence = id => (note(id)?.text || "").split(/(?<=\.)\s/)[0];
const lineNote = () => note("LINE-03") ? "Xətt birtərəfli bağlı olduqda internet paketi və digər ödənişli xidmətləri aktivləşdirmək olmur." : "";
function helpCard(topic, faq){
  return h("div.helpcard", null, h("h4", {text: "Əlavə sualın var?"}),
    h("p", {text: "Dalğa ilə söhbət et və ya tez-tez verilən suallar bölməsinə bax. Hər cavab bilik bazasındakı mənbəyə istinad edir."}),
    h("div.helpbtns", null,
      h("button", {on: {click: () => ask(typeof topic === "function" ? topic() : topic)}}, mascot(), "AI Chat Bot"),
      h("button", {text: "FAQ", on: {click: faq}})));
}
function stagger(el){
  [...el.children].forEach((c, i) => c.style.setProperty("--i", i));
  el.classList.add("stagger");
  return el;
}

/* ---------- Home ---------- */
function bal(name, ic, q){
  return h("div.bal", null, h("small", null, icon(ic), name),
    h("strong", null, q == null ? "—" : (q / 100).toFixed(2), q != null && h("span", {text: "₼"})));
}
function usage(p){
  const left = Math.max(0, Math.round(p.mb * (100 - p.used) / 100));
  const fill = h("i");
  requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = (100 - p.used) + "%"; }));
  const [n, unit] = vol(left).split(" "), [tn, tu] = vol(p.mb).split(" ");
  return h("div.card.usage", null,
    h("div.usage-top", null, icon("net"), h("span", {text: p.name + " əlavə internet"}), p.renew && h("em", {text: "Avtoyenilənir"})),
    h("div.nums", null, h("strong", null, n, h("small", {text: unit})), h("span", null, tn, h("small", {text: tu}))),
    h("div.bar" + (p.used >= 90 ? ".hot" : ""), {role: "img", "aria-label": p.used + "% istifadə olunub"}, fill),
    h("div.usage-foot", null, h("span", {text: "Qalıq"}), h("span", {text: p.used + "% istifadə olunub"})));
}
function notices(){
  const a = S.acc, out = [];
  if (!a) return out;
  if (a.line_status !== "active") out.push([true, note("LINE-03")?.text || "Xətt birtərəfli bağlıdır."]);
  for (const p of a.packs) if (p.used >= 90) out.push([p.used >= 95, `${p.name} paketinizin ${p.used}%-i istifadə olunub.`]);
  if (!a.roaming_active) out.push([false, "Rominq xidməti deaktivdir."]);
  return out;
}
function openNotices(){
  const list = notices();
  sheet(h("h3", {id: "sheetTitle", text: "Bildirişlər"}),
    h("p.subtle", {text: "Hesab məlumatına görə."}),
    list.length ? list.map(([bad, t]) => h("div.notice" + (bad ? ".bad" : ""), null, icon(bad ? "alert" : "info"), h("span", {text: t})))
      : h("div.notice", null, icon("check"), h("span", {text: "Yeni bildiriş yoxdur."})),
    h("button.btn.ghost", {on: {click: closeSheet}, text: "Bağla"}));
}
function renderHome(){
  const a = S.acc, plan = a && planOf(a.tariff_id), blocked = a && a.line_status !== "active";
  const tiles = [["net", "Paket al", () => go("products", "net")], ["chart", "Xərc analizi", openCost],
    ["swap", "Müqayisə", () => ask("3 GB və 6 GB əlavə internet paketlərini müqayisə et.")],
    ["roam", "Rominq", () => go("roaming")]];
  const alerts = notices().some(n => n[0]);
  $("home").replaceChildren(
    h("header.hero", null, waves(),
      h("div.top", null,
        h("button.linebtn", {"aria-label": "Sınaq hesabını dəyiş: " + fixtureName(), on: {click: openPicker}},
          h("small", {text: "Fakturasız xətt"}), h("b", null, h("span", {text: fixtureName()}), icon("down"))),
        h("div.topbtns", null,
          h("button.botbtn", {"aria-label": "Dalğa ilə danış", on: {click: () => openChat()}}, mascot()),
          h("button.bell" + (alerts ? ".dot" : ""), {"aria-label": "Bildirişlər", on: {click: openNotices}}, icon("bell")))),
      h("div.balances", null, bal("Mobil balans", "sim", a?.mobile_q), bal("Pulqabı", "wallet", a?.wallet_q)),
      a && h("div.chipsrow", null,
        h("span.state" + (blocked ? ".bad" : ""), {text: blocked ? "Birtərəfli bağlı" : "İkitərəfli açıq"}),
        h("span.state" + (a.roaming_active ? "" : ".off"), {text: "Rominq " + (a.roaming_active ? "aktiv" : "deaktiv")}))),
    h("div.body", null,
      blocked && note("LINE-03") && banner(note("LINE-03").text, true, "LINE-03"),
      h("button.promo", {"aria-label": "Dalğa ilə danış", on: {click: () => openChat()}}, h("i"), h("i"), h("i"),
        h("div", null, h("h3", {text: "Salam, mən Dalğa!"}), h("p", {text: "Paket, balans və rominq üzrə AI köməkçiniz"})),
        h("span.go", {text: "Mənimlə söhbət et"}), mascot()),
      label("Cari tarif", "Bütün tariflər", () => go("products", "plans")),
      plan ? h("div.card.plan", null, h("h3", {text: plan.title}),
               h("div.tags", null, h("span.tag", {text: "Cari tarif"}), h("span.tag", {text: "Fakturasız xətt"})),
               planRows(plan),
               h("button.btn.small", {on: {click: () => openPlan(plan.id)}}, "Tarifi idarə et"))
           : h("div.card.subtle", {text: a ? a.tariff : "Hesab yüklənir…"}),
      label("Əlavə internet", "Paketlər", () => go("products", "net")),
      h("div", {id: "mypacks"}, !a ? h("div.card.subtle", {text: "Hesab yüklənir…"})
        : a.packs.length ? a.packs.map(usage)
        : h("div.card.empty", null, h("span.ic", null, icon("net")),
            h("div", null, h("b", {text: "Aktiv əlavə paket yoxdur"}), h("small.subtle", {text: "Tarifi dəyişmədən internet əlavə edin"})),
            h("button", {text: "Seç", on: {click: () => go("products", "net")}}))),
      label("Tez əməliyyatlar"),
      h("div.tiles", null, tiles.map(([ic, t, f]) => h("button.tile", {on: {click: f}}, h("span.ic", null, icon(ic)), t)))));
}

/* ---------- Products ---------- */
function packItem(p, own){
  const [n, unit] = vol(p.mb).split(" ");
  return h("button.pack" + (p.buy ? "" : ".info"), {on: {click: () => openPack(p.id)}},
    h("span.vol", null, n, h("small", {text: unit})),
    h("span.meta", null, h("b", {text: p.title}),
      h("small", null, own.has(p.id) && h("span.on", {text: "Aktiv ·"}), period(p.days) + " · avtoyenilənir")),
    h("span.price", {text: apps(p.price)}));
}
function tariffItem(p){
  const cur = S.acc?.tariff_id === p.id;
  return h("button.tariff", {on: {click: () => openPlan(p.id)}},
    h("span.meta", null, h("b", null, p.title, cur && h("span.tag", {text: "Cari"})),
      h("small", {text: `${vol(p.mb)} · ${group(p.minutes)} dəq. · ${p.days === 1 ? "1 gün" : p.days + " gün"}`})),
    h("span.price", {text: apps(p.price)}), icon("next"));
}
function renderProducts(){
  const segBtn = (k, t) => h("button" + (S.seg === k ? ".on" : ""), {role: "tab", "aria-selected": String(S.seg === k), text: t,
    on: {click: () => { if (S.seg !== k){ S.seg = k; renderProducts(); } }}});
  let body;
  if (!S.cat) body = [h("div.card.subtle", {text: "Kataloq yüklənir…"})];
  else if (S.seg === "plans") body = ["DigiMax", "Premium+"].map(f => [label(f), S.cat.plans.filter(p => p.family === f).map(tariffItem)]);
  else {
    const own = new Set((S.acc?.packs || []).map(p => p.id));
    body = [label("Dalğa ilə aktivləşir"), S.cat.packs.filter(p => p.buy).map(p => packItem(p, own)),
      h("p.note", {text: "Alış söhbətdə qiymət və balans bölgüsü göstərildikdən sonra, yalnız təsdiqinizlə aparılır."}),
      label("Kodla qoşulan paketlər"), S.cat.packs.filter(p => !p.buy).map(p => packItem(p, own))];
  }
  const seg = h("div.seg", {role: "tablist"}, segBtn("net", "İnternet paketləri"), segBtn("plans", "Tariflər"));
  seg.style.setProperty("--s", S.seg === "plans" ? 1 : 0);
  $("products").replaceChildren(
    h("header.pagehead", null, waves(), h("h2.heading", {text: "Məhsullar"}),
      h("p.subtle", {text: "Əlavə internet paketləri və tariflər"}), seg),
    h("div.body.swap", null, body));
}

/* ---------- Pushed pages ---------- */
function pageShell(title, head, body, dock, keep){
  const page = $("detail"), old = page.querySelector(".pscroll")?.scrollTop || 0;
  page.setAttribute("aria-label", title);
  const content = h("div.body", null, body);
  if (!keep) stagger(content);
  page.replaceChildren(
    h("div.pscroll", null,
      h("header.hero", null, waves(),
        h("button.round", {"aria-label": "Geri", on: {click: closePage}}, icon("back")),
        h("h2.title", {text: title}), head),
      content),
    ...(dock ? [h("div.dock" + (dock.bare ? ".bare" : ""), null, dock.kids)] : []));
  if (!keep){
    S.back = document.activeElement;
    setOpen(page, true);
    setTimeout(() => page.querySelector(".round")?.focus({preventScroll: true}), 80);
  } else page.querySelector(".pscroll").scrollTop = old;
}
function fold(titleText, content){
  const box = h("div.fold", null);
  const btn = h("button", {"aria-expanded": "false", on: {click: () => {
    const on = !box.classList.contains("on");
    box.classList.toggle("on", on);
    btn.setAttribute("aria-expanded", String(on));
  }}}, h("span", {text: titleText}), icon("down"));
  box.append(btn, h("div.in", null, h("div", null, h("div.pad", null, content))));
  return box;
}
function openPack(id, keep){
  const p = S.cat.packs.find(x => x.id === id), a = S.acc, mine = a?.packs || [];
  const blocked = a && a.line_status !== "active", active = mine.find(x => x.id === id);
  const bigger = p.buy && mine.find(x => x.mb > p.mb);
  S.open = {kind: "pack", id};
  const cta = p.buy
    ? h("button.btn", {on: {click: () => ask(p.label + " əlavə internet paketini almaq istəyirəm")}}, "Abunə ol " + appm(p.price))
    : h("button.btn", {on: {click: () => ask(p.label + " paketini necə ala bilərəm?")}}, "Necə qoşulum?");
  pageShell(p.label,
    h("div.tags", null, h("span.tag", {text: "Avtoyenilənmə"}), !p.buy && h("span.tag.gold", {text: "Kodla qoşulur"}),
      active && h("span.tag.green", {text: "Aktiv"})),
    [h("div.rows", null, row("net", "İnternet", vol(p.mb)),
        row("cal", "İstifadə müddəti", p.days === 1 ? "24 saat" : p.days + " g.", "cal"),
        row("renew", "Yenilənir", "Avtomatik olaraq", "violet")),
     h("div.gap"),
     blocked ? banner(note("LINE-03")?.text || lineNote(), true, "LINE-03")
     : bigger ? banner(bigger.used >= 95
        ? `${bigger.name} paketinizin ${bigger.used}%-i işlənib. Daha kiçik paket üçün 95% şərti ödənir.`
        : `${bigger.name} paketinizin ${bigger.used}%-i işlənib. Daha kiçik paket üçün ən azı 95% lazımdır.`, bigger.used < 95, "NET-24")
     : banner(lineNote(), false, "LINE-03"),
     helpCard(p.label + " paketi haqqında məlumat ver", () => openSource(p.id))],
    {bare: true, kids: [cta]}, keep);
}
function openPlan(id, keep){
  const sel = planOf(id);
  if (!sel) return;
  const fam = sel.family, prem = fam === "Premium+", plans = S.cat.plans.filter(p => p.family === fam);
  const cur = S.acc?.tariff_id, top = plans.reduce((m, p) => p.mb > m.mb ? p : m, plans[0]);
  S.open = {kind: "plan", id};
  S.plan = id;
  const tags = h("div.tags"), rows = h("div"), price = h("div"), ptr = h("i.ptr", {"aria-hidden": "true"});
  const ctaText = h("span.ctaText"), cta = h("button.btn", {on: {click: () => {
    const p = planOf(S.plan); if (p && p.id !== S.acc?.tariff_id) ask(p.title + " tarifinə keçmək istəyirəm"); }}}, ctaText);
  const choices = h("div.choices" + (plans.length === 2 ? ".two" : ""), {role: "radiogroup", "aria-label": fam + " tarifləri"},
    plans.map(p => h("button.choice" + (p.id === cur ? ".cur" : ""), {role: "radio", "data-id": p.id,
        "aria-label": p.title + ", " + apps(p.price) + (p.id === cur ? ", cari tarif" : ""), on: {click: () => fill(p.id, true)}},
      p.id === cur && h("span.chk", null, icon("check")),
      prem && p.id === top.id && p.id !== cur && h("span.bolt", null, icon("bolt")),
      h("b", {text: p.title.replace(/ (GB|MB)$/, "$1")}), h("span", {text: apps(p.price)}))), ptr);
  function fill(pid, animate){
    const p = planOf(pid);
    S.plan = pid;
    S.open.id = pid;
    tags.replaceChildren(...[h("span.tag", {text: "Fakturasız xətt"}), prem && h("span.tag.gold", {text: "Premium"}),
      pid === cur && h("span.tag.green", {text: "Cari tarif"})].filter(Boolean));
    rows.replaceChildren(planRows(p));
    price.replaceChildren(h("div.pl", null, h("span", {text: p.title}), h("b", {text: appm(p.price)})),
      h("p", {text: `${p.days === 1 ? "1 gün" : p.days + " gün"} üçün. ` + (note(prem ? "PP-03" : "DM-07")?.text || "")}),
      srcLine([p.id, prem ? "PP-03" : "DM-07"]));
    if (animate){ for (const el of [rows, price]){ el.classList.remove("swap"); void el.offsetWidth; el.classList.add("swap"); } }
    for (const b of choices.querySelectorAll(".choice")){
      const on = b.dataset.id === pid;
      b.classList.toggle("sel", on);
      b.setAttribute("aria-checked", String(on));
    }
    ptr.classList.toggle("g", pid === cur);
    requestAnimationFrame(() => {
      const b = choices.querySelector(".choice.sel");
      if (!b) return;
      ptr.style.left = b.offsetLeft + b.offsetWidth / 2 + "px";
      const want = b.offsetLeft - (choices.clientWidth - b.offsetWidth) / 2;
      choices.scrollTo({left: Math.max(0, want), behavior: animate ? "smooth" : "instant"});
    });
    const set = () => {
      cta.disabled = pid === cur;
      ctaText.textContent = pid === cur ? "Cari tarif" : "Abunə ol " + appm(p.price);
      ctaText.style.opacity = 1;
    };
    if (animate){ ctaText.style.opacity = 0; setTimeout(set, 140); } else set();
  }
  pageShell(fam,
    [prem && h("p.lead", {text: "Üstünlüyü seç!"}), tags,
     prem && h("button.prem", {on: {click: () => openSource("PP-03")}}, "Premium üstünlüklərə nəzər yetir", icon("next"))],
    [rows, fold("Ümumi qiymət", price),
     h("div.gap"),
     note("LINE-02") && banner(firstSentence("LINE-02"), false, "LINE-02"),
     helpCard(() => planOf(S.plan).title + " tarifi haqqında məlumat ver", () => openSource(S.plan))],
    {kids: [h("p.caps", {text: "SEÇİMİNİ ET"}), choices, cta]}, keep);
  fill(id, false);
}
function closePage(){
  if (!S.open) return;
  S.open = null;
  setOpen($("detail"), false);
  S.back?.focus?.({preventScroll: true});
}

/* ---------- Roaming and More ---------- */
function openGuide(){
  sheet(h("h3", {id: "sheetTitle", text: "Rominq necə işləyir?"}),
    h("p.subtle", {text: "Bilik bazasındakı bələdçi. Bölməyə toxunun, mətni açılır."}),
    ["ROAM-01", "ROAM-02", "ROAM-03", "ROAM-04", "ROAM-05"].map((k, i) => { const n = note(k); return n && h("details.acc", null,
      h("summary", null, h("span.n", {text: String(i + 1)}), h("span", {text: n.title}), icon("down")),
      h("p", {text: n.text}), srcChip(k)); }),
    h("button.btn.ghost", {on: {click: closeSheet}, text: "Bağla"}));
}
function renderRoaming(){
  const a = S.acc, asks = [["net", "Xaricdə şəbəkəyə qoşula bilmirəm", "Xaricdə şəbəkəyə qoşula bilmirəm. Nə edim?"],
    ["sms", "Xaricdə SMS gəlmir", "Xaricdə SMS gəlmir"], ["wallet", "Rominqdə balansı yoxlamaq", "Rominqdə balansı necə yoxlayım?"]];
  const on = !!a?.roaming_active;
  const q = h("input", {type: "search", placeholder: "Ölkələrdə tariflər", "aria-label": "Ölkə adı", maxlength: "40", enterkeyhint: "search"});
  $("roaming").replaceChildren(
    h("header.pagehead", null, waves(), h("h2.heading", {text: "Rominq"}), h("p.subtle", {text: "Səfərdən əvvəl və xaricdə"}),
      h("button.roamrow", {role: "switch", "aria-checked": String(on),
          "aria-label": "Rominq " + (on ? "aktivdir" : "deaktivdir") + ". Necə dəyişdiriləcəyini Dalğa izah edir.",
          on: {click: () => ask(on ? "Rominqi necə deaktiv edə bilərəm?" : "Rominqi necə aktivləşdirə bilərəm?")}},
        h("span.ic", null, icon("roam")), h("b", {text: "Rominq"}), h("span.switch" + (on ? ".on" : "")))),
    h("div.body", null, !S.cat ? h("div.card.subtle", {text: "Yüklənir…"}) : [
      a && !on && banner("Hesabda rominq deaktivdir. " + firstSentence("ROAM-01"), false, "ROAM-01"),
      label("Ölkəyə görə qiymət axtarışı"),
      h("form.search", {role: "search", on: {submit: e => { e.preventDefault(); const v = q.value.trim();
        if (v) ask(v + " üçün rominq qiymətləri nə qədərdir?"); }}}, icon("search"), q),
      h("button.howit", {on: {click: openGuide}},
        h("div", null, h("h3", {text: "Bu necə işləyir?"}), h("p", {text: "Səfərdən əvvəl və xaricdə nə etməli olduğunuzu öyrənin"})),
        h("span.oxu", {text: "Oxu"})),
      h("div.gap"),
      banner(lineNote(), false, "LINE-03"),
      label("Ölkələr üzrə qiymətlər"), h("div.card", null, h("p.kbtext", {text: note("ROAM-06").text}), srcLine(["ROAM-06"])),
      label("Problem var?"),
      h("div.asks", null, asks.map(([ic, t, m]) => h("button.ask", {on: {click: () => ask(m)}}, icon(ic), t, icon("next")))),
      helpCard("Rominq haqqında məlumat ver", openGuide)]));
}
function openSupport(){
  sheet(h("h3", {id: "sheetTitle", text: "Yardım və Dəstək"}),
    ["SUP-01", "SUP-02", "SUP-04"].map(k => note(k) && h("div.sourcebox", null, h("small", {text: note(k).title.toUpperCase() + " · " + k}), note(k).text)),
    h("button.btn", {on: {click: () => { closeSheet(); openChat(); }}, class: "btn mt"}, icon("spark"), "Dalğa ilə danış"));
}
function openSafety(){
  sheet(h("h3", {id: "sheetTitle", text: "Təhlükəsizlik"}),
    h("div.sourcebox", null, h("small", {text: "SINAQ REJİMİ"}),
      "Bu sınaq rejimidir, real ödəniş aparılmır. Dalğa kart nömrəsi, şəxsiyyət vəsiqəsi, şifrə və ya təsdiq kodu istəmir. Hər alış qiymət və balans bölgüsü göstərildikdən sonra yalnız sizin təsdiqinizlə aparılır."),
    h("button.btn.ghost", {on: {click: closeSheet}, text: "Bağla"}));
}
function renderMore(){
  const item = (ic, t, sub, f, cls = "") => h("button.item" + cls, {on: {click: f}}, icon(ic), h("span", null, t, sub && h("small", {text: sub})), icon("next"));
  $("more").replaceChildren(
    h("header.pagehead", null, waves(),
      h("button.profile", {on: {click: openPicker}}, h("span.avatar", null, icon("user")),
        h("span", null, h("b", {text: "Sınaq abunəçisi"}), h("small", {text: fixtureName()})), icon("next"))),
    h("div.body.more", null,
      h("button.promo", {"aria-label": "Dalğa ilə danış", on: {click: () => openChat()}}, h("i"), h("i"), h("i"),
        h("div", null, h("h3", {text: "Salam, mən Dalğa!"}), h("p", {text: "Azərbaycan dilində AI köməkçi"})),
        h("span.go", {text: "Mənimlə söhbət et"}), mascot()),
      label("Xidmətlər"),
      h("div.list", null,
        item("chart", "Xərc analizi", "Balansdan tutulan məbləği araşdır", openCost),
        item("book", "Bilik bazası", S.cat ? S.cat.sections + " bölmə · versiya " + S.cat.version : "", openKb)),
      label("Ayarlar"),
      h("div.list", null,
        item("sim", "Sınaq hesabını dəyiş", FIXTURES.length + " hazır ssenari", openPicker),
        item("refresh", "Yeni söhbət", "Söhbət və açıq təklif sıfırlanır", () => restart())),
      label("Əlaqə"),
      h("div.list", null,
        item("headset", "Yardım və Dəstək", "", openSupport),
        item("flag", "Problemi bildir", "", () => ask("İnternetim işləmir, nə edim?"))),
      label("Ümumi"),
      h("div.list", null, item("guard", "Təhlükəsizlik", "", openSafety)),
      h("div.sep"),
      h("div.list", null, item("exit", "Sessiyanı sıfırla", "", () => restart(), ".red")),
      h("p.version", {text: "Versiya 1.0.0 (HackProp 2026)"})));
}
function renderAll(){
  renderHome(); renderProducts(); renderRoaming(); renderMore(); renderChips();
  if (S.open && S.cat){ if (S.open.kind === "plan") openPlan(S.open.id, true); else openPack(S.open.id, true); }
}

/* ---------- Navigation, overlays, sheets ---------- */
const TABS = ["home", "products", "roaming", "more"];
function go(tab, seg){
  if (seg && seg !== S.seg){ S.seg = seg; renderProducts(); }
  closePage();
  S.tab = tab;
  for (const s of document.querySelectorAll(".screen")) s.classList.toggle("on", s.id === tab);
  document.querySelector(".tabs").style.setProperty("--t", TABS.indexOf(tab));
  for (const b of document.querySelectorAll(".tabs button")){
    b.classList.toggle("on", b.dataset.go === tab);
    if (b.dataset.go === tab) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  }
  $(tab).scrollTop = 0;
  syncBar();
}
const isOpen = id => $(id).classList.contains("open");
function setOpen(el, open){
  el.classList.toggle("open", open);
  const modal = isOpen("modal"), chat = isOpen("chat"), page = isOpen("detail");
  const phone = $("phone");
  phone.classList.toggle("pushed", page);
  phone.classList.toggle("presenting", chat);
  document.querySelector(".screens").inert = modal || chat || page;
  document.querySelector(".tabbar").inert = modal || chat || page;
  $("detail").inert = !page || modal || chat;
  $("chat").inert = !chat || modal;
  $("modal").inert = !modal;
  syncBar();
}
let sheetBack = null;
function sheet(...kids){
  sheetBack = document.activeElement;
  $("sheet").replaceChildren(...kids.flat(Infinity).filter(k => k != null && k !== false));
  $("sheet").parentElement.scrollTop = 0;
  $("modal").style.setProperty("--sy", "0px");
  setOpen($("modal"), true);
  setTimeout(() => $("sheet").querySelector("button,input")?.focus({preventScroll: true}), 80);
}
function closeSheet(){
  if (!isOpen("modal")) return;
  setOpen($("modal"), false);
  sheetBack?.focus?.({preventScroll: true});
}
function openPicker(){
  sheet(h("h3", {id: "sheetTitle", text: "Sınaq hesabı"}),
    h("p.subtle", {text: "Hər ssenari hesab xidmətində ayrıca vəziyyətdir. Dəyişəndə söhbət sıfırlanır."}),
    FIXTURES.map(([k, t, d, ic]) => h("button.opt" + (k === S.fixture ? ".on" : ""), {"aria-current": k === S.fixture ? "true" : null,
      on: {click: () => { closeSheet(); if (k !== S.fixture){ S.fixture = k; try { localStorage.setItem("dalga.fixture", k); } catch {} restart(); } }}},
      h("span.ic", null, icon(ic)), h("span", null, h("b", {text: t}), h("small", {text: d})), icon("check"))));
}
function openCost(){
  const sum = h("input", {type: "text", inputmode: "decimal", maxlength: "6", value: "0,35", "aria-label": "Məbləğ, manat", required: true});
  const per = h("select", {"aria-label": "Tezlik"}, h("option", {text: "Gündəlik"}), h("option", {text: "Aylıq"}));
  sum.addEventListener("input", () => sum.setCustomValidity(""));
  const form = h("form", {on: {submit: e => {
    e.preventDefault();
    const v = sum.value.trim().replace(".", ",");
    if (!/^\d{1,3}(,\d{1,2})?$/.test(v) || Number(v.replace(",", ".")) <= 0){
      sum.setCustomValidity("Məbləği manatla yazın. Məsələn, 0,35"); sum.reportValidity(); return;
    }
    closeSheet();
    ask((per.selectedIndex === 0 ? "Hər gün " : "Hər ay ") + v + " AZN tutulur. Xərci araşdır.");
  }}}, h("div.field", null, sum, per), h("button.btn", null, icon("chart"), "Xərci araşdır"));
  sheet(h("h3", {id: "sheetTitle", text: "Xərc analizi"}),
    h("p.subtle", {text: "Balansdan mütəmadi tutulan məbləğ hansı xidmətə uyğun gəlir? Dalğa mənbələrdə uyğun abunəlikləri axtarır və ləğv yolunu göstərir."}), form);
}
function openSource(id){
  const s = S.sources[id];
  sheet(h("h3", {id: "sheetTitle", text: s ? s.title : id}),
    h("div.sourcebox", null, h("small", {text: "MƏNBƏ · " + id}), s ? s.text : "Mənbə mətni bu cavabda gəlməyib."),
    h("button.btn.ghost", {on: {click: closeSheet}, text: "Bağla"}));
}
function openKb(){
  sheet(h("h3", {id: "sheetTitle", text: "Bilik bazası"}),
    h("p.subtle", {text: `Dalğa yalnız təşkilatçının verdiyi ${S.cat?.sections ?? ""} bölmədən cavab verir. Hər cavabın altındakı nişan istinad edilən bölmədir: toxunun, mətni açılır.`}),
    h("div.sourcebox", null, h("small", {text: "VERSİYA"}), S.cat?.version || "—"),
    h("button.btn.ghost", {on: {click: closeSheet}, text: "Bağla"}));
}
let toastTimer;
function toast(text){
  const t = $("toast");
  t.textContent = text;
  t.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove("show"), 2600);
}
function celebrate(){
  const box = h("div.confetti", {"aria-hidden": "true"}), colors = ["#9870d9", "#e7a3ff", "#4469d5", "#4ab609", "#ffd36b", "#bff2ec"];
  for (let i = 0; i < 48; i++){
    const p = h("i"), angle = Math.random() * Math.PI * 2, dist = 110 + Math.random() * 230;
    p.style.setProperty("--x", Math.cos(angle) * dist + "px");
    p.style.setProperty("--y", Math.sin(angle) * dist - 90 + "px");
    p.style.setProperty("--r", Math.random() * 720 - 360 + "deg");
    p.style.setProperty("--c", colors[i % colors.length]);
    p.style.animationDelay = Math.random() * .12 + "s";
    box.append(p);
  }
  $("phone").append(box);
  setTimeout(() => box.remove(), 1800);
  navigator.vibrate?.(40);
}

/* ---------- iOS gestures: edge swipe back, drag sheets down ---------- */
function drag(el, {start, move, end}){
  let s = null;
  el.addEventListener("pointerdown", e => {
    if (e.button > 0 || !start(e)) return;
    s = {x: e.clientX, y: e.clientY, t: e.timeStamp, id: e.pointerId, moved: false};
  });
  el.addEventListener("pointermove", e => {
    if (!s || e.pointerId !== s.id) return;
    if (!s.moved){
      if (Math.hypot(e.clientX - s.x, e.clientY - s.y) < 6) return;
      s.moved = true;
      el.setPointerCapture(s.id);
    }
    move(e.clientX - s.x, e.clientY - s.y);
  });
  const fin = e => {
    if (!s || e.pointerId !== s.id) return;
    const d = s; s = null;
    if (d.moved) end(e.clientX - d.x, e.clientY - d.y, e.timeStamp - d.t);
  };
  el.addEventListener("pointerup", fin);
  el.addEventListener("pointercancel", fin);
}
function gestures(){
  const phone = $("phone"), page = $("detail"), chat = $("chat"), sh = document.querySelector(".sheet");
  drag(page, {
    start: e => isOpen("detail") && e.clientX - page.getBoundingClientRect().left < 32,
    move: dx => { phone.classList.add("drag"); phone.style.setProperty("--p", Math.max(0, Math.min(1, dx / page.offsetWidth))); },
    end: (dx, dy, dt) => {
      phone.classList.remove("drag");
      const go = dx > page.offsetWidth * .35 || dx / Math.max(dt, 1) > .55;
      phone.style.setProperty("--p", 0);
      if (go) closePage();
    }});
  drag(document.querySelector(".chathead"), {
    start: e => isOpen("chat") && !e.target.closest("button"),
    move: (dx, dy) => { chat.classList.add("drag"); chat.style.setProperty("--cy", Math.max(0, dy) + "px"); },
    end: (dx, dy, dt) => {
      chat.classList.remove("drag");
      chat.style.setProperty("--cy", "0px");
      if (dy > 140 || dy / Math.max(dt, 1) > .6) closeChat();
    }});
  drag(sh, {
    start: e => isOpen("modal") && sh.scrollTop <= 0 && e.clientY - sh.getBoundingClientRect().top < 60,
    move: (dx, dy) => { sh.classList.add("drag"); $("modal").style.setProperty("--sy", Math.max(0, dy) + "px"); },
    end: (dx, dy, dt) => {
      sh.classList.remove("drag");
      $("modal").style.setProperty("--sy", "0px");
      if (dy > 110 || dy / Math.max(dt, 1) > .6) closeSheet();
    }});
}

/* ---------- Chat ---------- */
function suggestions(){
  const a = S.acc, out = [];
  if (!a) return out;
  if (a.line_status !== "active") out.push(["alert", "Xəttim niyə bağlıdır?", "Xəttim niyə bağlıdır?"],
    ["wallet", "Nə qədər yükləməliyəm?", "Balansı nə qədər artırmalıyam?"]);
  if (a.packs.some(p => p.id === "NET-02")) out.push(["swap", "Kiçik paketə keçə bilərəm?", "2 GB həftəlik paketə keçmək istəyirəm"]);
  if (!a.roaming_active) out.push(["plane", "Xaricdə şəbəkə yoxdur", "Xaricdə şəbəkəyə qoşula bilmirəm. Nə edim?"]);
  out.push(["net", "3 GB internet al", "3 GB əlavə internet paketini almaq istəyirəm"],
    ["swap", "3 GB və 6 GB-ı müqayisə et", "3 GB və 6 GB əlavə internet paketlərini müqayisə et."],
    ["chart", "Hər gün 0,35 ₼ tutulur", "Hər gün 0,35 AZN tutulur. Xərci araşdır."],
    ["wallet", "Balansım nə qədərdir?", "Balansımı göstər"]);
  return out.slice(0, 4);
}
function renderChips(){
  $("chips").replaceChildren(...suggestions().map(([ic, t, m]) =>
    h("button.chip", {disabled: S.busy, on: {click: () => send(m)}}, icon(ic), t)));
}
function openChat(){
  if (!isOpen("chat")) S.chatBack = document.activeElement;
  setOpen($("chat"), true);
  setTimeout(() => { if (innerWidth > 520) $("input").focus({preventScroll: true}); }, 380);
}
function closeChat(){
  setOpen($("chat"), false);
  S.chatBack?.focus?.({preventScroll: true});
}
function ask(text){ openChat(); return send(text); }
function quoteCard(c){
  const bar = h("div.split", {"aria-hidden": "true"}, h("i"), c.wallet > 0 && h("i"));
  bar.children[0].style.flex = String(c.mobile);
  if (c.wallet > 0) bar.children[1].style.flex = String(c.wallet);
  return h("div.quote", null,
    h("div.qhead", null, h("span.qbadge", {text: "TƏKLİF"}), h("span", {text: period(c.days) + " · avtoyenilənir"})),
    h("div.qname", null, c.name, h("small", {text: "əlavə internet"})), bar,
    h("div.qrow", null, h("span", {text: "Mobil balansdan"}), h("b", {text: azn(c.mobile)})),
    c.wallet > 0 && h("div.qrow.w", null, h("span", {text: "Pulqabından"}), h("b", {text: azn(c.wallet)})),
    h("div.qtotal", null, h("span", {text: "Cəmi"}), h("b", {text: azn(c.price)})),
    h("div.qact", null,
      h("button.btn.act", {on: {click: () => send("Bəli, təsdiq edirəm.")}}, icon("check"), "Təsdiqləyirəm"),
      h("button.btn.ghost.act", {text: "İmtina", on: {click: () => send("Xeyr, imtina edirəm.")}})),
    c.wallet > 0 && h("button.qalt.act", {text: "Pulqabından istifadə etmə", on: {click: () => send("Pulqabımdan istifadə etmə.")}}));
}
function answer(d){
  const stack = h("div.stack"), done = d.event === "purchased";
  stack.append(h("div.bubble" + (done ? ".ok" : ""), {text: d.reply}));
  if (d.event === "quote" && d.card?.price) stack.append(quoteCard(d.card));
  if (done) stack.append(h("div.done", null, h("span.tick", null, icon("check")),
    h("div", null, h("b", {text: "Paket aktivdir"}), h("small", {text: "Hesabınız yeniləndi"})),
    h("button", {text: "Hesaba bax", on: {click: () => { closeChat(); go("home"); setTimeout(() => { const s = $("home"), el = $("mypacks");
      s.scrollBy({top: el.getBoundingClientRect().top - s.getBoundingClientRect().top - 180, behavior: "smooth"}); }, 120); }}})));
  if (d.event === "product" && d.card?.name)
    stack.append(h("button.btn.small.offer.act", {text: d.card.name + " üçün təklif al", on: {click: () => send(d.card.name + " aktiv et")}}));
  if (d.evidence?.length){
    for (const e of d.evidence) S.sources[e.id] = e;
    stack.append(srcLine(d.evidence.map(e => e.id)));
  }
  if (d.restart) stack.append(h("button.btn.small.offer", {on: {click: () => restart()}}, icon("refresh"), "Yeni söhbət aç"));
  if (TTS.on && d.reply) stack.append(listenButton(d.reply));
  if (d.trace_id) stack.append(whyPanel(d.trace_id));
  return h("div.msg.bot", null, mascot(), stack);
}
// Optional "Dinlə": the server reads a reply aloud (ElevenLabs). Shown only when the server has a key.
const TTS = {on: false, audio: null, btn: null, url: "", voice: ""};
async function ttsInit(){
  try {
    const r = await fetch("/ui/tts"), c = await r.json();
    if (!c.enabled || !c.voices?.length) return;
    const pick = $("voicePick"), saved = localStorage.getItem("dalga.voice");
    TTS.voice = c.voices.some(v => v.id === saved) ? saved : c.voices[0].id;
    const mark = () => { for (const b of pick.children){ const on = b.dataset.id === TTS.voice; b.classList.toggle("on", on); b.setAttribute("aria-checked", on); } };
    for (const v of c.voices){
      const sign = /qad|female|woman/i.test(v.label) ? "♀" : /ki[sş]i|male|man/i.test(v.label) ? "♂" : "";
      const kind = sign === "♀" ? ".f" : sign === "♂" ? ".m" : "";
      pick.append(h("button" + kind, {type: "button", role: "radio", "data-id": v.id, title: v.label + " səsi",
        on: {click: () => { TTS.voice = v.id; localStorage.setItem("dalga.voice", v.id); ttsStop(); mark(); }}},
        sign && h("i", {text: sign, "aria-hidden": "true"}), h("span", {text: v.label})));
    }
    mark();
    pick.hidden = false;
    TTS.on = true;
  } catch { /* no voice, the chat works the same */ }
}
function ttsStop(){
  if (TTS.audio){ TTS.audio.pause(); TTS.audio = null; }
  if (TTS.url){ URL.revokeObjectURL(TTS.url); TTS.url = ""; }
  if (TTS.btn){ TTS.btn.classList.remove("on", "wait"); TTS.btn.lastChild.textContent = "Dinlə"; TTS.btn.firstChild.replaceWith(icon("speaker")); TTS.btn = null; }
}
function listenButton(text){
  const b = h("button.listen", {type: "button", "aria-label": "Cavabı səsli dinlə"}, icon("speaker"), h("span", {text: "Dinlə"}));
  b.addEventListener("click", async () => {
    if (TTS.btn === b){ ttsStop(); return; }
    ttsStop();
    TTS.btn = b; b.classList.add("wait"); b.lastChild.textContent = "Hazırlanır…";
    try {
      const r = await fetch("/ui/tts", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({text, voice: TTS.voice})});
      if (!r.ok || TTS.btn !== b) throw new Error();
      TTS.url = URL.createObjectURL(await r.blob());
      TTS.audio = new Audio(TTS.url);
      TTS.audio.addEventListener("ended", ttsStop);
      b.classList.remove("wait"); b.classList.add("on"); b.lastChild.textContent = "Dayandır"; b.firstChild.replaceWith(icon("stop"));
      await TTS.audio.play();
    } catch {
      if (TTS.btn === b){ ttsStop(); b.lastChild.textContent = "Səs alınmadı"; setTimeout(() => { if (TTS.btn !== b) b.lastChild.textContent = "Dinlə"; }, 2500); }
    }
  });
  return b;
}
// F5: "Niyə bu cavab?" reads the internal audit line (intent, rule, checks, sources). Loaded on first open.
function whyPanel(id){
  const body = h("div.whybody", {text: "Yüklənir…"});
  const box = h("details.why", null, h("summary", {text: "Niyə bu cavab?"}), body);
  box.addEventListener("toggle", async () => {
    if (!box.open || box.dataset.done) return;
    try {
      const r = await fetch("/ui/trace/" + encodeURIComponent(id));
      if (!r.ok) throw Error("trace");
      const t = await r.json(), row = (k, v) => h("div.whyrow", null, h("span", {text: k}), h("b", {text: v}));
      body.replaceChildren(
        row("Niyyət", t.intent || "—"),
        row("Qayda", t.rule_fired || "—"),
        t.diag_checks?.length && row("Yoxlamalar", t.diag_checks.join(" · ")),
        row("Təklif", (t.offer_state_before || "none") + " → " + (t.offer_state_after || "none")
            + (t.activate_called ? " · /activate " + t.activate_status : "")),
        row("Vaxt", t.latency_ms + " ms"),
        h("div.whysrc", null, (t.sources || []).map(s => h("span.src", {title: s.title + ": " + s.text}, h("b", {text: s.id}), h("span", {text: s.title})))));
      box.dataset.done = "1";
    } catch { body.textContent = "İz tapılmadı."; }
  });
  return box;
}
function lock(on){
  S.busy = on;
  $("send").disabled = on;
  if ($("mic")) $("mic").disabled = on;
  $("chatReset").disabled = on;
  for (const b of document.querySelectorAll("#thread .act:not(.stale), .chip")) b.disabled = on;
}
function online(ok){
  $("status").textContent = ok ? "Sınaq rejimi · hesab xidməti qoşulub" : "Bağlantı yoxdur";
  $("status").className = "pill " + (ok ? "on" : "off");
  $("chatStatus").textContent = ok ? "Onlayn · sınaq rejimi" : "Bağlantı yoxdur";
  $("chatStatus").classList.toggle("off", !ok);
}
async function post(payload){
  const r = await fetch("/demo", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)});
  if (r.status === 429) throw Error("busy");
  if (!r.ok) throw Error("network");
  const d = await r.json();
  if (d.error) throw Error(d.error === "expired" ? "expired" : "start");
  return d;
}
function setAccount(a){
  if (!a) return;
  S.acc = a;
  renderAll();
}
function scrollToRow(row){
  requestAnimationFrame(() => {
    const log = $("log");
    log.scrollTop += row.getBoundingClientRect().top - log.getBoundingClientRect().top - 12;
  });
}
function grow(){
  const t = $("input");
  t.style.height = "auto";
  t.style.height = Math.min(t.scrollHeight, 120) + "px";
}
async function start(){
  if (S.busy) return;
  lock(true);
  S.handle = "";
  $("thread").replaceChildren();
  $("hello").hidden = false;
  try {
    const d = await post({fixture: S.fixture});
    S.handle = d.handle;
    S.plan = null;
    S.family = d.account.tariff_id.startsWith("PP") ? "Premium+" : "DigiMax";
    online(true);
    setAccount(d.account);
  } catch {
    online(false);
    toast("Sınaq hesabına qoşulmaq olmadı");
  } finally {
    lock(false);
    renderChips();
  }
}
async function restart(){
  closePage();
  await start();
  if (S.handle) toast(fixtureName() + " hesabı açıldı");
}
const wait = ms => new Promise(r => setTimeout(r, ms));
async function send(text){
  if (MIC.on) return;   // still listening: stop with 🎤 first, check the text, then send
  text = text.trim().slice(0, 300);   // same limit as the server (DEMO_MAX)
  if (S.busy || !text) return;
  if (!S.handle){ await start(); if (!S.handle) return; }
  for (const b of document.querySelectorAll("#thread .act")){ b.disabled = true; b.classList.add("stale"); }
  lock(true);
  $("hello").hidden = true;
  $("input").value = "";
  grow();
  const t0 = performance.now();
  const me = h("div.msg.me", null, h("div.bubble", {text}));
  const typing = h("div.msg.bot", {"aria-label": "Dalğa yazır"}, mascot(), h("div.stack", null, h("div.bubble.dots", null, h("i"), h("i"), h("i"))));
  $("thread").append(me);
  scrollToRow(me);
  // The engine answers in milliseconds; a short pause with a typing bubble reads like a person thinking.
  const think = 1500 + Math.min(700, text.length * 10) + Math.random() * 400;
  const shown = setTimeout(() => {
    $("thread").append(typing);
    $("chatStatus").textContent = "yazır…";
    scrollToRow(typing);
  }, 350);
  const quiet = () => {
    clearTimeout(shown);
    typing.remove();
    $("chatStatus").textContent = "Onlayn · sınaq rejimi";
  };
  try {
    const [d] = await Promise.all([post({message: text, handle: S.handle}), wait(think)]);
    quiet();
    online(true);
    setAccount(d.account);
    const row = answer(d);
    $("thread").append(row);
    if (d.event === "purchased") celebrate();
    if (MIC.voiceTurn && TTS.on){ const l = row.querySelector(".listen"); if (l) l.click(); }
  } catch (err) {
    await wait(Math.max(0, 900 - (performance.now() - t0)));
    quiet();
    const expired = err.message === "expired", busy = err.message === "busy";
    if (!expired && !busy) online(false);
    $("thread").append(answer({restart: !busy, reply: busy
      ? "Qısa müddətdə çox sorğu göndərildi. Bir dəqiqə gözləyib yenidən yazın."
      : expired
      ? "Söhbətin müddəti bitib. Yeni söhbət açın, hesab yenidən oxunacaq."
      : "Cavab alınmadı. Alışı təkrar göndərməyin: əvvəlcə hesabınızda paketin aktivləşib-aktivləşmədiyini yoxlayın."}));
  } finally {
    MIC.voiceTurn = false;
    lock(false);
    scrollToRow(me);
    if (innerWidth > 520 && isOpen("chat")) $("input").focus({preventScroll: true});
  }
}

/* ---------- Voice input. Demo UI only: /chat is unchanged. ---------- */
// Press 🎤, speak, press 🎤 again. The heard text goes into the message box and nothing is sent until the
// person presses send, so a misheard word can never become a message, let alone confirm a purchase.
// With an ElevenLabs key the server transcribes (Scribe, Azerbaijani); otherwise the browser's own
// recognition (Chrome/Edge, az-AZ) is used.
const MIC = {rec: null, on: false, voiceTurn: false, bySend: false, mode: "", media: null, chunks: [], timer: 0};
function micStatus(t){ $("chatStatus").textContent = t || "Onlayn · sınaq rejimi"; }
function micUi(on){
  const b = $("mic");
  MIC.on = on; b.classList.toggle("on", on);
  b.setAttribute("aria-label", on ? "Dinləməni dayandır" : "Səsli mesaj");
  $("send").disabled = on || S.busy;
}
function micFill(text){
  text = (text || "").trim();
  if (!text){ micStatus("Səs tanınmadı, yenidən cəhd edin"); return; }
  const box = $("input");
  box.value = (box.value.trim() ? box.value.trim() + " " : "") + text;
  box.value = box.value.slice(0, 300); grow();
  MIC.voiceTurn = true;
  micStatus("Eşitdiyimi yoxlayın və “Göndər” basın");
  box.focus({preventScroll: true});
}
async function micServerStart(){
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true}}); }
  catch { micStatus("Mikrofona icazə verilmədi"); return; }
  const type = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"].find(t => MediaRecorder.isTypeSupported(t)) || "";
  const rec = new MediaRecorder(stream, type ? {mimeType: type} : undefined);
  MIC.media = rec; MIC.chunks = [];
  rec.ondataavailable = e => { if (e.data.size) MIC.chunks.push(e.data); };
  rec.onstop = async () => {
    clearTimeout(MIC.timer);
    stream.getTracks().forEach(t => t.stop());
    micUi(false);
    const blob = new Blob(MIC.chunks, {type: (rec.mimeType || type || "audio/webm").split(";")[0]});
    if (blob.size < 1000){ micStatus("Səs çox qısa oldu, yenidən cəhd edin"); return; }
    micStatus("Səs mətnə çevrilir…");
    $("mic").disabled = true; $("send").disabled = true;
    try {
      const r = await fetch("/ui/stt", {method: "POST", headers: {"Content-Type": blob.type}, body: blob});
      if (!r.ok) throw new Error(String(r.status));
      micFill((await r.json()).text);
    } catch { micStatus("Səs tanınmadı, yenidən cəhd edin"); }
    finally { $("mic").disabled = S.busy; $("send").disabled = S.busy; }
  };
  rec.start(250);
  micUi(true);
  micStatus("Dinləyirəm… bitirəndə 🎤 yenidən basın");
  MIC.timer = setTimeout(() => { if (rec.state === "recording") rec.stop(); }, 60000);
}
function micBrowserStart(SR){
  const rec = new SR();
  rec.lang = "az-AZ"; rec.interimResults = true; rec.continuous = true; rec.maxAlternatives = 1;  // keeps listening through pauses
  const before = $("input").value.trim();
  let heard = "";
  rec.onresult = e => {
    heard = "";
    for (const r of e.results) heard += (heard ? " " : "") + r[0].transcript.trim();
    $("input").value = ((before ? before + " " : "") + heard).slice(0, 300); grow();
  };
  rec.onerror = e => micStatus(e.error === "not-allowed" ? "Mikrofona icazə verilmədi" : "Səs tanınmadı, yenidən cəhd edin");
  rec.onend = () => {
    micUi(false);
    if (MIC.bySend){ MIC.bySend = false; micStatus(S.busy ? "yazır…" : ""); return; }
    if (heard.trim()){ MIC.voiceTurn = true; micStatus("Eşitdiyimi yoxlayın və “Göndər” basın"); $("input").focus({preventScroll: true}); }
    else if (!/^(Mikrofon|Səs)/.test($("chatStatus").textContent)) micStatus("Səs tanınmadı, yenidən cəhd edin");
  };
  MIC.rec = rec;
  micUi(true);
  micStatus("Dinləyirəm… bitirəndə 🎤 yenidən basın");
  try { rec.start(); } catch { micUi(false); }
}
async function micInit(){
  const b = $("mic");
  if (!b) return;
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let server = false;
  try { server = !!(await (await fetch("/ui/tts")).json()).stt && !!window.MediaRecorder && !!navigator.mediaDevices; } catch {}
  MIC.mode = server ? "server" : SR ? "browser" : "";
  if (!MIC.mode) return;
  b.hidden = false;
  b.addEventListener("click", () => {
    if (MIC.on){
      if (MIC.mode === "server" && MIC.media?.state === "recording") MIC.media.stop();
      else if (MIC.rec) MIC.rec.stop();
      return;
    }
    if (S.busy) return;
    ttsStop();
    if (MIC.mode === "server") micServerStart(); else micBrowserStart(SR);
  });
}

/* ---------- Wiring ---------- */
function syncBar(){
  const el = isOpen("chat") ? null : isOpen("detail") ? $("detail").querySelector(".pscroll") : $(S.tab);
  document.querySelector(".statusbar").classList.toggle("solid", !!el && el.scrollTop > 36);
}
function clock(){
  const d = new Date();
  $("clock").textContent = String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}
async function boot(){
  $("fab").append(mascot());
  $("who").prepend(mascot());
  $("bigbot").append(mascot());
  for (const b of document.querySelectorAll(".tabs button")) b.addEventListener("click", () => go(b.dataset.go));
  $("fab").addEventListener("click", () => openChat());
  $("chatClose").addEventListener("click", closeChat);
  $("chatReset").addEventListener("click", () => { ttsStop(); restart(); });
  ttsInit();
  micInit();
  $("modal").addEventListener("click", e => { if (e.target === $("modal")) closeSheet(); });
  $("compose").addEventListener("submit", e => { e.preventDefault(); send($("input").value); });
  $("input").addEventListener("input", grow);
  $("input").addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing){ e.preventDefault(); send(e.target.value); }
  });
  document.addEventListener("keydown", e => {
    if (e.key !== "Escape") return;
    if (isOpen("modal")) closeSheet(); else if (isOpen("chat")) closeChat(); else closePage();
  });
  document.addEventListener("scroll", syncBar, true);
  gestures();
  clock();
  setInterval(clock, 15000);
  setOpen($("chat"), false);
  renderAll();
  try {
    const r = await fetch("/catalog");
    if (r.ok){
      S.cat = await r.json();
      for (const x of [...S.cat.plans, ...S.cat.packs, ...Object.values(S.cat.notes)]) S.sources[x.id] = x;
    }
  } catch {}
  renderAll();
  await start();
}
boot();
