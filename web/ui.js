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

const dec = n => String(Math.round(n * 100) / 100).replace(".", ",");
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
function label(text, more, act){
  return h("div.label", null, h("span", {text}), more && h("button", {on: {click: act}}, more, icon("next")));
}
function row(ic, k, v, tone = "", sub = ""){
  return h("div.r" + (tone ? "." + tone : ""), null, icon(ic),
    h("div.k", null, k, sub && h("small", {text: sub})), h("span.v", {text: v}));
}
function planRows(p){
  return h("div.rows", null,
    row("net", "İnternet", vol(p.mb)),
    row("call", "Ölkədaxili zənglər", group(p.minutes) + " dəq.", "violet"),
    row("sms", "Ölkədaxili SMS", group(p.sms) + " SMS", "teal"),
    p.extras.map(x => row(x.label === "Rominq" ? "plane" : x.label === "Yazışma" ? "bubble" : "heart",
      x.label, vol(x.mb), x.label === "Yazışma" ? "green" : "pink", x.detail)),
    row("cal", "İstifadə müddəti", p.days === 1 ? "1 gün" : p.days + " g."));
}
function banner(text, bad){
  return h("div.banner" + (bad ? ".bad" : ""), null, icon(bad ? "alert" : "info"), h("span", {text}));
}
function srcChip(id){
  // Code plus a short title, so the user sees what a source is about before opening it.
  const title = S.sources[id]?.title || "";
  const short = title.length > 26 ? title.slice(0, 25).trimEnd() + "…" : title;
  return h("button.src", {title, "aria-label": "Mənbə " + id + (title ? ": " + title : ""),
    on: {click: () => openSource(id)}}, h("b", {text: id}), short ? h("span", {text: short}) : null);
}
const srcLine = ids => h("div.srcline", null, ids.map(srcChip));

/* ---------- Home ---------- */
function bal(name, ic, q){
  const [whole, part] = q == null ? ["—", ""] : (q / 100).toFixed(2).split(".");
  return h("div.bal", null, h("small", null, icon(ic), name),
    h("strong", null, part ? whole + "," + part : whole, part && h("span", {text: "₼"})));
}
function usage(p){
  const left = Math.max(0, Math.round(p.mb * (100 - p.used) / 100));
  const fill = h("i");
  requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = (100 - p.used) + "%"; }));
  const [n, unit] = vol(left).split(" ");
  return h("div.card.usage", null,
    h("div.usage-top", null, icon("net"), h("span", {text: p.name + " əlavə internet"}), p.renew && h("em", {text: "Avtoyenilənir"})),
    h("div.bar" + (p.used >= 90 ? ".hot" : ""), {role: "img", "aria-label": p.used + "% istifadə olunub"}, fill),
    h("div.nums", null, h("strong", null, n, h("small", {text: unit + " qalıb"})),
      h("span", {text: p.used + "% işlənib · " + vol(p.mb)})));
}
function renderHome(){
  const a = S.acc, plan = a && planOf(a.tariff_id), blocked = a && a.line_status !== "active";
  const tiles = [["net", "Paket al", () => go("products", "net")], ["chart", "Xərc analizi", openCost],
    ["swap", "Müqayisə", () => ask("3 GB və 6 GB əlavə internet paketlərini müqayisə et.")],
    ["plane", "Rominq", () => go("roaming")]];
  $("home").replaceChildren(
    h("header.hero", null, waves(),
      h("div.top", null,
        h("button.linebtn", {"aria-label": "Sınaq hesabını dəyiş: " + fixtureName(), on: {click: openPicker}},
          h("small", {text: "Fakturasız xətt · sınaq"}), h("b", null, h("span", {text: fixtureName()}), icon("down"))),
        h("button.botbtn", {"aria-label": "Dalğa ilə danış", on: {click: () => openChat()}}, mascot())),
      h("div.balances", null, bal("Mobil balans", "sim", a?.mobile_q), bal("Pulqabı", "wallet", a?.wallet_q)),
      a && h("div.chipsrow", null,
        h("span.state" + (blocked ? ".bad" : ""), {text: blocked ? "Birtərəfli bağlı" : "İkitərəfli açıq"}),
        h("span.state" + (a.roaming_active ? "" : ".off"), {text: "Rominq " + (a.roaming_active ? "aktiv" : "deaktiv")}))),
    h("div.body", null,
      blocked && note("LINE-03") && banner(note("LINE-03").text, true),
      h("div.promo", null, h("i"), h("i"), h("i"),
        h("div", null, h("h3", {text: "Salam, mən Dalğa!"}), h("p", {text: "Paket, balans və rominq üzrə AI köməkçiniz"})),
        h("button.go", {text: "Mənimlə danış", on: {click: () => openChat()}}), mascot()),
      label("Cari tarif", "Bütün tariflər", () => go("products", "plans")),
      plan ? h("div.card.plan", null, h("h3", {text: plan.title}),
               h("div.tags", null, h("span.tag", {text: "Cari tarif"}), h("span.tag", {text: "Fakturasız xətt"})),
               planRows(plan),
               h("button.btn.small", {on: {click: () => go("products", "plans")}}, "Tarifi idarə et"))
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
    h("span.price", {text: short(p.price)}));
}
function plansView(){
  const a = S.acc, fam = S.family, plans = S.cat.plans.filter(p => p.family === fam);
  const sel = plans.find(p => p.id === S.plan) || plans.find(p => p.id === a?.tariff_id) || plans[0];
  S.plan = sel.id;
  const cur = a?.tariff_id;
  const famBtn = f => h("button" + (f === fam ? ".on" : ""), {"aria-pressed": String(f === fam), text: f,
    on: {click: () => { S.family = f; S.plan = null; renderProducts(); }}});
  return [
    h("div.seg", null, famBtn("DigiMax"), famBtn("Premium+")),
    h("div.family", {text: sel.title}),
    h("div.tags", null, h("span.tag", {text: "Fakturasız xətt"}), fam === "Premium+" && h("span.tag.gold", {text: "Premium"}),
      sel.id === cur && h("span.tag.green", {text: "Cari tarif"})),
    h("div.card", {id: "plancard"}, planRows(sel), srcLine([sel.id])),
    h("div.price-line", null, h("span", {text: "Ümumi qiymət"}), h("b", {text: short(sel.price) + " / " + (sel.days === 1 ? "gün" : sel.days + " gün")})),
    h("p.caps", {text: "SEÇİMİNİ ET"}),
    h("div.choices" + (plans.length === 2 ? ".two" : ""), null, plans.map(p =>
      h("button.choice" + (p.id === sel.id ? ".sel" : "") + (p.id === cur ? ".cur" : ""),
        {"aria-pressed": String(p.id === sel.id), "aria-label": p.title + ", " + short(p.price) + (p.id === cur ? ", cari tarif" : ""),
         on: {click: () => { S.plan = p.id; renderProducts(); }}},
        h("b", {text: p.title.replace(fam, "").trim()}), h("span", {text: short(p.price)})))),
    h("div.cta-inline", null,
      sel.id === cur ? h("button.btn", {disabled: true, text: "Cari tarif"})
        : h("button.btn", {on: {click: () => ask(sel.title + " tarifinə keçmək istəyirəm")}}, icon("spark"), "Keçid barədə soruş"),
      h("p.note", {text: "Tarifi Dalğa dəyişmir. Köməkçi keçid qaydasını və qoşulma kodunu mənbə ilə izah edir."}))
  ];
}
function renderProducts(){
  const seg = (k, t) => h("button" + (S.seg === k ? ".on" : ""), {role: "tab", "aria-selected": String(S.seg === k), text: t,
    on: {click: () => { S.seg = k; renderProducts(); }}});
  let body;
  if (!S.cat) body = [h("div.card.subtle", {text: "Kataloq yüklənir…"})];
  else if (S.seg === "plans") body = plansView();
  else {
    const own = new Set((S.acc?.packs || []).map(p => p.id));
    body = [label("Dalğa ilə aktivləşir"), S.cat.packs.filter(p => p.buy).map(p => packItem(p, own)),
      h("p.note", {text: "Alış söhbətdə qiymət və balans bölgüsü göstərildikdən sonra, yalnız təsdiqinizlə aparılır."}),
      label("Kodla qoşulan paketlər"), S.cat.packs.filter(p => !p.buy).map(p => packItem(p, own))];
  }
  $("products").replaceChildren(
    h("header.pagehead", null, waves(), h("h2.heading", {text: "Məhsullar"}),
      h("p.subtle", {text: "Əlavə internet paketləri və tariflər"}),
      h("div.seg", {role: "tablist"}, seg("net", "İnternet paketləri"), seg("plans", "Tariflər"))),
    h("div.body", null, body));
}
function openPack(id, keep){
  const p = S.cat.packs.find(x => x.id === id), a = S.acc, mine = a?.packs || [];
  const blocked = a && a.line_status !== "active", active = mine.find(x => x.id === id);
  const bigger = p.buy && mine.find(x => x.mb > p.mb);
  const page = $("detail"), top = page.scrollTop;
  if (!keep) S.back = document.activeElement;
  S.open = id;
  page.replaceChildren(
    h("header.hero", null, waves(),
      h("button.round", {"aria-label": "Geri", on: {click: closePage}}, icon("back")),
      h("h2.title", {text: p.label}),
      h("div.tags", null, h("span.tag", {text: "Avtoyenilənmə"}), !p.buy && h("span.tag.gold", {text: "Kodla qoşulur"}),
        active && h("span.tag.green", {text: "Aktiv"}))),
    h("div.body", null,
      blocked && note("LINE-03") && banner(note("LINE-03").text, true),
      !blocked && bigger && banner(bigger.used >= 95
        ? `${bigger.name} paketinizin ${bigger.used}%-i işlənib. Daha kiçik paket üçün 95% şərti ödənir.`
        : `${bigger.name} paketinizin ${bigger.used}%-i işlənib. Daha kiçik paket üçün ən azı 95% lazımdır.`, bigger.used < 95),
      h("div.card", null, h("div.rows", null, row("net", "İnternet", p.label),
        row("cal", "İstifadə müddəti", p.days === 1 ? "24 saat" : p.days + " g."),
        row("renew", "Yenilənir", "Avtomatik olaraq", "violet"))),
      h("div.card.helpcard", null, h("h4", {text: p.title}), h("p.kbtext", {text: p.text}), srcLine([p.id])),
      h("div.card.helpcard", null, h("h4", {text: "Əlavə sualın var?"}),
        h("p.subtle", {text: "Dalğa paketin şərtlərini, balans bölgüsünü və yenilənməni izah edir."}),
        h("button.btn.ghost", {on: {click: () => ask(p.label + " paketi haqqında məlumat ver")}}, icon("spark"), "Dalğa ilə danış"))),
    h("div.cta", null,
      p.buy ? h("button.btn", {on: {click: () => ask(p.label + " əlavə internet paketini almaq istəyirəm")}}, "Dalğa ilə al · " + azn(p.price))
            : h("button.btn", {on: {click: () => ask(p.label + " paketini necə ala bilərəm?")}}, "Necə qoşulum?"),
      h("p.note", {text: p.buy ? "Ödəniş söhbətdə yalnız təsdiqinizdən sonra aparılır."
                               : "Bu paketi Dalğa aktivləşdirmir. Qoşulma kodu mənbədə göstərilib."})));
  setOpen(page, true);
  page.scrollTop = keep ? top : 0;
  if (!keep) setTimeout(() => page.querySelector(".round")?.focus({preventScroll: true}), 60);
}
function closePage(){
  if (!S.open) return;
  S.open = null;
  setOpen($("detail"), false);
  S.back?.focus?.({preventScroll: true});
}

/* ---------- Roaming and More ---------- */
function renderRoaming(){
  const a = S.acc, asks = [["net", "Xaricdə şəbəkəyə qoşula bilmirəm", "Xaricdə şəbəkəyə qoşula bilmirəm. Nə edim?"],
    ["sms", "Xaricdə SMS gəlmir", "Xaricdə SMS gəlmir"], ["wallet", "Rominqdə balansı yoxlamaq", "Rominqdə balansı necə yoxlayım?"]];
  const guide = (k, i) => { const n = note(k); return h("details.acc", null,
    h("summary", null, h("span.n", {text: String(i + 1)}), h("span", {text: n.title}), icon("down")),
    h("p", {text: n.text}), srcChip(k)); };
  $("roaming").replaceChildren(
    h("header.pagehead", null, waves(), h("h2.heading", {text: "Rominq"}), h("p.subtle", {text: "Səfərdən əvvəl və xaricdə"}),
      h("div.roam", null, h("span.ic", null, icon("plane")),
        h("div", null, h("b", {text: "Rominq xidməti"}), h("small", {text: "Hesab məlumatına görə"})),
        a && h("span.state" + (a.roaming_active ? "" : ".off"), {text: a.roaming_active ? "Aktiv" : "Deaktiv"}))),
    h("div.body", null, !S.cat ? h("div.card.subtle", {text: "Yüklənir…"}) : [
      a && !a.roaming_active && banner("Hesabda rominq deaktivdir. " + note("ROAM-01").text.split(". ")[0] + ".", false),
      label("Bələdçi"), ["ROAM-01", "ROAM-02", "ROAM-03", "ROAM-04", "ROAM-05"].map(guide),
      label("Ölkələr üzrə qiymətlər"), h("div.card", null, h("p.kbtext", {text: note("ROAM-06").text}), srcLine(["ROAM-06"])),
      label("Problem var?"),
      h("div.asks", null, asks.map(([ic, t, m]) => h("button.ask", {on: {click: () => ask(m)}}, icon(ic), t, icon("next"))))]));
}
function renderMore(){
  const item = (ic, t, sub, f) => h("button.item", {on: {click: f}}, icon(ic), h("span", null, t, sub && h("small", {text: sub})), icon("next"));
  $("more").replaceChildren(
    h("header.pagehead", null, waves(), h("h2.heading", {text: "Daha çox"}),
      h("button.profile", {on: {click: openPicker}}, h("span.avatar", null, icon("user")),
        h("span", null, h("b", {text: "Sınaq abunəçisi"}), h("small", {text: fixtureName()})), icon("next"))),
    h("div.body", null,
      label("Hesab"),
      h("div.list", null,
        item("sim", "Sınaq hesabını dəyiş", FIXTURES.length + " hazır ssenari", openPicker),
        item("chart", "Xərc analizi", "Balansdan tutulan məbləği araşdır", openCost),
        item("refresh", "Yeni söhbət", "Söhbət və açıq təklif sıfırlanır", () => restart())),
      label("Dəstək"),
      h("div.list", null,
        item("spark", "Dalğa ilə danış", "Azərbaycan dilində köməkçi", () => openChat()),
        item("book", "Bilik bazası", S.cat ? S.cat.sections + " bölmə · versiya " + S.cat.version : "", openKb)),
      label("Təhlükəsizlik"),
      h("div.card", null, h("p.kbtext", {text: "Bu sınaq rejimidir, real ödəniş aparılmır. Dalğa kart nömrəsi, şəxsiyyət vəsiqəsi, şifrə və ya təsdiq kodu istəmir. Hər alış qiymət və balans bölgüsü göstərildikdən sonra yalnız sizin təsdiqinizlə aparılır."})),
      h("p.version", {text: "Dalğa 1.0 · HackProp 2026"})));
}
function renderAll(){
  renderHome(); renderProducts(); renderRoaming(); renderMore(); renderChips();
  if (S.open) openPack(S.open, true);
}

/* ---------- Navigation, overlays, sheets ---------- */
function go(tab, seg){
  if (seg){ S.seg = seg; renderProducts(); }
  closePage();
  S.tab = tab;
  for (const s of document.querySelectorAll(".screen")) s.classList.toggle("on", s.id === tab);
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
  $("sheet").replaceChildren(...kids.flat(Infinity));
  $("sheet").parentElement.scrollTop = 0;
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
  const box = h("div.confetti", {"aria-hidden": "true"}), colors = ["#8a6cff", "#ff8ad8", "#4f6bff", "#3ccf8e", "#ffd36b", "#b8f2ea"];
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
  return h("div.msg.bot", null, mascot(), stack);
}
function lock(on){
  S.busy = on;
  $("send").disabled = on;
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
async function send(text){
  text = text.trim();
  if (S.busy || !text) return;
  if (!S.handle){ await start(); if (!S.handle) return; }
  for (const b of document.querySelectorAll("#thread .act")){ b.disabled = true; b.classList.add("stale"); }
  lock(true);
  $("hello").hidden = true;
  $("input").value = "";
  grow();
  const me = h("div.msg.me", null, h("div.bubble", {text}));
  const typing = h("div.msg.bot", {"aria-label": "Dalğa yazır"}, mascot(), h("div.stack", null, h("div.bubble.dots", null, h("i"), h("i"), h("i"))));
  $("thread").append(me, typing);
  scrollToRow(me);
  try {
    const d = await post({message: text, handle: S.handle});
    typing.remove();
    online(true);
    setAccount(d.account);
    $("thread").append(answer(d));
    if (d.event === "purchased") celebrate();
  } catch (err) {
    typing.remove();
    const expired = err.message === "expired";
    if (!expired) online(false);
    $("thread").append(answer({restart: true, reply: expired
      ? "Söhbətin müddəti bitib. Yeni söhbət açın, hesab yenidən oxunacaq."
      : "Cavab alınmadı. Alışı təkrar göndərməyin: əvvəlcə hesabınızda paketin aktivləşib-aktivləşmədiyini yoxlayın."}));
  } finally {
    lock(false);
    scrollToRow(me);
    if (innerWidth > 520 && isOpen("chat")) $("input").focus({preventScroll: true});
  }
}

/* ---------- Wiring ---------- */
function syncBar(){
  const el = isOpen("chat") ? null : isOpen("detail") ? $("detail") : $(S.tab);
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
  $("chatReset").addEventListener("click", () => restart());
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
