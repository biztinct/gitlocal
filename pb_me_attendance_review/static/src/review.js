const paths = {
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  users:
    '<circle cx="9" cy="8" r="3.5"/><path d="M2 20v-2q0-4 5-4h4q5 0 5 4v2M16 5a3.5 3.5 0 0 1 0 6.5M18 14q4 1 4 5v1"/>',
  calendar:
    '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4M17 3v4M3 10h18M8 14h1M13 14h1M8 17h1"/>',
  search: '<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  left: '<path d="m15 6-6 6 6 6"/>',
  right: '<path d="m9 6 6 6-6 6"/>',
  arrow: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  back: '<path d="M20 12H4m6-6-6 6 6 6"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.6 2.6 0 1 1 4 2.2q-1.5.7-1.5 2M12 17h.01"/>',
  globe:
    '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
  done: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  filter:
    '<path d="M3 7h4m4 0h10M3 17h10m4 0h4"/><circle cx="9" cy="7" r="2"/><circle cx="15" cy="17" r="2"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5"/>',
  moon: '<path d="M20.8 14A9 9 0 0 1 10 3a9 9 0 1 0 10.8 11Z"/>',
  msg: '<path d="M21 14a4 4 0 0 1-4 4H9l-6 3V6a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3Z"/><path d="M8 9h8m-8 4h5"/>',
  multi:
    '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="m8 12 3 3 5-6"/>',
  history: '<path d="M3 10a9 9 0 1 1 1 7M3 4v6h6M12 7v5l3 2"/>',
  inbox:
    '<path d="m3 13 4-9h10l4 9v6a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1zM3 13h5l2 3h4l2-3h5"/>',
  lock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v3"/>',
  edit: '<path d="m4 16 13-13 4 4-13 13-5 1zM14 6l4 4"/>',
  home: '<path d="M3 10 12 3l9 7v10H15v-7H9v7H3Z"/>',
  refresh: '<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>',
  undo: '<path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 16v-4M12 8h.01"/>',
  alert: '<circle cx="12" cy="12" r="9"/><path d="M12 8v4M12 16h.01"/>',
  list: '<path d="M3 12h.01M3 18h.01M3 6h.01M8 12h13M8 18h13M8 6h13"/>',
  grid: '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/>',
  leave: '<path d="M22 12a10.06 10.06 0 0 0-20 0Z"/><path d="M12 12v8a2 2 0 0 0 4 0"/><path d="M12 2v1"/>',
  send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
};
const $ = (s) => document.querySelector(s),
  ico = (k, n = 17) =>
    '<svg aria-hidden="true" viewBox="0 0 24 24" width="' +
    n +
    '" height="' +
    n +
    '" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" fill="none">' +
    paths[k] +
    "</svg>",
  esc = (s) =>
    String(s ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
const pageLanguage = document.documentElement.lang.split(/[-_]/)[0];
let language = ["vi", "id"].includes(pageLanguage) ? pageLanguage : "en";
const locale = () => ({ vi: "vi-VN", id: "id-ID", en: "en-GB" })[language];
let team = -1,
  from = "",
  to = "",
  tab = 3,
  id = 0,
  q = "",
  filter = "",
  filterOpen = false,
  batch = false,
  selection = [],
  mobile = false,
  edit = {},
  records = [],
  timer;
const t = (en, vi, ind) => (language === "vi" ? vi : language === "id" ? ind : en),
  tabs = () => [
    t("To review", "Cần xem", "Perlu ditinjau"),
    t("Waiting", "Đang chờ", "Menunggu"),
    t("Reviewed", "Đã xem", "Ditinjau"),
  ],
  issues = () => ({
    unassigned: t("Check shift", "Kiểm tra ca", "Periksa sif"),
    shift: t("Check the shift", "Kiểm tra ca làm", "Periksa sif"),
    absent: t("No punches", "Chưa chấm công", "Tidak ada catatan absensi"),
    missing: t("Check punches", "Kiểm tra giờ", "Periksa absensi"),
    night: t("Check the night shift", "Kiểm tra ca đêm", "Periksa sif malam"),
    ot: t("Check overtime", "Kiểm tra tăng ca", "Periksa lembur"),
    double: t("Two clock-outs", "Hai lần chấm giờ ra", "Dua catatan absen pulang"),
    draft: t("Unpublished shift", "Ca chưa công bố", "Sif belum diterbitkan"),
    locked: t("Day locked", "Ngày đã khóa", "Hari dikunci"),
    overlap: t("Shifts overlap", "Hai ca trùng giờ", "Jadwal sif bertumpang tindih"),
  });
const colors = {
  missing: "#d75777",
  night: "#7a6bd1",
  ot: "#22968c",
  double: "#4780cf",
  locked: "#73849a",
  overlap: "#9f63b5",
};
const pad = (x) => ("0" + x).slice(-2),
  mins = (s) => Number(s.slice(0, 2)) * 60 + Number(s.slice(3, 5)),
  time = (n) => pad(Math.floor(n / 60) % 24) + ":" + pad(n % 60),
  dur = (n) =>
    (
      (Math.floor(n / 60) || !n ? Math.floor(n / 60) + t(" h", " giờ", " jam") : "") +
      (n % 60 ? " " + (n % 60) + t(" min", " phút", " mnt") : "")
    ).trim();
// Writing a date in words is slow and a month's calendar asks for the same 31
// dates thousands of times, so each one is kept.
const dateKept = new Map();
const date = (d, full = false) => {
    const key = (language) + full + d;
    if (!dateKept.has(key))
      dateKept.set(
        key,
        new Date(d + "T12:00:00").toLocaleDateString(locale(), {
          day: "numeric",
          month: "short",
          ...(full ? { weekday: "short", year: "numeric" } : {}),
        }),
      );
    return dateKept.get(key);
  },
  period = () =>
    modeOf(from, to) === "month" ? fullMonth(from) : interval(from, to);
const tabName = () => tabs()[tab === 3 ? 0 : tab],
  allowed = () => teams(),
  who = () =>
    team === -1
      ? hr()
        ? t("All teams", "Tất cả nhóm", "Semua tim")
        : t("My teams", "Nhóm của tôi", "tim saya")
      : teams()[team],
  scope = () =>
    records.filter(
      (r) => (team < 0 || team === r.dep) && r.date >= from && r.date <= to,
    ),
  norm = (s) =>
    s
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/đ/g, "d"),
  list = () =>
    scope().filter(
      (r) =>
        r.status === tab &&
        (!filter || r.k === filter) &&
        norm(r.name + " " + r.code + " " + teams()[r.dep]).includes(
          norm(q.trim()),
        ),
    ),
  cur = () => byId.get(id),
  hr = () => session.admin;
const avatar = (name, i) =>
    '<span class="avatar a' +
    ([...name].reduce((n, c) => n + c.codePointAt(0), 0) % 6) +
    '">' +
    esc(
      name
        .split(" ")
        .filter(Boolean)
        .map((w) => w[0])
        .filter((x, j, a) => j === 0 || j === a.length - 1)
        .join(""),
    ) +
    "</span>",
  btn = (label, act, cl = "btn", ic = "", tail = "", title = "") =>
    '<button type="button" class="' +
    cl +
    '" onclick="' +
    act +
    '" ' +
    (title ? 'aria-label="' + title + '" title="' + title + '"' : "") +
    ">" +
    (ic ? ico(ic) : "") +
    label +
    (tail ? ico(tail, 15) : "") +
    "</button>";
function resetList(clear = true) {
  resetSheet();
  if (clear) {
    filter = "";
    q = "";
  }
  batch = filterOpen = mobile = false;
  selection = [];
  id = list()[0]?.id ?? -1;
  resetEdit();
  render();
}
// The board (tab 3) and the review lists (tabs 0-2) keep their own period.
// The board opens on today; a list opens on the month of its first open day.
let boardPeriod = null,
  listPeriod = null,
  dayAnchor = null; // the single day chosen last, so Week/Month -> Day can return to it
// A friendly time-zone label from the browser, e.g. "Indochina Time (UTC+7)".
function zoneLabel(tz) {
  if (!tz) return "";
  try {
    const part = (style) =>
      new Intl.DateTimeFormat(language, { timeZone: tz, timeZoneName: style })
        .formatToParts(new Date())
        .find((p) => p.type === "timeZoneName")?.value || "";
    const name = part("longGeneric"),
      off = part("shortOffset").replace("GMT", "UTC");
    return name && name !== part("shortOffset") ? `${name} (${off})` : off;
  } catch {
    return "";
  }
}
// "2026-12-17 07:50:00" -> "07:50", with the date only when it is not the day shown.
const niceTimes = (text, day) =>
  String(text || "").replace(/(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})(:\d{2})?/g, (m, d, hm) =>
    hm + (d !== day ? " (" + date(d) + ")" : ""),
  );
const today = () => session.today,
  firstOpenMonth = () => {
    const start = records.find((r) => !r.status)?.date || today();
    return [firstM(start), lastM(start)];
  };
function go(n) {
  const wasBoard = tab === 3,
    toBoard = n === 3;
  if (wasBoard !== toBoard) {
    if (wasBoard) boardPeriod = [from, to];
    else listPeriod = [from, to];
    [from, to] = toBoard
      ? boardPeriod || [today(), today()]
      : listPeriod || firstOpenMonth();
    periodMode = "";
  }
  tab = n;
  resetList();
}
const tabOrder = [3, 0, 1, 2];
function tabCounts() {
  const board = tab === 3,
    // On the board, the list tabs count the period they will open with.
    [la, lb] = board ? listPeriod || firstOpenMonth() : [from, to],
    counted = board
      ? records.filter((r) => (team < 0 || team === r.dep) && r.date >= la && r.date <= lb)
      : scope();
  return tabs().map((_, i) => counted.filter((r) => r.status === i).length);
}
// After a save in the drawer the page behind it keeps its place; only the
// tab counters change.
function updateTabCounts() {
  const counts = tabCounts();
  document.querySelectorAll("#main .box.tabs .tab").forEach((b, j) => {
    const i = tabOrder[j],
      em = b.querySelector("em");
    if (em && i !== 3) em.textContent = counts[i];
  });
}
function tabButton(i, counts) {
  const label = i === 3 ? t("Timesheets", "Bảng công", "Lembar waktu") : tabs()[i];
  return `<button aria-pressed="${i === tab}" class="tab ${i === tab ? "on" : ""}" onclick="go(${i})">${ico(["inbox", "msg", "done", "multi"][i], 18)}${label}${i === 3 ? "" : "<em>" + counts[i] + "</em>"}</button>`;
}
function render() {
  document.documentElement.lang = language;
  document.title = t("Attendance review", "Duyệt chấm công", "Tinjau absensi") + " · My Payobook";
  $("#header").innerHTML =
    `<div class="shell between"><div class="logo"><span class="brand">P</span>My Payobook<span class="org">${esc(session.company)}</span></div><div class="row">${btn('<span class="guideText">' + t("Quick guide", "Hướng dẫn", "Panduan singkat") + "</span>", "guide()", "plain", "help", "", t("Quick guide", "Hướng dẫn", "Panduan singkat"))}<select class="plain" aria-label="${t("Language", "Ngôn ngữ", "Bahasa")}" onchange="language=this.value;render()">${Object.entries({ en: "English", vi: "Tiếng Việt", id: "Indonesia" }).map(([code, label]) => `<option value="${code}" ${code === language ? "selected" : ""}>${label}</option>`).join("")}</select><span class="split"></span><div class="profile">${avatar(session.user, 0)}<span>${esc(session.user)}<small>${hr() ? t("Attendance manager", "Quản lý chấm công", "Manajer absensi") : t("Team manager", "Quản lý nhóm", "Manajer tim")}</small></span></div></div></div>`;
  const all = scope(),
    board = tab === 3,
    counts = tabCounts();
  $("#main").className = "shell" + (mobile && !board ? " showcase" : "");
  $("#main").innerHTML =
    `<div class="crumb row">${ico("home", 15)} ${ico("right", 13)} <a href="/my">${t("Home", "Trang chủ", "Beranda")}</a>${hr() ? "" : ' / <a href="/my/team">' + t("My team", "Nhóm của tôi", "Tim saya") + "</a>"}${ico("right", 13)}<span class="v">${t("Attendance review", "Duyệt chấm công", "Tinjau absensi")}</span></div>
 <div class="heading"><h1>${t("Attendance review", "Duyệt chấm công", "Tinjau absensi")}</h1><p class="muted sub">${esc(periodLabel())} · ${who()}</p></div>
 ${filterRow()}
 <div class="box tabs">${tabOrder.map((i) => tabButton(i, counts)).join("")}
 <button class="tab shift-tab" onclick="manageDays()">${ico('grid',18)}${t('Shifts','Ca làm', "Sif")}<strong id="dayrequests">${dayIndex?.waiting.length || ""}</strong></button>
 ${board ? "" : `<div class="row meter"><svg width="34" height="34" viewBox="0 0 36 36"><circle cx="18" cy="18" r="14" fill="none" stroke="#e8eaf4" stroke-width="4"/><circle cx="18" cy="18" r="14" fill="none" stroke="#168879" stroke-width="4" pathLength="100" stroke-linecap="round" stroke-dasharray="${all.length ? (100 * counts[2]) / all.length : 0} 100"/></svg><span><b>${counts[2]} ${t("of", "/", "dari")} ${all.length}</b> <span class="muted">${t("days reviewed", "ngày đã xem", "hari ditinjau")}</span></span></div>`}</div>
 ${
   board
     ? '<div id="backlog">' + backlog() + '</div><div id="boardwrap"></div>'
     : `<div class="mobile between">${btn(t("Back to list", "Về danh sách", "Kembali ke daftar"), "mobile=false;render()", "plain", "back")}<span class="muted small">${list().findIndex((r) => r.id === id) + 1} / ${list().length}</span></div>
 <div class="workspace"><aside><div class="box inbox"><div class="tools row"><span class="grow muted small">${t("Filter by issue", "Lọc theo vấn đề", "Filter berdasarkan masalah")}</span>${btn("", "filterOpen=!filterOpen;drawList()", "btn " + (filter || filterOpen ? "active" : ""), "filter", "", t("Filter by issue", "Lọc theo vấn đề", "Filter berdasarkan masalah"))}</div><div id="filters"></div><div id="listtop"></div><div id="list" class="list"></div><div id="bulk"></div></div>
<div class="aside row">${btn(t("Refresh list", "Tải lại", "Segarkan daftar"), "loadDays()", "muted", "history")}</div></aside>
 <section id="detail" class="box detail"></section></div>`
 }`;
  saveView();
  if (board) {
    showBoard();
    return;
  }
  drawList();
  drawDetail();
}
/* ---------- filter row: date box, Day | Week | Month, team, search ---------- */
const mode = () => periodMode || modeOf(from, to);
function periodLabel() {
  const m = mode();
  if (from === to) return date(from, true);
  if (m === "month") return fullMonth(from);
  return interval(from, to);
}
function filterRow() {
  const m = modeOf(from, to),
    isToday = from === to && from === today();
  const seg = [
    ["day", t("Day", "Ngày", "Hari")],
    ["week", t("Week", "Tuần", "minggu")],
    ["month", t("Month", "Tháng", "Bulan")],
  ]
    .map(
      ([k, l]) =>
        `<button type="button" aria-pressed="${m === k}" class="${m === k ? "on" : ""}" onclick="setMode('${k}')">${l}</button>`,
    )
    .join("");
  return `<div class="box fbar" role="search" aria-label="${t("Choose what to show", "Chọn nội dung hiển thị", "Pilih apa yang ingin ditampilkan")}">
 <div class="datebox" role="group" aria-label="${t("Date", "Ngày", "Tanggal")}">
  ${btn("", "stepPeriod(-1)", "nav", "left", "", t("Earlier", "Trước", "Sebelumnya"))}
  <button type="button" class="lab" id="datebtn" aria-haspopup="dialog" onclick="dates()">${ico("calendar", 17)}<span>${esc(periodLabel())}</span>${isToday ? '<span class="todaytag">' + t("Today", "Hôm nay", "Hari ini") + "</span>" : ""}${ico("down", 15)}</button>
  ${btn("", "stepPeriod(1)", "nav", "right", "", t("Later", "Sau", "Nanti"))}
 </div>
 <div class="seg" role="group" aria-label="${t("Show", "Hiển thị", "Tampilkan")}">${seg}</div>
 ${btn("<span>" + who() + "</span>", "teamPicker()", "ctl", "users", "down", t("Choose a team", "Chọn nhóm", "Pilih tim"))}
 <label class="search">${ico("search")}<input type="search" id="query" aria-label="${t("Find an employee", "Tìm nhân viên", "Temukan seorang karyawan")}" placeholder="${t("Search name, ID or team", "Tìm tên, mã hoặc nhóm", "Cari nama, ID atau tim")}" value="${esc(q)}" oninput="search(this.value)"></label>
 <span id="resetslot">${resetButton()}</span>
</div>`;
}
const isDefault = () =>
  from === today() &&
  to === today() &&
  team === -1 &&
  !q.trim() &&
  sheetMode === "all" &&
  !repeatKey &&
  !filter;
const resetButton = () =>
  isDefault()
    ? ""
    : btn(t("Back to today", "Về hôm nay", "Kembali ke hari ini"), "backToday()", "clear");
function updateReset() {
  const slot = $("#resetslot");
  if (slot) slot.innerHTML = resetButton();
}
function backToday() {
  team = -1;
  q = filter = "";
  periodMode = "";
  sheetView = "cal";
  setDates(today(), today());
}
function setMode(m) {
  const inside = (d) => d && from <= d && d <= to;
  const anchor = inside(dayAnchor) ? dayAnchor : inside(today()) ? today() : from;
  const [a, b] =
    m === "day"
      ? [anchor, anchor]
      : m === "week"
        ? [mon(anchor), plus(mon(anchor), 6)]
        : [firstM(anchor), lastM(anchor)];
  periodMode = m;
  sheetView = "cal";
  setDates(a, b);
}
function stepPeriod(dir) {
  const m = mode();
  let a, b;
  if (m === "month" || (from === firstM(from) && to === lastM(from))) {
    a = jumpM(from, dir);
    b = lastM(a);
  } else {
    const n = Math.round((calDate(to) - calDate(from)) / 86400000) + 1;
    a = plus(from, dir * n);
    b = plus(to, dir * n);
  }
  setDates(a, b);
}
function setDay(k) {
  periodMode = "day";
  setDates(k, k);
}
function search(v) {
  q = v;
  updateReset();
  if (tab === 3) {
    selectedDays.clear();
    sheetLimit = 50;
    drawBoard();
    return;
  }
  id = list()[0]?.id ?? -1;
  selection = [];
  batch = false;
  resetEdit();
  drawList();
  drawDetail();
}
function drawList() {
  const data = list(),
    aa = scope().filter((r) => r.status === tab);
  $("#filters").innerHTML = filterOpen
    ? '<div class="filters">' +
      ["", ...new Set(aa.map((r) => r.k))]
        .map((k) =>
          btn(
            (issues()[k] || t("All issues", "Tất cả vấn đề", "Semua masalah")) +
              "<span>" +
              aa.filter((r) => !k || r.k === k).length +
              "</span>",
            "filter='" + k + "';resetList(false)",
            filter === k ? "on" : "",
          ),
        )
        .join("") +
      "</div>"
    : "";
  $("#listtop").innerHTML =
    `<div class="between listtop"><span class="muted">${filter ? btn(issues()[filter], "filter='';resetList(false)", "v", "", "close") : data.length + t(data.length === 1 ? " day" : " days", " ngày", " hari")}</span>${tab === 0 && data.some(canBatch) ? btn(batch ? t("Cancel", "Hủy", "Batal") : t("Select several", "Chọn nhiều", "Pilih beberapa"), "batch=!batch;selection=[];drawList();drawDetail()", "", batch ? "close" : "multi") : ""}</div>` +
    (batch
      ? '<div class="bulkbar">' +
        t(
          "Choose up to 20 days. Check the times before saving.",
          "Chỉ chọn ca ngày đã xác minh. Kiểm tra giờ của từng người.", "Pilih hingga 20 hari. Periksa waktu sebelum menyimpan.",
        ) +
        "</div>"
      : "");
  $("#list").innerHTML =
    data
      .filter((r) => !batch || canBatch(r))
      .map(
        (r) =>
          `<button class="item ${(batch ? selection.includes(r.id) : id === r.id) ? "sel" : ""} ${batch ? "marked" : ""}" onclick="pick(${r.id})" aria-pressed="${batch ? selection.includes(r.id) : id === r.id}">${batch ? '<span class="tick">' + (selection.includes(r.id) ? ico("check", 15) : "") + "</span>" : avatar(r.name, r.id)}<span class="grow"><span class="between"><strong>${r.name}</strong><span class="date">${date(r.date)}</span></span><span class="reason"><i class="dot" style="--dot:${tab === 2 ? "#178678" : tab === 1 ? "#7864ca" : colors[r.k] || "#de8b1c"}"></i>${batch ? teams()[r.dep] : tab === 2 ? tabs()[2] : r.lv === "wait" ? t("Leave request sent", "Đã gửi đơn nghỉ", "Permintaan cuti terkirim") : issues()[r.k]}</span></span></button>`,
      )
      .join("") ||
    `<div class="empty">${ico("search", 25)}<h3>${t("No days here", "Không có ngày nào", "Tidak ada hari di sini")}</h3>${btn(t("Choose dates", "Chọn ngày", "Pilih tanggal"), "dates()", "btn")}</div>`;
  $("#bulk").innerHTML = batch
    ? '<div class="bulkbar">' +
      btn(
        t("Check selection", "Xem lại", "Periksa pilihan") + " (" + selection.length + ")",
        "reviewBatch()",
        "btn primary full",
        "",
        "right",
      ) +
      "</div>"
    : "";
}
function pick(i) {
  if (batch) {
    selection = selection.includes(i)
      ? selection.filter((x) => x !== i)
      : [...selection, i];
    drawList();
    drawDetail();
    return;
  }
  id = i;
  mobile = true;
  resetEdit();
  render();
  if (matchMedia("(max-width:820px)").matches) window.scrollTo(0, 0);
  else $("#list .sel")?.scrollIntoView({ block: "nearest" });
}
function move(dir = 1) {
  const arr = navList();
  if (drawerOpen) {
    const next = arr[arr.findIndex((r) => r.id === id) + dir];
    if (next) openDrawer(next.id);
    return;
  }
  if (arr.length)
    pick(
      arr[(arr.findIndex((r) => r.id === id) + dir + arr.length) % arr.length]
        .id,
    );
}
function results(c, custom) {
  return c
    ? `<div class="results"><span class="row">${ico("clock", 16)}${t("Normal", "Giờ thường", "Reguler")} <b>${dur(c.normal)}</b></span><i class="divider"></i><span class="row">${t("Overtime to request", "Đề nghị tăng ca", "Lembur yang diajukan")} <b class="green">${dur(custom ?? c.overtime)}</b></span><i class="divider"></i><span class="row">${t("Unpaid break", "Nghỉ không lương", "Istirahat yang tidak dibayar")} <b>${dur(c.breaks)}</b></span></div>`
    : "";
}
function dialog(title, body) {
  $("#modal").classList.remove("timeSheet", "calendar", "wide");
  const d = $("#modal");
  d.innerHTML =
    '<div class="dialoghead between"><h2 id="dialogtitle">' +
    title +
    "</h2>" +
    btn("", "closeD()", "icon", "close", "", t("Close", "Đóng", "Tutup")) +
    '</div><div class="dialogbody">' +
    body +
    '<div role="alert" id="warn" class="error"></div></div>';
  if (!d.open) d.showModal();
}
function closeD() {
  $("#modal").close();
}
const opt = (label, sub, fn, on = false) =>
  btn(
    "<span>" + label + (sub ? "<small>" + sub + "</small>" : "") + "</span>",
    fn,
    "option " + (on ? "on" : ""),
    "",
    on ? "done" : "right",
  );
function teamPicker() {
  dialog(
    t("Choose a team", "Chọn nhóm", "Pilih tim"),
    [
      hr() ? t("All teams", "Tất cả nhóm", "Semua tim") : t("My teams", "Nhóm của tôi", "tim saya"),
      ...allowed(),
    ]
      .map((s, i) =>
        opt(s, "", "team=" + (i - 1) + ";closeD();resetList()", team === i - 1),
      )
      .join(""),
  );
}
let cal,
  periodMode = "";
const calDate = (k) => new Date(k + "T12:00:00Z"),
  keyOf = (d) => d.toISOString().slice(0, 10),
  plus = (k, n) => keyOf(new Date(calDate(k).getTime() + 86400000 * n)),
  firstM = (k) => k.slice(0, 7) + "-01",
  jumpM = (k, n) => {
    let d = calDate(firstM(k));
    d.setUTCMonth(d.getUTCMonth() + n);
    return keyOf(d);
  },
  lastM = (k) => plus(jumpM(k, 1), -1),
  mon = (k) => plus(k, -((calDate(k).getUTCDay() + 6) % 7));
const pretty = (k, month = "short", year = true, day = true) =>
  calDate(k).toLocaleDateString(locale(), {
    timeZone: "UTC",
    month,
    ...(year ? { year: "numeric" } : {}),
    ...(day ? { day: "numeric" } : {}),
  });
const fullMonth = (k) => pretty(k, "long", true, false),
  interval = (a, b) =>
    a === b
      ? pretty(a)
      : a.slice(0, 7) === b.slice(0, 7)
        ? Number(a.slice(-2)) + "–" + pretty(b)
        : pretty(a, "short", a.slice(0, 4) !== b.slice(0, 4)) +
          " – " +
          pretty(b);
const modeOf = (a, b) =>
  a === b
    ? "day"
    : a === firstM(a) && b === lastM(a)
      ? "month"
      : a === mon(a) && b === plus(a, 6)
        ? "week"
        : "range";
let use12 = false,
  tm,
  dragHand = null;
const timeLabel = (v) =>
  use12
    ? pad(Math.floor(v / 60) % 12 || 12) +
      ":" +
      pad(v % 60) +
      (v < 720 ? " AM" : " PM")
    : time(v);
const chosenDate = () => plus(cur().date, tm.next ? 1 : 0);
function clockFace() {
  let ticks = "",
    labels = "";
  for (let i = 0; i < 60; i++) {
    ticks +=
      '<path transform="rotate(' +
      i * 6 +
      ' 90 90)" d="M90 11v' +
      (i % 5 ? 3 : 6) +
      '" stroke="' +
      (i % 5 ? "#d4d1e5" : "#8f87b3") +
      '" stroke-width="' +
      (i % 5 ? 1.3 : 2) +
      '" stroke-linecap="round"/>';
    if (i % 5 === 0)
      labels +=
        '<text x="' +
        (90 + 60 * Math.sin((i * Math.PI) / 30)) +
        '" y="' +
        (90 - 60 * Math.cos((i * Math.PI) / 30) + 0.6) +
        '" fill="' +
        (i % 15 ? "#5b5873" : "#241f52") +
        '" font-size="' +
        (i % 15 ? "11" : "13") +
        '" font-weight="660" text-anchor="middle" dominant-baseline="central">' +
        (i / 5 || 12) +
        "</text>";
  }
  return `<svg class="tDial" viewBox="0 0 180 180" aria-hidden="true">
 <circle cx="90" cy="90" r="88" fill="#fff" stroke="#e1dff1" stroke-width="1.5"/>
 <circle cx="90" cy="90" r="84" fill="none" stroke="#eeeafa" stroke-width="3"/>
 <circle id="tArc" cx="90" cy="90" r="84" transform="rotate(-90 90 90)" fill="none" stroke="#9687dc" stroke-width="3.5" stroke-linecap="round" pathLength="60"/>
 ${ticks + labels}
 <g id="tHourHand" class="grab"><path d="M90 96V51" stroke="#282155" stroke-width="6.5" stroke-linecap="round"/><path d="M90 87V45" stroke="transparent" stroke-width="23"/></g>
 <g id="tMinHand" class="grab"><path d="M90 99V22" stroke="#6752c3" stroke-width="4" stroke-linecap="round"/><circle cx="90" cy="22" r="4" fill="#6752c3"/><path d="M90 53V16" stroke="transparent" stroke-width="22"/></g>
 <circle cx="90" cy="90" r="7" fill="#5a4bb0"/><circle cx="90" cy="90" r="2.6" fill="white"/></svg>`;
}
function openTime(field = "last") {
  const r = cur(),
    s = chosen(),
    isIn = field === "first";
  const value = edit[field];
  tm = {
    field,
    value: value ? mins(value.slice(11)) : isIn ? s.start : s.end,
    next: !isIn && (value ? value.slice(0, 10) > r.date : s.end <= s.start),
    invalid: false,
  };
  const d = $("#modal");
  d.classList.remove("calendar");
  d.classList.add("timeSheet");
  const unit = (i, label) =>
    `<div class="unit">${btn("", "nudge(" + i + ",1)", "", "down", "", i ? t("Add one minute", "Thêm một phút", "Tambahkan satu menit") : t("Add one hour", "Thêm một giờ", "Tambahkan satu jam"))}<label class="tDigits"><input type="text" inputmode="numeric" autocomplete="off" maxlength="2" pattern="[0-9]*" id="dig${i}" onfocus="this.select()" onclick="this.select()" oninput="readDigits(${i})" onkeydown="digitKey(event,${i})" onblur="finishDigits(this)" onpaste="pasteClock(event)"><span>${label}</span></label>${btn("", "nudge(" + i + ",-1)", "", "down", "", i ? t("Subtract one minute", "Bớt một phút", "Kurangi satu menit") : t("Subtract one hour", "Bớt một giờ", "Kurangi satu jam"))}</div>`;
  d.innerHTML = `<div class="tHead between"><div class="row"><span class="badge">${ico("clock", 22)}</span><div><h2 id="dialogtitle">${isIn ? t("Choose clock-in time", "Chọn giờ vào", "Pilih waktu masuk") : t("Choose clock-out time", "Chọn giờ ra", "Pilih waktu keluar")}</h2><p class="muted">${r.name} · ${r.code}</p></div></div>${btn("", "closeD()", "icon", "close", "", t("Close", "Đóng", "Tutup"))}</div>
 <div class="tWrap"><div class="tDay">
 ${btn(t("Same day", "Cùng ngày", "Hari yang sama") + " · " + date(r.date), "switchDate(false)", "", "sun")}
 ${btn(t("Next day", "Hôm sau", "Hari berikutnya") + " · " + date(plus(r.date, 1)), "switchDate(true)", "", "moon")}</div>
 <div class="tPanel"><div class="between tPanelTop"><div class="row">${ico("clock", 15)} ${isIn ? t("Clock-out", "Giờ ra", "Absen pulang") : t("Clock-in", "Giờ vào", "Absen masuk")} <b id="clockInHint"></b></div><div class="tFormat">${btn(t("12 hr", "12 giờ", "12 jam"), "formatClock(true)", "")}${btn(t("24 hr", "24 giờ", "24 jam"), "formatClock(false)", "")}</div></div>
 <div class="tFace">${clockFace()}<div class="tNumbers">${unit(0, t("Hour", "Giờ", "Jam"))}<span class="tColon">:</span>${unit(1, t("Minute", "Phút", "Menit"))}<div class="tHalf">${btn("AM", "setHalf(0)", "")}${btn("PM", "setHalf(1)", "")}</div></div></div>
 <p class="tInfo">${t("Type the time, tap the arrows or drag the clock hands.", "Nhập giờ, chạm mũi tên hoặc kéo kim đồng hồ.", "Ketik waktu, ketuk panah, atau seret jarum jam.")}</p></div>
 <span class="tHeading">${t("Quick times", "Chọn nhanh", "Pilihan jam")}</span><div class="tQuick"></div>
 <div class="tResult" role="status" aria-live="polite"></div></div>
 <div class="tBottom row"><div class="grow tSummary"></div>${btn(t("Cancel", "Hủy", "Batal"), "closeD()", "plain")}${btn(t("Use time", "Dùng giờ này", "Gunakan waktu"), "acceptTime()", "btn primary", "check")}</div>`;
  if (isIn) $(".tDay button:last-child").disabled = true;
  installDial();
  paintClock();
  d.showModal();
  d.scrollTop = 0;
}
function markGroup(selector, index) {
  document.querySelectorAll(selector + " button").forEach((el, i) => {
    el.classList.toggle("on", index === i);
    el.setAttribute("aria-pressed", String(index === i));
  });
}
function paintClock(keep = false) {
  let h = Math.floor(tm.value / 60),
    m = tm.value % 60,
    r = cur();
  $("#clockInHint").textContent =
    (edit[tm.field === "first" ? "last" : "first"] || "").slice(11, 16) || "—";
  if (!keep) {
    $("#dig0").value = pad(use12 ? h % 12 || 12 : h);
    $("#dig1").value = pad(m);
    tm.invalid = false;
  }
  $("#tArc").setAttribute("stroke-dasharray", m + " 60");
  $("#tHourHand").setAttribute(
    "transform",
    "rotate(" + tm.value / 2 + " 90 90)",
  );
  $("#tMinHand").setAttribute("transform", "rotate(" + m * 6 + " 90 90)");
  $(".tHalf").style.display = use12 ? "flex" : "none";
  markGroup(".tHalf", +(h >= 12));
  markGroup(".tFormat", +!use12);
  markGroup(".tDay", +tm.next);
  let base = tm.field === "first" ? chosen().start : chosen().end;
  if (tm.field === "first") tm.next = false;
  let quick = (tm.field === "first" ? [-30, -15, 0, 15] : [0, 30, 60, 120]).map(
    (v) => (base + 1440 + v) % 1440,
  );
  let root = $(".tQuick"),
    key = String(tm.next) + use12;
  if (root.dataset.key !== key) {
    root.dataset.key = key;
    root.innerHTML = quick
      .map((v) => btn(timeLabel(v), "quickTime(" + v + ")", use12 ? "pm" : ""))
      .join("");
  }
  markGroup(".tQuick", tm.invalid ? -1 : quick.indexOf(tm.value));
  const candidate = clockValue(),
    validDay =
      tm.field === "first"
        ? !edit.last || candidate < edit.last
        : !edit.first || candidate > edit.first;
  const result = $(".tResult");
  result.textContent = tm.invalid
    ? t("Check the hours and minutes.", "Kiểm tra giờ và phút.", "Periksa jam dan menit.")
    : !validDay
      ? t(
          "Clock-out must be after clock-in. Check the date.",
          "Giờ ra phải sau giờ vào. Kiểm tra ngày.", "Jam keluar harus dilakukan setelah jam masuk. Periksa tanggalnya.",
        )
      : t("Checking hours…", "Đang tính giờ…", "Memeriksa jam…");
  $(".tSummary").innerHTML =
    (tm.invalid ? t("Check time", "Kiểm tra giờ", "Periksa waktu") : timeLabel(tm.value)) +
    " · " +
    date(chosenDate()) +
    "<small>" +
    esc(zoneLabel(facts.tz)) +
    "</small>";
  $(".tBottom .primary").disabled = tm.invalid || !validDay;
  clearTimeout(clockTimer);
  const stamp = ++clockSequence;
  if (!tm.invalid && validDay)
    clockTimer = setTimeout(async () => {
      const params = { ...edit, [tm.field]: candidate, extra: null };
      if (!params.first || !params.last) {
        result.textContent = t(
          "Choose both times to see hours.",
          "Chọn cả hai giờ để xem kết quả.", "Pilih kedua waktu untuk melihat jam.",
        );
        return;
      }
      try {
        const c = await api("preview", params);
        if (stamp !== clockSequence) return;
        result.innerHTML = [
          t("Normal", "Giờ thường", "Reguler"),
          t("Overtime", "Tăng ca", "Lembur"),
          t("Unpaid break", "Nghỉ không lương", "Istirahat yang tidak dibayar"),
        ]
          .map(
            (v, i) =>
              `<div class="tStat ${i === 1 ? "ot" : ""}"><span>${v}</span><b>${dur([c.normal, c.overtime, c.breaks][i])}</b></div>`,
          )
          .join("");
      } catch (e) {
        if (stamp === clockSequence) result.textContent = e.message;
      }
    }, 320);
}
let clockTimer,
  clockSequence = 0;
function clockValue() {
  return chosenDate() + " " + time(tm.value) + ":00";
}
function acceptTime() {
  if (tm.invalid || $(".tBottom .primary").disabled) return;
  edit[tm.field] = clockValue();
  timesTouched = true;
  edit.extra = null;
  closeD();
  displayDay();
  $("#" + tm.field + "Time")?.focus({ preventScroll: true });
}
function switchDate(next) {
  tm.next = next;
  paintClock(true);
}
function formatClock(twelve) {
  use12 = twelve;
  paintClock();
}
function setHalf(pm) {
  tm.value = (tm.value % 720) + pm * 720;
  paintClock();
}
function quickTime(v) {
  tm.value = v;
  paintClock();
}
function nudge(i, d) {
  let next = tm.value + (i === 0 ? 60 : 1) * d;
  if (tm.field === "last" && next >= 1440) tm.next = true;
  if (next < 0) tm.next = false;
  tm.value = (next + 1440) % 1440;
  paintClock();
}
function digitKey(e, i) {
  if (e.key === "ArrowUp" || e.key === "ArrowDown") {
    e.preventDefault();
    nudge(i, e.key === "ArrowUp" ? 1 : -1);
    e.target.select();
  }
  if (e.key === "Enter" || e.key === ":") {
    e.preventDefault();
    if (!i) $("#dig1").focus();
    else if (!tm.invalid) acceptTime();
  }
}
function readDigits(i) {
  let el = $("#dig" + i);
  el.value = el.value.replace(/[^0-9]/g, "").slice(0, 2);
  let a = $("#dig0").value,
    b = $("#dig1").value;
  tm.invalid =
    !a ||
    !b ||
    Number(a) > (use12 ? 12 : 23) ||
    (use12 && Number(a) === 0) ||
    Number(b) > 59;
  if (!tm.invalid)
    tm.value =
      (use12 ? (Number(a) % 12) + (tm.value >= 720 ? 12 : 0) : Number(a)) * 60 +
      Number(b);
  paintClock(true);
  if (!i && !tm.invalid && a.length === 2) $("#dig1").focus();
}
function finishDigits(input) {
  if (!tm.invalid && input.value.length === 1) input.value = pad(+input.value);
}
function pasteClock(e) {
  const raw = e.clipboardData.getData("text").trim(),
    m = raw.match(/^(\d{1,2}):?(\d{2})\s*(am|pm)?$/i);
  if (!m) return;
  e.preventDefault();
  let h = +m[1],
    n = +m[2];
  if (n > 59 || h > 23 || (m[3] && (h < 1 || h > 12))) return;
  if (m[3]) h = (h % 12) + (m[3].toLowerCase() === "pm" ? 12 : 0);
  tm.value = h * 60 + n;
  paintClock();
}
function installDial() {
  let el = $(".tDial");
  function polar(e) {
    const rect = el.getBoundingClientRect(),
      x = ((e.clientX - rect.left) / rect.width) * 180 - 90,
      y = ((e.clientY - rect.top) / rect.height) * 180 - 90;
    return [(Math.atan2(x, -y) / (Math.PI * 2) + 1) % 1, Math.hypot(x, y)];
  }
  function drag(e) {
    if (!dragHand || dragHand.pointer !== e.pointerId) return;
    const [p, r] = polar(e);
    if (r < 12) return;
    let steps = dragHand.hours ? 12 : 60,
      delta = Math.round((p - dragHand.angle) * steps);
    if (!delta) return;
    if (delta > steps / 2) delta -= steps;
    if (delta < -steps / 2) delta += steps;
    dragHand.angle = (dragHand.angle + delta / steps + 1) % 1;
    if (dragHand.hours) nudge(0, delta);
    else nudge(1, delta);
  }
  el.onpointerdown = (e) => {
    if (dragHand || e.button !== 0) return;
    const [p, r] = polar(e);
    if (r < 12) return;
    e.preventDefault();
    el.setPointerCapture(e.pointerId);
    el.classList.add("drag");
    let hours = r < 47;
    dragHand = { pointer: e.pointerId, angle: p, hours };
  };
  el.onpointermove = drag;
  el.onlostpointercapture = () => {
    dragHand = null;
    el.classList.remove("drag");
  };
}
$("#modal").addEventListener("close", () => {
  dragHand = null;
  if (!$("#modal").open) $("#modal").classList.remove("timeSheet");
});

function dates() {
  $("#modal").classList.remove("timeSheet");
  let scoped = records.filter(
    (r) => (team < 0 || r.dep === team) && r.status === (tab === 3 ? 0 : tab),
  );
  cal = {
    a: from,
    b: to,
    mode: periodMode || modeOf(from, to),
    pivot: firstM(from),
    focus: from,
    part: "",
    jump: 0,
    year: +from.slice(0, 4),
    scoped,
  };
  let d = $("#modal");
  d.classList.add("calendar");
  drawCal();
  if (!d.open) d.showModal();
  d.scrollTop = 0;
}
const calCount = (a, b) =>
  cal.scoped.filter((r) => r.date >= a && r.date <= b).length;
function calBounds(k, mode = cal.mode) {
  if (mode === "day") return [k, k];
  if (mode === "week") return [mon(k), plus(mon(k), 6)];
  if (mode === "month") return [firstM(k), lastM(k)];
  if (cal.part === "b") return [cal.a, k].sort();
  if (cal.part === "a" && cal.b && k <= cal.b) return [k, cal.b];
  return [k, k];
}
function chooseDay(k) {
  cal.focus = k;
  if (cal.mode === "range") {
    if (cal.part === "b") {
      [cal.a, cal.b] = [cal.a, k].sort();
      cal.part = "";
    } else if (cal.part === "a" && cal.b && k <= cal.b) {
      cal.a = k;
      cal.part = "";
    } else {
      cal.a = k;
      cal.b = "";
      cal.part = "b";
    }
  } else [cal.a, cal.b] = calBounds(k);
  drawCal(k);
}
function calMode(mode) {
  if (mode === "month" && cal.mode === "month" && !cal.jump) {
    showMonths(1);
    return;
  }
  if (mode !== "range") {
    let k = cal.focus;
    if (
      firstM(k) !== cal.pivot &&
      !(wideCal() && firstM(k) === jumpM(cal.pivot, 1))
    )
      k = cal.pivot;
    if (mode !== "month" && cal.mode === "month")
      k = cal.scoped.find((r) => firstM(r.date) === firstM(k))?.date || k;
    cal.focus = k;
    [cal.a, cal.b] = calBounds(k, mode);
    if (mode === "month") cal.pivot = firstM(k);
  }
  cal.jump = 0;
  cal.part = "";
  cal.mode = mode;
  if (mode === "range" && !cal.b) cal.part = "b";
  drawCal();
  $(".calmodes .on")?.focus({ preventScroll: true });
}
function editEnd(k) {
  cal.mode = "range";
  cal.jump = 0;
  cal.part = k;
  let target = firstM(k === "a" ? cal.a : cal.b || cal.a);
  if (!wideCal() || target !== jumpM(cal.pivot, 1)) cal.pivot = target;
  drawCal();
  $(".rangebar .on")?.focus({ preventScroll: true });
}
function showMonths(i) {
  cal.jump = i;
  cal.year = Number(jumpM(cal.pivot, i - 1).slice(0, 4));
  drawCal();
}
function useMonth(k) {
  cal.pivot = jumpM(k, 1 - cal.jump);
  cal.jump = 0;
  if (cal.mode === "month") {
    [cal.a, cal.b] = calBounds(k);
    cal.focus = k;
    cal.pivot = k;
  }
  drawCal();
}
function stepCal(dir) {
  cal.pivot = jumpM(cal.pivot, dir);
  if (cal.mode === "month") {
    [cal.a, cal.b] = calBounds(cal.pivot);
    cal.focus = cal.pivot;
  }
  drawCal();
  $(
    dir > 0 && wideCal()
      ? ".calgrid section+section .next"
      : dir > 0
        ? ".calgrid .next"
        : ".calgrid .prev",
  )?.focus({ preventScroll: true });
}
const wideCal = () => matchMedia("(min-width:721px)").matches;
function calDays(k, i) {
  let offset = (calDate(k).getUTCDay() + 6) % 7,
    length = Number(lastM(k).slice(-2)),
    days = "<span></span>".repeat(offset);
  for (let n = 1; n <= length; n++) {
    let x = k.slice(0, 8) + pad(n),
      num = calCount(x, x),
      sel = x >= cal.a && x <= (cal.b || cal.a),
      cap = x === cal.a || x === cal.b;
    let text = date(x, true) + (num ? " · " + num + " " + tabName() : "");
    let cl = [
      (n + offset) % 7 === 0 ? "sun" : "",
      num ? "mark" : "",
      sel ? "in" : "",
      cap ? "cap" : "",
      n === 1 ? "firstRow" : "",
      n === length ? "lastRow" : "",
      x === cal.a ? "first" : "",
      x === (cal.b || cal.a) ? "last" : "",
    ].join(" ");
    days += `<button type="button" data-day="${x}" class="${cl}" title="${text}" aria-label="${text}" aria-pressed="${sel}" onclick="chooseDay('${x}')" onpointerenter="peekDay('${x}')" onkeydown="calKey(event,'${x}')">${n}</button>`;
  }
  return `<section aria-label="${fullMonth(k)}"><div class="monthtitle">${btn("", "stepCal(-1)", "icon prev", "left", "", t("Previous month", "Tháng trước", "Bulan sebelumnya"))}${btn(fullMonth(k), "showMonths(" + i + ")", "jumper", "", "down")}${btn("", "stepCal(1)", "icon next", "right", "", t("Next month", "Tháng sau", "Bulan berikutnya"))}</div><div class="days weekhdr">${(language === "id" ? ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"] : language === "vi" ? ["T2", "T3", "T4", "T5", "T6", "T7", "CN"] : ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]).map((w) => "<span>" + w + "</span>").join("")}</div><div class="days" onpointerleave="peekDay('')">${days}</div></section>`;
}
function peekDay(k) {
  let p =
    k && (cal.mode === "week" || (cal.mode === "range" && cal.part))
      ? calBounds(k)
      : null;
  document
    .querySelectorAll("[data-day]")
    .forEach((d) =>
      d.classList.toggle(
        "peek",
        !!p && d.dataset.day >= p[0] && d.dataset.day <= p[1],
      ),
    );
}
function calKey(ev, k) {
  let diff = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[
    ev.key
  ];
  if (!diff) return;
  ev.preventDefault();
  let next = plus(k, diff);
  if (next < cal.pivot || next >= jumpM(cal.pivot, wideCal() ? 2 : 1)) {
    cal.pivot = jumpM(cal.pivot, Math.sign(diff));
    drawCal(next);
  } else $('[data-day="' + next + '"]')?.focus();
  peekDay(next);
}
function calJump() {
  let items = Array.from({ length: 12 }, (_, i) => {
    let k = cal.year + "-" + pad(i + 1) + "-01",
      count = calCount(k, lastM(k));
    return btn(
      pretty(k, "long", false, false) +
        "<small>" +
        (count
          ? count + " " + tabName().toLowerCase()
          : t("No records", "Không có dữ liệu", "Tidak ada catatan")) +
        "</small>",
      "useMonth('" + k + "')",
      firstM(cal.a) === k ? "on" : "",
    );
  }).join("");
  return `<div class="yearhead">${btn("", "cal.year--;drawCal()", "icon", "left", "", t("Previous year", "Năm trước", "Tahun sebelumnya"))}<b>${cal.year}</b>${btn("", "cal.year++;drawCal()", "icon", "right", "", t("Next year", "Năm sau", "Tahun berikutnya"))}</div><div class="months">${items}</div>${btn(t("Back to calendar", "Trở về lịch", "Kembali ke kalender"), "cal.jump=0;drawCal()", "plain", "back")}`;
}
function shortcut(i) {
  let now = new Date(),
    parts = new Intl.DateTimeFormat("en-GB", {
      timeZone: session.tz,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    })
      .format(now)
      .split("/"),
    today = parts.reverse().join("-");
  let k = i === 0 ? plus(today, -1) : i === 1 ? plus(today, -7) : today;
  if (i === 3)
    k =
      cal.scoped
        .map((r) => r.date)
        .sort()
        .pop() || today;
  cal.mode = ["day", "week", "month", "day"][i];
  cal.part = "";
  cal.focus = k;
  [cal.a, cal.b] = calBounds(k);
  cal.pivot = firstM(cal.a);
  cal.jump = 0;
  drawCal();
}
function drawCal(focusDay) {
  let { a, b, mode, part, jump, pivot } = cal,
    n = b ? Math.round((calDate(b) - calDate(a)) / 86400000) + 1 : 1,
    total = b ? calCount(a, b) : 0;
  let copy = {
    day: t("Choose one day.", "Chọn một ngày.", "Pilih satu hari."),
    week: t(
      "Pick a day to select Monday to Sunday.",
      "Chọn một ngày để lấy cả tuần từ thứ Hai đến Chủ nhật.", "Pilih hari untuk memilih Senin hingga Minggu.",
    ),
    month: t(
      "Choose any day to select its full month.",
      "Chọn một ngày để lấy cả tháng.", "Pilih hari apa saja untuk memilih sebulan penuhnya.",
    ),
    range:
      part === "b"
        ? t("Now choose the end date.", "Chọn ngày kết thúc.", "Sekarang pilih tanggal akhir.")
        : part === "a"
          ? t("Choose a new start date.", "Chọn lại ngày bắt đầu.", "Pilih tanggal mulai yang baru.")
          : t(
              "Select the first and last day, or edit From and To.",
              "Chọn ngày đầu và ngày cuối hoặc sửa hai ngày ở trên.", "Pilih hari pertama dan terakhir, atau edit Dari dan Ke.",
            ),
  };
  let modes = ["day", "week", "month", "range"]
    .map(
      (m, i) =>
        `<button class="${m === mode ? "on" : ""}" aria-pressed="${m === mode}" onclick="calMode('${m}')">${ico(["oneDay", "oneWeek", "calendar", "spanDates"][i], 16)}${(language === "id" ? ["Hari", "Minggu", "Bulan", "Rentang tanggal"] : language === "vi" ? ["Ngày", "Tuần", "Tháng", "Khoảng ngày"] : ["Day", "Week", "Month", "Date range"])[i]}</button>`,
    )
    .join("");
  let ranges = `<div class="rangebar">${["a", "b"].map((key, i) => btn(ico("calendar", 18) + "<span><small>" + (i ? t("To", "Đến ngày", "Sampai") : t("From", "Từ ngày", "Dari")) + "</small>" + (cal[key] ? pretty(cal[key]) : t("Select end date", "Chọn ngày kết thúc", "Pilih tanggal akhir")) + "</span>", "editEnd('" + key + "')", part === key ? "on" : "")).join(ico("arrow", 17))}</div>`;
  let legend = `<div class="between calmeta"><span class="v" role="status">${copy[mode]}</span><span class="row"><i class="legendmark"></i>${tabName()}</span></div>`;
  let quick = `<div class="calquick">${[t("Yesterday", "Hôm qua", "Kemarin"), t("Last week", "Tuần trước", "Minggu lalu"), t("This month", "Tháng này", "Bulan ini")].map((x, i) => btn(x, "shortcut(" + i + ")", "")).join("")}${cal.scoped.length ? btn(t("Latest entry", "Mới nhất", "Entri terbaru"), "shortcut(3)", "") : ""}</div>`;
  let foot = `<div class="calfoot"><div class="calsummary" aria-live="polite"><b>${b ? (mode === "month" ? fullMonth(a) : interval(a, b)) : t("Choose the end date", "Chọn ngày kết thúc", "Pilih tanggal akhir")}</b><small>${b ? n + t(n === 1 ? " day" : " days", " ngày", " hari") + " &nbsp;·&nbsp; " + total + " " + tabName().toLowerCase() : pretty(a) + " → …"}</small></div>${btn(t("Cancel", "Hủy", "Batal"), "closeD()", "plain")}<button class="btn primary" onclick="applyCal()" ${b ? "" : "disabled"}>${ico("check", 17)}${t("Show days", "Xem ngày", "Tampilkan hari")}</button></div>`;
  $("#modal").innerHTML =
    `<div class="calhead between"><div class="row"><div class="badge">${ico("calendar", 22)}</div><div><h2 id="dialogtitle">${t("Choose dates", "Chọn ngày", "Pilih tanggal")}</h2><div class="muted">${who()} · ${tabName()}</div></div></div>${btn("", "closeD()", "icon", "close", "", t("Close", "Đóng", "Tutup"))}</div><div class="calbody"><div class="calmodes">${modes}</div>${jump ? calJump() : ranges + '<div class="calgrid">' + calDays(pivot, 1) + calDays(jumpM(pivot, 1), 2) + "</div>" + legend + quick}</div>${jump ? '<div style="height:18px"></div>' : foot}`;
  if (focusDay)
    $('[data-day="' + focusDay + '"]')?.focus({ preventScroll: true });
}
function applyCal() {
  if (cal.b) {
    periodMode = cal.mode;
    setDates(cal.a, cal.b);
  }
}
$("#modal").addEventListener("close", () => {
  if (!$("#modal").open) $("#modal").classList.remove("calendar");
});

function setDates(a, b) {
  if (!a || !b || b < a) {
    $("#warn").textContent = t(
      "Check both dates. The end must be on or after the start.",
      "Kiểm tra ngày bắt đầu và ngày kết thúc.", "Periksa kedua tanggal. Akhir harus pada atau setelah permulaan.",
    );
    return;
  }
  from = a;
  to = b;
  if (a === b) dayAnchor = a;
  closeD();
  resetList(false);
}
$("#modal").addEventListener("click", (e) => {
  if (
    e.target === $("#modal") &&
    (e.clientX < e.target.getBoundingClientRect().left ||
      e.clientX > e.target.getBoundingClientRect().right ||
      e.clientY < e.target.getBoundingClientRect().top ||
      e.clientY > e.target.getBoundingClientRect().bottom)
  )
    closeD();
});
let session = {},
  byId = new Map(),
  departments = [],
  facts,
  daySequence = 0,
  previewSequence = 0,
  busy = false;

const teams = () => departments,
  chosen = () => facts.shifts.find((s) => s.id === edit.shift);
const msg = (error) => '<p role="alert" class="error">' + esc(error) + "</p>";
async function api(op, params = {}) {
  const response = await fetch("/my/team/attendance/data", {
    method: "POST",
    credentials: "same-origin",
    body: new URLSearchParams({
      csrf_token: document.body.dataset.token,
      page_lang: language,
      payload: JSON.stringify({ ...params, op }),
    }),
  });
  if (
    !response.ok ||
    !response.headers.get("content-type")?.includes("application/json")
  )
    throw Error(
      t(
        "Refresh this page and sign in again.",
        "Tải lại trang và đăng nhập lại.", "Segarkan halaman ini dan masuk lagi.",
      ),
    );
  const data = await response.json();
  if (data.error) {
    const e = Error(data.error);
    e.code = data.code || "";
    throw e;
  }
  return data;
}
function notify(message) {
  toast(message, null, "info");
}
async function loadDays(next) {
  sheetDirty = true;
  ++daySequence;
  ++previewSequence;
  const old = departments[team];
  $("#main").innerHTML =
    '<div class="box empty" role="status">' +
    t("Loading attendance…", "Đang tải chấm công…", "Memuat data absensi…") +
    "</div>";
  try {
    applyList(await api("list"));
    refreshDayIndex();
    team = departments.indexOf(old);
    if (!from && !restoreView()) from = to = session.today;
    id = list().find((r) => r.id === next)?.id ?? list()[0]?.id ?? -1;
    batch = false;
    selection = [];
    if (id < 0) mobile = false;
    resetEdit();
    render();
  } catch (e) {
    $("#main").innerHTML =
      '<div class="box empty">' +
      msg(e.message) +
      btn(t("Try again", "Thử lại", "Coba lagi"), "loadDays()", "btn primary") +
      "</div>";
  }
}
// The view (tab, periods, team, search, counter filter, language) survives a
// page reload in this browser tab on the same day. Only a fresh tab, a new day
// or "Back to today" starts on today.
const viewKey = "pb_attendance_review_view";
function saveView() {
  try {
    sessionStorage.setItem(
      viewKey,
      JSON.stringify({ day: session.today, tab, from, to, boardPeriod, listPeriod, periodMode, dayAnchor,
        team: team >= 0 ? departments[team] : null, q, sheetMode, sheetView }),
    );
  } catch {}
}
function restoreView() {
  try {
    const v = JSON.parse(sessionStorage.getItem(viewKey) || "null");
    if (!v || v.day !== session.today || !v.from || !v.to) return false;
    ({ tab, from, to, boardPeriod, listPeriod, periodMode, dayAnchor, q, sheetMode, sheetView } = v);
    team = v.team ? departments.indexOf(v.team) : -1;
    return true;
  } catch {
    return false;
  }
}
function applyList(data) {
  const old = departments[team];
  session = data;
  departments = [...new Set(data.departments || data.days.map((r) => r.dep))]
    .sort()
    .map(esc);
  team = departments.indexOf(old);
  records = data.days.map((r) => ({
    ...r,
    name: esc(r.name),
    code: esc(r.code),
    dep: departments.indexOf(esc(r.dep)),
  }));
  byId = new Map(records.map((r) => [r.id, r]));
}
let editHint = "";
let timesTouched = false; // the reviewer picked a time in this day
function resetEdit() {
  timesTouched = false;
  facts = null;
  edit = {};
  editHint = "";
  ++daySequence;
  ++previewSequence;
}
function guide() {
  dialog(
    t("How this screen works", "Cách dùng màn hình này", "Cara kerja layar ini"),
    [
      t(
        "The board opens on today. Use the arrows or the date to see other days. Day, Week and Month change how many days you see.",
        "Bảng công mở ở ngày hôm nay. Dùng mũi tên hoặc ô ngày để xem ngày khác. Ngày, Tuần và Tháng thay đổi số ngày bạn thấy.", "Papan dibuka pada hari ini. Gunakan panah atau tanggal untuk melihat hari lainnya. Hari, Minggu dan Bulan mengubah jumlah hari yang Anda lihat.",
      ),
      t(
        "Click a counter, like Needs review, to show only those days. Click it again to show all days.",
        "Chọn một ô đếm, ví dụ Cần xem, để chỉ xem những ngày đó. Chọn lại để xem tất cả.", "Klik penghitung, seperti Perlu ditinjau, untuk hanya menampilkan hari-hari tersebut. Klik lagi untuk menampilkan semua hari.",
      ),
      t(
        "When a day is ready, press Confirm. You can undo it. A confirmed day can be reopened.",
        "Khi một ngày đã sẵn sàng, bấm Xác nhận. Bạn có thể hoàn tác. Ngày đã xác nhận có thể mở lại.", "Ketika suatu hari sudah siap, tekan Konfirmasi. Anda dapat membatalkannya. Hari yang telah dikonfirmasi dapat dibuka kembali.",
      ),
      t(
        "Click a day that needs a review. A panel opens. Check the times and the shift, add a reason, then save. The panel then opens the next day to review.",
        "Chọn một ngày cần xem. Một bảng sẽ mở ra. Kiểm tra giờ và ca, nhập lý do rồi lưu. Sau đó bảng mở ngày tiếp theo cần xem.", "Klik hari yang memerlukan peninjauan. Sebuah panel terbuka. Periksa waktu dan sif, tambahkan alasannya, lalu simpan. Panel kemudian dibuka pada hari berikutnya untuk ditinjau.",
      ),
      t(
        "If a day has no clock records, the panel first asks what happened. Choose Worked to add the times, or On leave to send a leave request. The request goes to the usual approver. If you are the person's team manager, your choice counts as your approval. The day waits until the leave is approved, and comes back here if it is refused.",
        "Nếu một ngày không có giờ chấm công, bảng sẽ hỏi chuyện gì đã xảy ra. Chọn Đi làm để thêm giờ, hoặc Nghỉ phép để gửi đơn nghỉ. Đơn được gửi đến người duyệt như thường lệ. Nếu bạn là quản lý trực tiếp của người đó, lựa chọn của bạn được tính là bạn đã duyệt. Ngày này chờ đến khi đơn được duyệt, và quay lại đây nếu đơn bị từ chối.", "Jika suatu hari tidak memiliki catatan absensi, panel terlebih dahulu menanyakan apa yang terjadi. Pilih Bekerja untuk menambahkan waktu, atau Sedang cuti untuk mengirim permintaan cuti. Permintaan diteruskan ke pemberi persetujuan biasa. Jika Anda adalah manajer tim orang tersebut, pilihan Anda dianggap sebagai persetujuan Anda. Harinya menunggu sampai cuti disetujui, dan kembali ke sini jika ditolak.",
      ),
      t(
        "Some kinds of leave can be a morning, an afternoon or some hours. These are only for days with no clock records. The day stays here, because you still need to check the time they worked.",
        "Một số loại nghỉ có thể là buổi sáng, buổi chiều hoặc vài giờ. Chỉ dùng cho ngày không có giờ chấm công. Ngày này vẫn ở đây, vì bạn vẫn cần kiểm tra giờ đã làm.", "Cutinya ada yang bisa pagi, siang, atau jam-jam tertentu. Ini hanya untuk hari-hari tanpa catatan absensi. Hari tetap di sini, karena Anda masih perlu memeriksa jam kerja mereka.",
      ),
      t(
        "The panel shows what the late rules do to the day. Press Rules to see all rules. Overtime is approved separately.",
        "Bảng cho biết quy định đi muộn ảnh hưởng thế nào đến ngày đó. Bấm Quy định để xem mọi quy định. Tăng ca được duyệt riêng.", "Panel menunjukkan dampak dari peraturan yang terlambat pada hari itu. Tekan Aturan untuk melihat semua aturan. Lembur disetujui secara terpisah.",
      ),
      t(
        "To review, Waiting and Reviewed list every review, also older days. Open them to reopen a day or answer a request.",
        "Cần xem, Đang chờ và Đã xem liệt kê mọi lần duyệt, cả những ngày cũ. Mở các mục này để mở lại một ngày hoặc trả lời yêu cầu.", "Untuk meninjau, Menunggu dan Ditinjau mencantumkan setiap ulasan, juga hari-hari lama. Buka untuk membuka kembali suatu hari atau menjawab permintaan.",
      ),
    ]
      .map((s, i) => "<p><b>" + (i + 1) + ".</b> " + s + "</p>")
      .join(""),
  );
}
function shiftName(s) {
  return (
    esc(s.name) +
    (s.name.includes(time(s.start)) && s.name.includes(time(s.end))
      ? ""
      : " · " + time(s.start) + " – " + time(s.end)) +
    (s.end <= s.start ? t(" next day", " hôm sau", " hari berikutnya") : "")
  );
}
function chooseShift() {
  dialog(
    t("Choose the shift", "Chọn ca làm", "Pilih sif"),
    "<p>" +
      cur().name +
      " · " +
      date(cur().date, true) +
      "</p>" +
      facts.shifts
        .map((s) =>
          opt(
            shiftName(s),
            "",
            "switchShift(" + s.id + ")",
            edit.shift === s.id,
          ),
        )
        .join(""),
  );
}
function switchShift(key) {
  edit.shift = key;
  edit.extra = null;
  fillTimes();
  closeD();
  displayDay();
}
function fillTimes() {
  const s = chosen(),
    r = cur();
  if (!s) return;
  let end = s.end + (s.end <= s.start ? 1440 : 0);
  let within = facts.punches.filter((p) => {
    let m = mins(p.slice(11)) + (p.slice(0, 10) > r.date ? 1440 : 0);
    return (
      m >= s.start - 60 * facts.before &&
      m < s.start + 1440 - 60 * facts.before &&
      m <= end + 60 * facts.after
    );
  });
  // A lone swipe may be an arrival or departure. Never invent its partner.
  let one =
    within.length === 1 &&
    mins(within[0].slice(11)) + (within[0].slice(0, 10) > r.date ? 1440 : 0) >
      (s.start + end) / 2;
  edit.first = one ? "" : within[0] || "";
  edit.last = one || within.length > 1 ? within.at(-1) : "";
  if (
    edit.first &&
    edit.last &&
    Date.parse(edit.last.replace(" ", "T") + "Z") -
      Date.parse(edit.first.replace(" ", "T") + "Z") <
      60000
  )
    edit.last = "";
}
function makeEdit(r, f) {
  let values = {
    id: r.id,
    version: f.version,
    shift: f.shift,
    first: "",
    last: "",
    extra: null,
  };
  if (f.proposal) {
    const { shift, first, last, extra } = f.proposal;
    return { ...values, shift, first, last, extra };
  }
  return values;
}
async function drawDetail() {
  const el = $("#detail"),
    r = cur(),
    seq = ++daySequence;
  if (batch || !r) {
    el.innerHTML =
      '<div class="empty">' +
      ico(batch ? "multi" : "done", 32) +
      "<h2>" +
      (batch
        ? t("Select days on the left", "Chọn ngày bên trái", "Pilih hari di sebelah kiri")
        : t("No days here", "Không có ngày nào", "Tidak ada hari di sini")) +
      "</h2><p>" +
      (batch
        ? t(
            "Check each shift before saving.",
            "Kiểm tra từng ca trước khi lưu.", "Periksa setiap sif sebelum menyimpan.",
          )
        : t("Try another date or filter.", "Chọn ngày hoặc bộ lọc khác.", "Coba tanggal atau filter lain.")) +
      "</p></div>";
    return;
  }
  if (facts && edit.id === id) return displayDay();
  el.innerHTML =
    drawerTop() +
    '<div class="empty" role="status">' +
    t("Getting clock records…", "Đang tải giờ chấm công…", "Mendapatkan catatan absensi…") +
    "</div>";
  try {
    const row = drawerOpen ? rowName(id) : null,
      wanted = maySuggest(row);
    // The full day only adds suggested times: the drawer opens without it,
    // and a second try still asks for the suggestion.
    if (wanted) row.owed = true;
    const [f] = await Promise.all([api("detail", { id }), wanted && fullDay(id).catch(() => null)]);
    if (seq !== daySequence) return;
    const now = rowName(id);
    if (wanted && now && !now.light) {
      suggestionFor = suggestionOf(now);
      now.owed = false;
    }
    facts = f;
    edit = makeEdit(r, f);
    edit.reason = f.proposal ? f.log[0].reason : "";
    if (
      !facts.proposal &&
      suggestionFor?.key === r.id &&
      ((f.punches.includes(suggestionFor.first) &&
        f.punches.includes(suggestionFor.last)) ||
        (suggestionFor.examples &&
          (f.punches.includes(suggestionFor.first) ||
            f.punches.includes(suggestionFor.last)))) &&
      f.shifts.some((s) => s.id === suggestionFor.shift)
    ) {
      const { shift, first, last } = suggestionFor;
      Object.assign(edit, { shift, first, last });
      editHint = suggestionFor.examples
        ? t("An estimate only. The same time appears on", "Chỉ là ước tính. Giờ này xuất hiện trong", "Hanya perkiraan. Waktu yang sama muncul") +
          " " + suggestionFor.examples + " / " + suggestionFor.total + " " +
          t("recent shifts. Check the signed form first.", "ca gần đây. Hãy kiểm tra phiếu đã ký.", "sif terkini. Periksa formulir yang ditandatangani terlebih dahulu.")
        : t("These times are suggested from the clock records. Check them before you save.", "Giờ này được đề xuất từ dữ liệu chấm công. Hãy kiểm tra trước khi lưu.", "Waktu-waktu ini disarankan dari catatan absensi. Periksa sebelum Anda menyimpannya.");
      suggestionFor = null;
    } else if (!facts.proposal) {
      if (f.saved.length === 2) [edit.first, edit.last] = f.saved;
      else fillTimes();
    }
    displayDay();
  } catch (e) {
    if (seq === daySequence)
      el.innerHTML =
        drawerTop() +
        '<div class="empty">' +
        msg(e.message) +
        btn(t("Try again", "Thử lại", "Coba lagi"), "drawDetail()") +
        "</div>";
  }
}
// "18 Dec 2026 · 12:13" in the screen's language (the server sends `when`).
function logStamp(e) {
  if (!e.when) return e.at || "";
  const d = new Date(e.when.slice(0, 10) + "T12:00:00").toLocaleDateString(locale(), {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
  return d + " · " + e.when.slice(11, 16);
}
// The line a "Marked as leave" step shows: written here from the data, so it
// follows the screen's language; the manager's own note follows it.
function leaveLine(e) {
  const by = plainName(e.user || "");
  return t(`Marked as leave by ${by}.`, `${by} đã đánh dấu nghỉ phép.`, `Ditandai cuti oleh ${by}.`) + (e.reason ? " " + e.reason : "");
}
function historyPanel() {
  const names = {
    ask: t("Asked for help", "Đã hỏi", "Meminta bantuan"),
    suggest: t("Suggested a change", "Đã đề xuất", "Menyarankan perubahan"),
    save: t("Saved", "Đã lưu", "Tersimpan"),
    submit: t("Sent for approval", "Đã gửi duyệt", "Dikirim untuk persetujuan"),
    publish: t("Published", "Đã công bố", "Diterbitkan"),
    return: t("Returned", "Đã trả lại", "Dikembalikan"),
    refuse: t("Declined", "Từ chối", "Ditolak"),
    reopen: t("Reopened", "Đã mở lại", "Dibuka kembali"),
    leave: t("Marked as leave", "Đã đánh dấu nghỉ phép", "Ditandai sebagai cuti"),
    leave_ok: t("Leave request approved", "Đơn nghỉ đã được duyệt", "Permintaan cuti disetujui"),
    leave_refused: t("Leave request refused", "Đơn nghỉ bị từ chối", "Permintaan cuti ditolak"),
    leave_back: t("Leave request sent back", "Đơn nghỉ bị trả lại", "Permintaan cuti dikirim kembali"),
    leave_cancelled: t("Leave request cancelled", "Đơn nghỉ đã bị hủy", "Permintaan cuti dibatalkan"),
  };
  const back = String(facts.log[0]?.action || "").startsWith("leave_") && facts.leave?.state === "back";
  return !facts.log.length
    ? ""
    : `<details class="log" ${cur()?.status === 1 || back ? "open" : ""}><summary>${ico("history")} ${t("Review history", "Lịch sử xử lý", "Riwayat tinjauan")} (${facts.log.length}) ${ico("down")}</summary>${facts.log.map((e) => `<entry><b>${e.user ? esc(e.user) + " · " : ""}${names[e.action] || ""}${e.part ? " (" + partText(e.part) + ")" : ""}</b> <small class="muted">${esc(logStamp(e))}</small>${e.reason ? "<p>" + esc(e.reason) + "</p>" : ""}${e.times ? esc(niceTimes(e.times, cur()?.date)) : ""}</entry>`).join("")}</details>`;
}
// The close button stays reachable while a day loads in the drawer.
const drawerTop = () =>
  drawerOpen
    ? '<div class="dh"><span class="grow"></span>' +
      btn("", "closeDrawer()", "icon", "close", "", t("Close", "Đóng", "Tutup")) +
      "</div>"
    : "";
const leaveWait = () => facts?.leave?.state === "wait";
function verdict(r) {
  if (r.status === 2) return ["ok", "done", t("This day is reviewed", "Ngày này đã được xem", "Hari ini ditinjau")];
  if (leaveWait()) return ["info", "leave", t("Leave request sent", "Đã gửi đơn nghỉ", "Permintaan cuti terkirim")];
  if (facts.leave?.state === "back" && facts.can_leave)
    return ["review", "alert", t("The leave request was not approved", "Đơn nghỉ không được duyệt", "Permintaan cuti tidak disetujui")];
  if (facts.submitted)
    return ["info", "clock", t("Correction sent. Waiting for approval", "Đã gửi điều chỉnh. Đang chờ duyệt", "Koreksi terkirim. Menunggu persetujuan")];
  if (facts.pending) return ["info", "clock", t("Waiting for a decision", "Đang chờ quyết định", "menunggu keputusan")];
  if (facts.guard) return ["info", "lock", t("This day is locked", "Ngày này đã khóa", "Hari ini terkunci")];
  if (facts.state === "draft")
    return ["review", "alert", t("The shift is not published yet", "Ca làm chưa được công bố", "Sif ini belum dipublikasikan")];
  const row = rowName(r.id),
    k = row?.k || r.k,
    f = row?.first,
    l = row?.last;
  // Once the reviewer has filled both times, the old problem is answered.
  if (timesTouched && edit.first && edit.last && ["absent", "missing", "unclear", "shift", "night", "double"].includes(k))
    return ["info", "edit", t("Times added. Check them before you save.", "Đã thêm giờ. Hãy kiểm tra trước khi lưu.", "Waktu ditambahkan. Periksa sebelum Anda menyimpannya.")];
  // On leave is only offered when the day itself has no clock records (a
  // next-morning tap belongs to the next shift), so say exactly that.
  if (facts.can_leave && drawerOpen)
    return ["review", "alert", t("No clock records for this day", "Không có giờ chấm công trong ngày này", "Tidak ada catatan absensi untuk hari ini")];
  const text =
    {
      absent: t("No clock records for this day", "Không có giờ chấm công trong ngày này", "Tidak ada catatan absensi untuk hari ini"),
      missing:
        f && !l
          ? t(`Clocked in at ${f} but never clocked out`, `Đã chấm vào lúc ${f} nhưng không chấm ra`, `Absen masuk pukul ${f} tanpa catatan pulang`)
          : l && !f
            ? t(`Clocked out at ${l} but there is no clock-in`, `Đã chấm ra lúc ${l} nhưng không có giờ vào`, `Absen pulang pukul ${l} tanpa catatan masuk`)
            : t("Only one clock record for this day", "Chỉ có một lần chấm công trong ngày", "Hanya satu rekor jam untuk hari ini"),
      night: t("The times look like a night shift", "Giờ chấm giống ca đêm", "Waktunya terlihat seperti sif malam"),
      ot: t("Worked longer than the shift. Check the overtime", "Làm lâu hơn ca. Kiểm tra tăng ca", "Bekerja lebih lama dari sif. Periksa lembur"),
      overlap: t("This shift overlaps another shift", "Ca này trùng giờ với ca khác", "Sif ini tumpang tindih dengan sif lainnya"),
      double: t("Two clock-outs close together", "Hai lần chấm ra gần nhau", "Dua catatan pulang berdekatan"),
      unclear: t("The clock records are not clear", "Giờ chấm công chưa rõ ràng", "Catatan absensinya tidak jelas"),
      locked: t("This day is locked", "Ngày này đã khóa", "Hari ini terkunci"),
      shift: t("The clock times do not match the planned shift", "Giờ chấm không khớp với ca đã xếp", "Waktu jam tidak sesuai dengan sif yang direncanakan"),
    }[k] || t("Check this day", "Kiểm tra ngày này", "Periksa hari ini");
  return ["review", "alert", text];
}
const reasonChips = () => [
  t("Forgot to clock", "Quên chấm công", "Lupa jam"),
  t("Clock machine was down", "Máy chấm công bị hỏng", "Mesin absensi rusak"),
  t("Worked at another site", "Làm ở địa điểm khác", "Bekerja di situs lain"),
  t("Shift was swapped", "Đã đổi ca", "Sif telah ditukar"),
];
function useReason(i) {
  const x = reasonChips()[i];
  edit.reason = edit.reason === x ? "" : x;
  const why = $("#why");
  if (why) why.value = edit.reason;
  document.querySelectorAll("#detail .rchip").forEach((b, j) => {
    const on = reasonChips()[j] === edit.reason;
    b.classList.toggle("on", on);
    b.setAttribute("aria-pressed", String(on));
  });
  dhint();
}
// Footer hint: what is still missing before the main button can be used.
function dhint() {
  const h = $("#dhint");
  if (!h || !facts) return;
  let text = "";
  const err = $("#err");
  if (err && (edit.reason || "").trim() && err.textContent === t("Add a short reason.", "Vui lòng nhập lý do.", "Tambahkan alasan singkat."))
    err.textContent = "";
  if (facts.can_leave && !edit.choice) text = t("Choose what happened", "Chọn điều đã xảy ra", "Pilih apa yang terjadi");
  else if (edit.choice === "leave") text = leaveHint();
  else if ($("#detail #saveDay")) {
    if (!edit.first || !edit.last) text = t("Add the missing time", "Thêm giờ còn thiếu", "Tambahkan waktu yang hilang");
    else if (facts.stale) text = t("This day changed. Return it for another check.", "Dữ liệu đã thay đổi. Hãy trả lại để kiểm tra.", "Hari ini berubah. Kembalikan untuk cek lain.");
    else if (currentPreview?.warning) text = t("Enter the agreed overtime minutes", "Nhập số phút tăng ca đã thống nhất", "Masukkan menit lembur yang disepakati");
    else if (!(edit.reason || "").trim()) text = t("Add a reason", "Thêm lý do", "Tambahkan alasan");
  }
  h.textContent = text;
}
function displayDay() {
  let r = cur(),
    el = $("#detail"),
    s = chosen(),
    done = r.status === 2,
    draft = facts.state === "draft",
    waiting = facts.pending && !hr(),
    locked = !!facts.guard,
    onLeave = leaveWait();
  // "What happened on this day?" comes first on a no-punch day (the board's
  // drawer and the To review pane alike).
  const choose = !!facts.can_leave,
    what = choose ? edit.choice || "" : "work";
  let read = done || draft || waiting || locked || facts.submitted || onLeave,
    canEdit = !read && s;
  const keep = el.querySelector(".db")?.scrollTop || 0;
  const stamp = (key) => {
    const v = edit[key],
      text = v
        ? v.slice(11, 16) +
          (v.slice(0, 10) > r.date ? t(" next day", " hôm sau", " hari berikutnya") : "")
        : t("Choose time", "Chọn giờ", "Pilih waktu");
    return canEdit
      ? `<button id="${key}Time" class="${v ? "" : "miss"}" onclick="openTime('${key}')">${text} ${ico("edit", 16)}</button>`
      : "<b>" + (v ? text : "—") + "</b>";
  };
  const title = done
    ? t("Day reviewed", "Đã xem ngày này", "Hari ditinjau")
    : onLeave
      ? t("Leave request sent", "Đã gửi đơn nghỉ", "Permintaan cuti terkirim")
    : choose && what !== "work"
      ? t("No clock records for this day", "Không có giờ chấm công trong ngày này", "Tidak ada catatan absensi untuk hari ini")
    : locked
      ? t("This day is protected", "Ngày đã được bảo vệ", "Hari ini dilindungi")
      : draft
        ? t("Is this the planned shift?", "Đây có phải ca đã xếp?", "Apakah ini perubahan yang direncanakan?")
        : facts.submitted
          ? t("Check the corrected times", "Kiểm tra giờ đã sửa", "Periksa waktu yang dikoreksi")
          : waiting
            ? t("Waiting for review", "Đang chờ duyệt", "Menunggu tinjauan")
            : !edit.first || !edit.last
              ? t("What time did they work?", "Giờ làm việc là khi nào?", "Jam berapa mereka bekerja?")
              : t("Is this the right shift?", "Ca làm này đúng không?", "Apakah ini perubahan yang tepat?");
  const desc = done
    ? t("The original clock times are kept.", "Giờ gốc vẫn được giữ.", "Waktu jam asli disimpan.")
    : onLeave
      ? leaveWaitText()
    : what !== "work"
      ? t(
          "Choose Worked to add the clock times, or On leave to send a leave request.",
          "Chọn Đi làm để thêm giờ chấm công, hoặc Nghỉ phép để gửi đơn nghỉ.", "Pilih Bekerja untuk menambahkan waktu jam, atau Sedang cuti untuk mengirim permintaan cuti.",
        )
    : locked
      ? esc(facts.guard)
      : draft
        ? t(
            "Publish the roster before checking hours.",
            "Công bố lịch trước khi kiểm tra giờ.", "Publikasikan daftar nama sebelum memeriksa jam kerja.",
          )
        : facts.stale
          ? t(
              "This day changed. Return it for another check.",
              "Dữ liệu đã thay đổi. Hãy trả lại để kiểm tra.", "Hari ini berubah. Kembalikan untuk cek lain.",
            )
          : !edit.first || !edit.last
            ? t(
                "Only add a time you are sure of, for example from the paper sign-in sheet or the team leader.",
                "Chỉ thêm giờ khi bạn chắc chắn, ví dụ theo sổ ký tên hoặc lời xác nhận của tổ trưởng.", "Hanya tambahkan waktu yang Anda yakini, misalnya dari kertas lembar masuk atau ketua tim.",
              )
            : t(
                "Compare both times with the clock records.",
                "So sánh cả hai giờ với dữ liệu gốc.", "Bandingkan kedua waktu dengan catatan absensi.",
              );
  const history = facts.punches
    .map((p) => date(p.slice(0, 10)) + " · " + p.slice(11))
    .join("<br>");
  const nav = navList(),
    pos = nav.findIndex((x) => x.id === r.id);
  const back = drawerOpen
    ? btn(t("Close", "Đóng", "Tutup"), "closeDrawer()", "btn primary")
    : btn(t("Back to review", "Về danh sách cần xem", "Kembali ke ulasan"), "go(0)", "btn primary", "back");
  const ask = btn(
    t("Ask for help", "Nhờ hỗ trợ", "Minta bantuan"),
    "reasonDialog('ask')",
    "btn",
    "msg",
  );
  const sendBack = btn(
    t("Return to team", "Trả lại nhóm", "Kembali ke tim"),
    "reasonDialog('return')",
    "btn",
    "msg",
  );
  const skip =
    nav.length > 1 && (!drawerOpen || pos < nav.length - 1)
      ? btn(t("Skip for now", "Để sau", "Lewati untuk saat ini"), "move()", "plain", "", "right")
      : "";
  const mainWork = done
    ? (hr() && !locked
        ? btn(t("Reopen", "Mở lại", "Buka kembali"), "reasonDialog('reopen')", "btn", "history")
        : "") + back
    : waiting
      ? back
      : onLeave
        ? back
      : (facts.pending && hr() && !facts.submitted
          ? sendBack
          : !hr()
            ? ask
            : "") +
        (draft && hr() && !locked
          ? btn(
              t("Publish shift", "Công bố ca", "Sif publikasi"),
              "reasonDialog('publish')",
              "btn primary",
            )
          : facts.mine && hr() && !facts.stale && !locked
            ? btn(
                t("Approve correction", "Duyệt điều chỉnh", "Setujui koreksi"),
                "confirmChange('approve')",
                "btn primary",
                "check",
              )
            : canEdit
              ? '<button class="btn primary" id="saveDay" disabled onclick="confirmChange(\'save\')">' +
                t("Check and save", "Kiểm tra và lưu", "Periksa dan simpan") +
                "</button>"
              : drawerOpen
                ? back
                : "");
  // In the drawer the leave step always has a plain way out, also when the
  // request cannot be sent and there is no next day to skip to.
  const main =
    what === "leave"
      ? (drawerOpen && !skip ? btn(t("Close", "Đóng", "Tutup"), "closeDrawer()", "btn") : "") + leaveButton()
      : what === "work"
        ? mainWork
        : "";
  const clocks = `<details><summary><span class="row">${ico("clock", 16)} ${t("Clock records", "Dữ liệu chấm công", "Catatan absensi")} (${facts.punches.length})</span>${ico("down", 16)}</summary>
 <p>${zoneLabel(facts.tz) ? esc(zoneLabel(facts.tz)) + " · " : ""}${t("This day and the next day", "Ngày này và ngày hôm sau", "Hari ini dan hari berikutnya")}</p>
 <p>${history || t("No clock records", "Không có lần chấm công nào", "Tidak ada catatan absensi")}</p></details>`;
  const times = `<div class="between clocks"><div><small>${t("Clock-in", "Giờ vào", "Absen masuk")}</small>${stamp("first")}</div><div class="end"><small>${t("Clock-out", "Giờ ra", "Absen pulang")}</small>${stamp("last")}</div></div>`;
  const shiftBox = `<div class="choice"><div class="badge">${ico(s && s.start > s.end ? "moon" : "sun", 22)}</div><div class="grow"><span class="eyebrow">${edit.shift === facts.shift ? t("Roster shift", "Ca đã xếp", "Sif daftar nama") : t("Selected shift", "Ca đã chọn", "Sif yang dipilih")}</span><b>${s ? shiftName(s) : t("Choose a shift", "Chọn ca", "Pilih sif")}</b></div>${!read ? btn(t("Change", "Đổi", "Ubah"), "chooseShift()", "btn", "", "down") : ""}</div>`;
  const overtime = canEdit
    ? `<details class="log" ${edit.extra !== null ? "open" : ""}><summary>${t("Change overtime minutes", "Điều chỉnh số phút tăng ca", "Ubah menit lembur")} ${ico("down", 15)}</summary>
 <p>${t("Leave this empty to use the work rules. Overtime still needs approval.", "Để trống để dùng quy định hiện tại. Tăng ca vẫn cần phê duyệt.", "Biarkan ini kosong untuk menggunakan aturan kerja. Lembur masih memerlukan persetujuan.")}</p>
 <label>${t("Minutes", "Số phút", "Menit")} <input class="field" id="otinput" type="number" inputmode="numeric" step="1" min="0" max="1440" value="${edit.extra ?? ""}" oninput="edit.extra=this.value===''?null:Number(this.value);previewDay()"></label></details>`
    : "";
  const pending = facts.pending
    ? '<div class="hint dtext">' + esc(onLeave ? leaveLine(facts.log.find((e) => e.action === "leave") || facts.log[0]) : facts.log[0].reason) + "</div>"
    : "";
  const chooseStep = choose
    ? `<section class="step"><h3><i class="sn">1</i>${t("What happened on this day?", "Ngày này đã xảy ra điều gì?", "Apa yang terjadi pada hari ini?")}</h3><div class="whats" role="group" aria-label="${t("What happened on this day?", "Ngày này đã xảy ra điều gì?", "Apa yang terjadi pada hari ini?")}">${whatCard("work", "clock", t("Worked", "Đi làm", "Bekerja"), t("Add the clock times", "Thêm giờ chấm công", "Tambahkan waktu jam"))}${whatCard("leave", "leave", t("On leave", "Nghỉ phép", "Cuti"), t("Send a leave request", "Gửi đơn nghỉ", "Kirim permintaan cuti"))}</div></section>`
    : "";
  const leaveStep =
    what === "leave"
      ? `<section class="step"><h3><i class="sn">2</i>${t("Which leave?", "Loại nghỉ nào?", "Cuti yang mana?")}</h3><div class="panel" id="leavepanel">${leavePanel()}</div></section>`
      : "";
  // Part-day leave already sent: one quiet line under the timeline (or above
  // the first step while the times are not on screen).
  const partLine = (facts.leave_part || []).map(leavePartLine).join(""),
    partTop = what !== "work" || onLeave ? partLine : "",
    partUnder = partTop ? "" : partLine;
  const hintSlot = '<span class="dhint" id="dhint" aria-live="polite"></span>';
  if (!drawerOpen) {
    el.innerHTML = `<div class="person between"><div class="row">${avatar(r.name, r.id)}<div><h3>${r.name}</h3><small>${r.code} · ${teams()[r.dep]}</small></div></div><div class="row"><span class="row date">${ico("calendar", 16)}${date(r.date, true)}</span>${nav.length > 1 ? '<div class="row arrows">' + btn("", "move(-1)", "icon", "left", "", t("Previous", "Trước", "Sebelumnya")) + btn("", "move(1)", "icon", "right", "", t("Next", "Sau", "Berikutnya")) + "</div>" : ""}</div></div>
 <div class="content cardfade"><div class="ask"><h2>${title}</h2><p>${desc}</p></div>
 ${pending}
 ${partTop}${chooseStep}${leaveStep}
 ${onLeave ? leaveWaitPanel() : what !== "work" ? "" : `<div class="clockbox">${clocks}${times}<div id="bar"></div>${partUnder}</div>
 ${shiftBox}
 <div id="preview" aria-live="polite"></div>
 ${overtime}`}
 ${canEdit && what === "work" ? `<label class="formlabel">${t("Reason", "Lý do", "Alasan")}<input id="why" class="field" maxlength="500" placeholder="${t("Why is this correct?", "Vì sao thông tin này đúng?", "Mengapa ini benar?")}" oninput="edit.reason=this.value;dhint()" value="${esc(edit.reason)}"></label>` : ""}
 ${historyPanel()}<p id="err" class="error" role="alert"></p></div><div class="actions">${done || waiting ? "" : skip}${hintSlot}${main}</div>`;
  } else {
    const [tone, icon, verdictText] = verdict(r);
    const chips = reasonChips()
      .map(
        (x, i) =>
          `<button type="button" class="rchip ${edit.reason === x ? "on" : ""}" aria-pressed="${edit.reason === x}" onclick="useReason(${i})">${x}</button>`,
      )
      .join("");
    el.innerHTML = `<div class="dh">${avatar(r.name, r.id)}<div class="grow"><h2 id="drawertitle">${r.name}</h2><small>${r.code} · ${teams()[r.dep]} · <b>${date(r.date, true)}</b></small></div>
 <div class="nv">${pos >= 0 && nav.length > 1 ? `<span>${pos + 1} ${t("of", "/", "dari")} ${nav.length}</span>` : ""}<button type="button" class="icon" aria-label="${t("Previous", "Trước", "Sebelumnya")}" onclick="move(-1)" ${pos > 0 ? "" : "disabled"}>${ico("left")}</button><button type="button" class="icon" aria-label="${t("Next", "Sau", "Berikutnya")}" onclick="move(1)" ${pos >= 0 && pos < nav.length - 1 ? "" : "disabled"}>${ico("right")}</button>${btn("", "closeDrawer()", "icon", "close", "", t("Close", "Đóng", "Tutup"))}</div></div>
 <div class="db">
 ${manageButton(r)}
 <div class="verdict v-${tone} ask">${ico(icon, 22)}<div><b id="verdicttext">${verdictText}</b><span>${desc}</span></div></div>
 ${editHint && canEdit && what === "work" ? '<p class="note">' + ico("info", 15) + " " + editHint + "</p>" : ""}
 ${pending}
 ${partTop}${chooseStep}
 ${leaveStep}
 ${onLeave ? leaveWaitPanel() : what !== "work" ? "" : `<section class="step"><h3>${choose ? '<i class="sn">2</i>' : ""}${t("Check the times", "Kiểm tra giờ", "Periksa waktunya")}</h3><div class="panel">${times}${shiftBox}<div id="bar"></div>${partUnder}<div id="preview" aria-live="polite"></div>${overtime}<div class="clockbox">${clocks}</div></div></section>`}
 ${canEdit && what === "work" ? `<section class="step"><h3><label for="why">${t("Reason", "Lý do", "Alasan")}</label></h3><div class="rchips" role="group" aria-label="${t("Quick reasons", "Lý do nhanh", "Alasan cepat")}">${chips}</div><textarea id="why" class="field" rows="2" maxlength="500" placeholder="${t("Why is this correct? Pick a reason or type one.", "Vì sao thông tin này đúng? Chọn hoặc nhập lý do.", "Mengapa ini benar? Pilih alasan atau ketik salah satu.")}" oninput="edit.reason=this.value;dhint();useReasonMarks()">${esc(edit.reason)}</textarea></section>` : ""}
 ${historyPanel()}<p id="err" class="error" role="alert"></p></div>
 <div class="df actions">${done || waiting ? "" : skip}${hintSlot}${main}</div>`;
    el.querySelector(".db").scrollTop = keep;
  }
  if (onLeave && facts.leave.request) {
    const a = document.createElement("a");
    a.href = "/my/team/approvals/" + facts.leave.request;
    a.textContent = t("View request", "Xem đơn", "Lihat permintaan");
    a.className = "btn";
    el.querySelector(".actions").prepend(a);
  }
  if (facts.submitted && !done) {
    const p = document.createElement("p");
    p.className = "hint";
    p.textContent =
      t("Waiting for approval", "Đang chờ duyệt", "Menunggu persetujuan") +
      (facts.waiting_for ? " · " + facts.waiting_for : "");
    el.querySelector(".ask").append(p);
    if (facts.request) {
      const a = document.createElement("a");
      a.href = "/my/team/approvals/" + facts.request;
      a.textContent = t("View approval", "Xem yêu cầu", "Lihat persetujuan");
      a.className = "btn";
      el.querySelector(".actions").prepend(a);
    }
  }
  if (done)
    el.querySelector("#preview").innerHTML =
      '<div class="results">' +
      t("Normal", "Giờ thường", "Reguler") +
      " <b>" +
      dur(Math.round(facts.normal * 60)) +
      "</b> · " +
      t("Overtime", "Tăng ca", "Lembur") +
      " <b>" +
      dur(Math.round(facts.overtime * 60)) +
      "</b></div>";
  else if (!draft && !locked && s && what === "work" && !onLeave) previewDay();
  dhint();
}
function useReasonMarks() {
  document.querySelectorAll("#detail .rchip").forEach((b, j) => {
    const on = reasonChips()[j] === edit.reason;
    b.classList.toggle("on", on);
    b.setAttribute("aria-pressed", String(on));
  });
}
function bar(c) {
  let prev,
    html = "";
  for (const [a, b, kind] of c.pieces) {
    const x = Date.parse(a),
      y = Date.parse(b);
    if (prev && x > prev)
      html += `<div class="segment free" style="flex:${x - prev}"></div>`;
    html += `<div class="segment ${kind === "normal" ? "" : "ot"}" style="flex:${y - x}"></div>`;
    prev = y;
  }
  return `<div class="legend"><span><i class="segment"></i>${t("Normal time", "Giờ thường", "Waktu biasa")}</span><span><i class="segment free"></i>${t("Break", "Giờ nghỉ", "Istirahat")}</span><span><i class="segment ot"></i>${t("Extra time", "Giờ thêm", "Waktu tambahan")}</span></div><div class="timeline" aria-hidden="true">${html}</div>`;
}
// Drawer timeline: the planned shift (dashed) with the counted pieces on a
// real clock scale, so late starts and long days are visible at a glance.
function bigBar(c) {
  const r = cur(),
    s = chosen();
  if (!s) return bar(c);
  const at = (iso) =>
    mins(iso.slice(11, 16)) +
    (iso.slice(0, 10) > r.date ? 1440 : iso.slice(0, 10) < r.date ? -1440 : 0);
  const pieces = c.pieces.map(([a, b, kind]) => [at(a), at(b), kind]);
  const s0 = s.start,
    s1 = s.end + (s.end <= s.start ? 1440 : 0),
    ends = [s0, s1, ...pieces.flat().filter((x) => typeof x === "number")];
  for (const k of ["first", "last"])
    if (edit[k]) ends.push(at(edit[k].replace(" ", "T")));
  const lo = Math.floor((Math.min(...ends) - 60) / 60) * 60,
    hi = Math.ceil((Math.max(...ends) + 60) / 60) * 60,
    p = (m) => Math.max(0, Math.min(100, ((m - lo) / (hi - lo)) * 100)),
    seg = (cl, a, b) =>
      b > a ? `<i class="${cl}" style="left:${p(a)}%;width:${p(b) - p(a)}%"></i>` : "";
  let h = seg("sh", s0, s1),
    prev = null;
  for (const [a, b, kind] of pieces) {
    if (prev != null && a > prev) h += seg("b", prev, a);
    h += seg(kind === "normal" ? "w" : "o", a, b);
    prev = b;
  }
  const step = hi - lo > 900 ? 240 : 120,
    ticks = [];
  for (let m = Math.ceil(lo / step) * step; m <= hi; m += step)
    if (p(m) > 5 && p(m) < 95) ticks.push(`<span style="left:${p(m)}%">${time((m + 1440) % 1440)}</span>`);
  return `<div class="legend"><span><i class="lw"></i>${t("Normal time", "Giờ thường", "Waktu biasa")}</span><span><i class="lb"></i>${t("Break", "Giờ nghỉ", "Istirahat")}</span><span><i class="lo"></i>${t("Overtime", "Tăng ca", "Lembur")}</span><span><i class="ls"></i>${t("Planned shift", "Ca đã xếp", "Sif yang direncanakan")}</span></div><div class="tl big" aria-hidden="true">${h}</div><div class="ticks" aria-hidden="true">${ticks.join("")}</div>`;
}
function sumTiles(c) {
  return `<div class="sum"><div><small>${t("Normal", "Giờ thường", "Reguler")}</small><b class="v">${dur(c.normal)}</b></div><div><small>${t("Unpaid break", "Nghỉ không lương", "Istirahat yang tidak dibayar")}</small><b>${dur(c.breaks)}</b></div><div><small>${t("Overtime to request", "Đề nghị tăng ca", "Lembur yang diajukan")}</small><b class="green">${dur(c.overtime)}</b></div></div>`;
}
// One sentence that says exactly what pb_attendance_policy's calculator did:
// minutes between the shift start and a late clock-in are only paid when the
// step says so ("pay the missed minutes"), and the step's extra hours are
// taken off the time worked.
function lateLine(c, band) {
  const late = c.late || 0,
    ded = c.deduction || 0,
    paid = `${t("Paid normal time is", "Giờ thường được trả là", "Dibayar waktu normal adalah")} <b>${dur(c.normal)}</b>.`;
  const line = (cl, ic, html) =>
    `<div class="rline ${cl}">${ico(ic, 15)}<span>${html}</span></div>`;
  if (!late)
    return ded
      ? line("bad", "alert", `<b>${t("On time.", "Đúng giờ.", "Tepat waktu.")}</b> ${t("The rules still take off", "Quy định vẫn trừ", "Aturannya masih berlaku")} ${dur(ded)}. ${paid}`)
      : line("ok", "check", `<b>${t("On time.", "Đúng giờ.", "Tepat waktu.")}</b> ${t("Nothing is taken off.", "Không bị trừ giờ.", "Tidak ada yang diambil.")}`);
  const head = `<b>${late} ${t("min late.", "phút đến muộn.", "menit terlambat.")}</b> `,
    payLate = band && band.pay_late;
  const effect = ded
    ? payLate
      ? t(`The late minutes are still paid, but ${dur(ded)} is taken off.`, `Số phút đến muộn vẫn được trả, nhưng bị trừ ${dur(ded)}.`, `Waktu keterlambatan tetap dibayar, tetapi ada potongan ${dur(ded)}.`)
      : t(`Those ${late} min are not paid, and ${dur(ded)} more is taken off.`, `${late} phút đó không được trả, và bị trừ thêm ${dur(ded)}.`, `Keterlambatan ${late} menit tidak dibayar. Ada potongan tambahan ${dur(ded)}.`)
    : payLate
      ? t("The late minutes are still paid. Nothing is taken off.", "Số phút đến muộn vẫn được trả. Không bị trừ giờ.", "Menit terlambat tetap dibayar. Tidak ada yang diambil.")
      : t(`Those ${late} min are not paid. Nothing more is taken off.`, `${late} phút đó không được trả. Không bị trừ thêm.`, `Keterlambatan ${late} menit tidak dibayar. Tidak ada potongan tambahan.`);
  return line(ded ? "bad" : "ok", ded ? "alert" : "check", head + effect + " " + paid);
}
function rulesBox(c) {
  const steps = c.steps || [],
    i = c.step ?? -1;
  const ladder = steps.length
    ? `<div class="ladder" role="list" aria-label="${t("Late steps", "Các mức đến muộn", "Langkah terlambat")}">${steps
        .map(
          (b, x) =>
            `<div role="listitem" class="${x === i ? (b.hours ? "on" : "on ok") : ""}" ${x === i ? 'aria-current="true"' : ""}>${bandRange(b)}<b>${b.hours ? "−" + hrs(b.hours) : t("No deduction", "Không trừ", "Tidak ada pengurangan")}</b></div>`,
        )
        .join("")}</div>`
    : "";
  return `<div class="rules"><h4>${ico("info", 15)} ${t("What the rules do to this day", "Quy định áp dụng cho ngày này", "Apa yang dilakukan peraturan sampai hari ini")}${btn(t("See all rules", "Xem mọi quy định", "Lihat semua aturan"), "showRules()", "rlink")}</h4>${ladder}${lateLine(c, steps[i])}</div>`;
}
let currentPreview, previewTimer;
function previewDay() {
  const pane = $("#detail"),
    n = ++previewSequence,
    save = pane.querySelector("#saveDay"),
    box = pane.querySelector("#preview"),
    line = pane.querySelector("#bar");
  clearTimeout(previewTimer);
  currentPreview = null;
  const approve = pane.querySelector('.actions button[onclick*="approve"]');
  if (approve) approve.disabled = true;
  if (save) save.disabled = true;
  line.innerHTML = "";
  dhint();
  if (!edit.first || !edit.last) {
    box.textContent = t(
      "Choose both times to see the hours.",
      "Chọn cả hai giờ để xem kết quả.", "Pilih kedua waktu untuk melihat jamnya.",
    );
    return;
  }
  box.textContent = t("Checking hours…", "Đang tính giờ…", "Memeriksa jam…");
  previewTimer = setTimeout(async () => {
    try {
      const c = await api("preview", edit);
      if (n !== previewSequence || !box.isConnected) return;
      currentPreview = c;
      if (approve) approve.disabled = !!c.warning || facts.stale;
      line.innerHTML = drawerOpen ? bigBar(c) : bar(c);
      const how = `<details class="log"><summary>${ico("help", 15)} ${t("How were these hours counted?", "Số giờ này được tính thế nào?", "Bagaimana cara menghitung jam-jam ini?")}</summary><p>${t("Time worked after breaks", "Thời gian làm việc sau giờ nghỉ", "Waktu bekerja setelah istirahat")} · ${dur(c.worked)}<br>${t("Late deduction", "Trừ do đi muộn", "Pengurangan terlambat")} · ${dur(c.deduction)}<br>${t("Night hours included", "Trong đó giờ đêm", "Termasuk jam malam")} · ${dur(c.night)}</p><p>${t("Work rules decide which hours count. Overtime still needs approval.", "Giờ được tính theo quy định làm việc. Tăng ca vẫn cần duyệt.", "Aturan kerja menentukan jam berapa yang dihitung. Lembur masih memerlukan persetujuan.")}</p></details>`;
      box.innerHTML = drawerOpen
        ? sumTiles(c) + rulesBox(c) + how + (c.warning ? msg(c.warning) : "")
        : results(c) + how + (c.warning ? msg(c.warning) : "");
      const verdictText = pane.querySelector("#verdicttext"),
        kind = rowName(id)?.k || cur()?.k;
      if (verdictText && c.late > 0 && kind === "shift" && !facts.pending && !facts.guard)
        verdictText.textContent = c.late_leave
          ? t(
              `${dur(c.late)} late. Approved leave is not counted as late`,
              `Đến muộn ${dur(c.late)}. Giờ nghỉ đã duyệt không tính là muộn`,
              `Terlambat ${dur(c.late)}. Cuti yang disetujui tidak dihitung terlambat`,
            )
          : t(
              `Clocked in ${dur(c.late)} after the shift started`,
              `Chấm vào muộn ${dur(c.late)} so với giờ bắt đầu ca`, `Absen masuk ${dur(c.late)} setelah sif dimulai`,
            );
      if (save) {
        save.disabled = !!c.warning || facts.stale;
        save.textContent =
          hr() && c.correction
            ? t("Send correction", "Gửi điều chỉnh", "Kirim koreksi")
            : hr()
              ? t("Confirm shift", "Xác nhận ca", "Konfirmasikan perubahan")
              : t("Suggest change", "Đề xuất sửa", "Sarankan perubahan");
      }
      dhint();
    } catch (e) {
      if (n === previewSequence && box.isConnected) box.innerHTML = msg(e.message);
    }
  }, 160);
}
function reasonDialog(op) {
  const title = {
    ask: t("Ask for help", "Nhờ hỗ trợ", "Minta bantuan"),
    return: t("Return to team", "Trả lại nhóm", "Kembali ke tim"),
    reopen: t("Review this day again", "Xem lại ngày này", "Tinjau hari ini lagi"),
    publish: t("Publish this roster day", "Công bố ngày này", "Publikasikan daftar hari ini"),
  }[op];
  dialog(
    title,
    `<p>${cur().name} · ${date(cur().date, true)}</p>${op === "reopen" ? "<p>" + t("The saved hours stay in place until a new change is accepted.", "Giờ đã lưu vẫn giữ nguyên cho đến khi thay đổi mới được chấp nhận.", "Jam yang disimpan akan tetap berlaku hingga perubahan baru diterima.") + "</p>" : ""}<label>${t("Reason", "Lý do", "Alasan")}<textarea class="field" id="message" maxlength="500">${esc(edit.reason)}</textarea></label>` +
      btn(title, "commitDay('" + op + "')", "btn primary full"),
  );
}
function confirmChange(op) {
  if (op === "save" && !edit.reason.trim()) {
    $("#err").textContent = t("Add a short reason.", "Vui lòng nhập lý do.", "Tambahkan alasan singkat.");
    $("#why").focus();
    return;
  }
  let title =
    op === "approve"
      ? t("Approve correction", "Duyệt điều chỉnh", "Setujui koreksi")
      : hr() && currentPreview?.correction
        ? t("Send correction", "Gửi điều chỉnh", "Kirim koreksi")
        : hr()
          ? t("Save to timesheets", "Lưu vào bảng công", "Simpan ke lembar waktu")
          : t("Send suggestion", "Gửi đề xuất", "Kirim saran");
  dialog(
    title,
    `<h3>${cur().name}</h3><p>${date(cur().date, true)} · ${shiftName(chosen())}</p><p>${esc(niceTimes(edit.first, cur().date))} → ${esc(niceTimes(edit.last, cur().date))}</p>${results(currentPreview)}<p>${esc(edit.reason || facts.log[0]?.reason)}</p><p>${t("Overtime is approved separately.", "Tăng ca được duyệt riêng.", "Lembur disetujui secara terpisah.")}</p>` +
      btn(title, "commitDay('" + op + "')", "btn primary full", "check"),
  );
}
async function commitDay(op) {
  if (busy) return;
  const reason = ($("#message")?.value || edit.reason || "").trim();
  if (!reason && op !== "approve") {
    $("#warn").textContent = t("Add a short reason.", "Vui lòng nhập lý do.", "Tambahkan alasan singkat.");
    return;
  }
  const arr = navList(),
    next = arr[arr.findIndex((r) => r.id === id) + 1]?.id;
  busy = true;
  document.body.classList.add("busy");
  $("#warn").textContent = t("Saving…", "Đang lưu…", "Menyimpan…");
  $("#warn").classList.add("pending");
  try {
    const res = await api(
      op,
      op === "batch" ? { items: batchPlans, reason } : { ...edit, reason },
    );
    closeD();
    const message = res.attention
      ? t(
          "Check Approvals. This change could not be applied.",
          "Kiểm tra mục Phê duyệt. Không thể áp dụng thay đổi.", "Periksa Persetujuan. Perubahan ini tidak dapat diterapkan.",
        )
      : res.sent
        ? t("Sent for review", "Đã gửi duyệt", "Dikirim untuk ditinjau")
        : t("Saved", "Đã lưu", "Tersimpan");
    if (drawerOpen) {
      await afterDrawerSave(message, next);
      return;
    }
    toast(message);
    await loadDays(next);
  } catch (e) {
    $("#warn")?.classList.remove("pending");
    ($("#warn") || $("#err")).textContent = e.message;
  } finally {
    busy = false;
    document.body.classList.remove("busy");
  }
}
let batchPlans = [];
function canBatch(r) {
  return hr() && !r.status && r.k === "shift";
}
async function reviewBatch() {
  if (!selection.length || selection.length > 20) {
    notify(t("Choose 1 to 20 days.", "Chọn từ 1 đến 20 ngày.", "Pilih 1 hingga 20 hari."));
    return;
  }
  const title = t("Check selected days", "Kiểm tra các ngày đã chọn", "Periksa hari yang dipilih");
  dialog(
    title,
    '<p id="checking">' + t("Checking hours…", "Đang kiểm tra…", "Memeriksa jam…") + "</p>",
  );
  const target = $("#checking"),
    plans = [],
    rows = [];
  for (const key of selection) {
    if (!target.isConnected || !$("#modal").open) return;
    const r = byId.get(key);
    try {
      const f = await api("detail", { id: key }),
        s = f.shifts.find((x) => x.id === f.shift),
        p = f.punches.filter((v) => v.startsWith(r.date));
      if (
        !s ||
        s.end <= s.start ||
        p.length !== 2 ||
        f.saved.length ||
        f.pending
      )
        throw Error(
          t("Check this day on its own.", "Kiểm tra riêng ngày này.", "Periksa hari ini sendiri."),
        );
      const item = {
          id: key,
          version: f.version,
          shift: f.shift,
          first: p[0],
          last: p[1],
          extra: null,
        },
        c = await api("preview", item);
      if (c.warning || c.correction || c.deduction || !c.normal)
        throw Error(
          t("Check this day on its own.", "Kiểm tra riêng ngày này.", "Periksa hari ini sendiri."),
        );
      plans.push(item);
      rows.push(
        `<p><b>${r.name}</b> · ${date(r.date)}<br>${shiftName(s)}<br>${p.map((x) => x.slice(11)).join(" – ")} · ${dur(c.normal)} + ${dur(c.overtime)}</p>`,
      );
    } catch (e) {
      rows.push(
        "<p>" + r.name + " · " + date(r.date) + "</p>" + msg(e.message),
      );
    }
  }
  if (!target.isConnected || !$("#modal").open) return;
  batchPlans = plans;
  dialog(
    title,
    rows.join("") +
      (plans.length === selection.length
        ? `<label>${t("Reason", "Lý do", "Alasan")}<textarea id="message" class="field" maxlength="500"></textarea></label>` +
          btn(
            t("Confirm selected days", "Xác nhận các ngày đã chọn", "Konfirmasikan hari yang dipilih"),
            "commitDay('batch')",
            "btn primary full",
          )
        : btn(t("Change selection", "Chọn lại", "Ubah pilihan"), "closeD()", "btn")),
  );
}
/* ---------- Timesheets board (home view) ---------- */
let sheetLeave = new Set(); // "person|date" cleared by approved leave
let sheetAll = [],
  sheetDays = [],
  ruleBook = {},
  sheetKey = "",
  sheetDirty = false,
  selectedDays = new Set(),
  sheetMode = "all",
  sheetView = "cal",
  sheetLimit = 50,
  sheetSeq = 0,
  sheetPolicies = new Set(); // the rule sets of the days on screen
const statusNames = () => ({
  all: t("All days", "Tất cả", "Sepanjang hari"),
  ready: t("Ready", "Sẵn sàng", "Siap"),
  check: t("Needs review", "Cần xem", "Perlu ditinjau"),
  wait: t("Waiting", "Đang chờ", "Menunggu"),
  yes: t("Confirmed", "Đã xác nhận", "Dikonfirmasi"),
});
const rank = { check: 0, ready: 1, wait: 2, yes: 3 };
// Today's shift still running (server flag `live`): say what is happening now.
// It still counts as Waiting.
const liveText = (r) =>
  r.live ? (rowTimes(r)[0] ? t("At work", "Đang làm việc", "Di tempat kerja") : t("Not clocked in yet", "Chưa chấm vào", "Belum masuk jam kerja")) : "";
const pillText = (r) =>
  r.state === "check"
    ? issues()[r.k] || statusNames().check
    : r.state === "wait" && r.leave === "wait"
      ? t("Leave request sent", "Đã gửi đơn nghỉ", "Permintaan cuti terkirim")
      : liveText(r) || statusNames()[r.state];
// The day's own clock records ("07:20:00"; next-morning records are left out).
const sameDayTaps = (r) =>
  (r.taps || []).filter((x) => !x.endsWith("+1")).map((x) => x.slice(0, 5));
// [in, out] for the list. "?" marks the missing side when some record exists;
// ["", ""] means no record at all.
function rowTimes(r) {
  const taps = sameDayTaps(r);
  if (r.live) {
    const a = r.first || taps[0] || "";
    return a ? [a, t("now", "bây giờ", "sekarang")] : ["", ""];
  }
  if (r.first || r.last) return [r.first || "?", r.last || "?"];
  if (!taps.length) return ["", ""];
  const parts = (r.shift || "").split(" – ");
  const mid =
    parts.length === 2
      ? (mins(parts[0]) + mins(parts[1]) + (mins(parts[1]) <= mins(parts[0]) ? 1440 : 0)) / 2
      : 720;
  const a = taps[0],
    b = taps[taps.length - 1];
  if (mins(a) >= mid) return ["?", a];
  return [a, taps.length > 1 && mins(b) >= mid ? b : "?"];
}
const pill = (r) =>
  `<span class="pill p-${r.state}">${ico(r.state === "wait" && r.leave === "wait" ? "leave" : { yes: "done", check: "alert", wait: "clock", ready: "check" }[r.state], 13)}${pillText(r)}</span>`;
let repeatKey = "";
const issueGroup = (r) => r.person + "-" + r.k;
// Worked out once per person when a period arrives (a month can hold 13,000
// days): the text the search looks in, and the person's place in name order.
let peopleIndex = new Map();
function indexPeople() {
  peopleIndex = new Map();
  for (const r of sheetAll)
    if (!peopleIndex.has(r.person))
      peopleIndex.set(r.person, { name: r.name, text: norm([r.name, r.code, r.dep].join(" ")) });
  let place = 0,
    last = null;
  for (const p of [...peopleIndex.values()].sort((a, b) => a.name.localeCompare(b.name))) {
    if (last && last.name.localeCompare(p.name)) place++;
    p.place = place;
    last = p;
  }
}
function searchRows(rows) {
  const want = norm(q.trim());
  return want ? rows.filter((r) => peopleIndex.get(r.person).text.includes(want)) : rows;
}
const matchState = (r) =>
  (!repeatKey || issueGroup(r) === repeatKey) &&
  (sheetMode === "all" || r.state === sheetMode);
// The rows on screen, in order. One redraw asks for them several times, so
// they are kept until a filter, the period or a day's status changes.
let shownKept = null;
const forgetShown = () => (shownKept = null);
function shownDays() {
  const key = JSON.stringify([sheetMode, q, repeatKey]);
  if (shownKept && shownKept.from === sheetDays && shownKept.key === key) return shownKept.rows;
  const place = (r) => peopleIndex.get(r.person).place;
  const rows = searchRows(sheetDays.filter(matchState)).sort(
    (x, y) =>
      (x.date < y.date ? -1 : x.date > y.date ? 1 : 0) ||
      rank[x.state] - rank[y.state] ||
      place(x) - place(y),
  );
  shownKept = { from: sheetDays, key, rows };
  return rows;
}
const readyDays = () => shownDays().filter((r) => r.state === "ready");
const sheetSum = (rows, k) => dur(rows.reduce((s, r) => s + (r[k] || 0), 0));
const rowName = (key) => sheetAll.find((x) => x.id === key);
/* A long period arrives light (sheet.py `_team_sheet`, light): one short list per
   day with what the board, the filters and Confirm use. Each list becomes the
   same kind of row as a full answer, marked `light`. What only an open day
   shows (all clock records, approved overtime, a suggestion, who confirmed) is
   asked for when the day is opened: `fullDay`. */
const LONG_PERIOD = 7;
const isLong = () => plus(from, LONG_PERIOD) <= to;
const dayClock = (m) => (m == null ? "" : pad(Math.floor(m / 60)) + ":" + pad(m % 60));
function openLight(res) {
  const days = [];
  for (let k = res.first, i = 0; i < res.length; k = plus(k, 1), i++) days.push(k);
  const rows = res.rows.map(
    ([id, person, day, state, k, flags, shift, first, last, normal, ot, breaks, late, ded, seal, leave, taps]) => {
      const [name, code, dep] = res.staff[person];
      return {
        id, person, name, code, dep, light: true, date: days[day], state: res.states[state], k: res.kinds[k],
        night: !!(flags & 1), next: !!(flags & 2), live: !!(flags & 4), mine: !!(flags & 8),
        shift: res.shifts[shift], first: dayClock(first), last: dayClock(last),
        normal: normal ?? null, ot: ot ?? null, breaks: breaks ?? null, late: late ?? null, ded: ded ?? null,
        seal: seal || "", leave: leave || "", taps: taps || [],
      };
    },
  );
  return rows.concat(res.gaps);
}
// The day's version, exactly as a full row has it (a light row carries the
// same 32 bytes in a shorter spelling).
const rowVersion = (r) =>
  r.version ||
  Array.from(atob(r.seal), (c) => c.charCodeAt(0).toString(16).padStart(2, "0")).join("");
// Everything about one day. A light row is filled in place; a full one is
// ready as it is. Returns null when the day is no longer on the list.
async function fullDay(key) {
  const r = rowName(key);
  if (!r?.light) return r || null;
  const was = r.state,
    before = shownText(r),
    res = await api("timesheet_days", { ids: [key] });
  if (rowName(key) !== r) return rowName(key) ? fullDay(key) : null; // the list was loaded again meanwhile
  if (r.state !== was) return fullDay(key); // confirmed or undone meanwhile: ask again
  if (!res.rows.length) {
    sheetDirty = true;
    return null;
  }
  Object.assign(ruleBook, res.rules || {});
  Object.assign(r, res.rows[0], { light: false });
  if (shownText(r) !== before) {
    // The day changed after the list was loaded: show it as it is now.
    forgetShown();
    if (!drawerOpen) drawBoard();
  }
  return r;
}
const shownText = (r) =>
  JSON.stringify([r.state, r.k, r.first, r.last, r.next, r.normal, r.ot, r.breaks, r.late, r.ded, r.leave, r.live, r.mine, r.shift]);
function resetSheet() {
  repeatKey = "";
  selectedDays.clear();
  sheetMode = "all";
  sheetLimit = 50;
}
function backlog() {
  const open = records.filter(
    (r) => !r.status && r.date < today() && (team < 0 || team === r.dep),
  );
  if (!open.length) return "";
  const n = open.length,
    d = new Set(open.map((r) => r.date)).size;
  return `<div class="backlog" role="status">${ico("alert", 18)}<span><b>${n} ${n === 1 ? t("day before today still needs a review", "ngày công trước hôm nay vẫn cần xem", "sehari sebelum hari ini masih perlu peninjauan") : t("days before today still need a review", "ngày công trước hôm nay vẫn cần xem", "hari sebelum hari ini masih perlu peninjauan")}</b>, ${t("across", "thuộc", "untuk")} ${d} ${d === 1 ? t("date", "ngày", "tanggal") : t("dates", "ngày", "tanggal")}.</span>${btn(t("Show them all", "Xem tất cả", "Tunjukkan semuanya"), "showBacklog()", "", "", "right")}</div>`;
}
function showBacklog() {
  const open = records
    .filter((r) => !r.status && r.date < today() && (team < 0 || team === r.dep))
    .map((r) => r.date)
    .sort();
  if (!open.length) return;
  boardPeriod = [from, to];
  // Ends yesterday, so the To review count there equals the number on the yellow line.
  listPeriod = [open[0], plus(today(), -1)];
  [from, to] = listPeriod;
  periodMode = "range";
  tab = 0;
  resetList();
}
/* Forget the cached period and ask the server again. */
function refreshBoard() {
  sheetDirty = true;
  showBoard();
}
function showBoard() {
  ++daySequence;
  ++previewSequence;
  if (sheetKey === from + "|" + to && !sheetDirty) drawBoard();
  else loadSheet();
}
async function loadSheet() {
  const seq = ++sheetSeq,
    key = from + "|" + to,
    el = $("#boardwrap");
  if (el)
    el.innerHTML =
      '<div class="box empty" role="status">' +
      t("Getting timesheets…", "Đang tải bảng công…", "Mendapatkan lembar waktu…") +
      "</div>";
  try {
    const res = await api("timesheets", { from, to, light: isLong() });
    if (seq !== sheetSeq) return;
    sheetAll = res.light ? openLight(res) : res.rows;
    dayPeople = res.people || [];
    sheetLeave = new Set((res.leave || []).map(([p, d]) => p + "|" + d));
    indexPeople();
    Object.assign(ruleBook, res.rules || {});
    sheetPolicies = new Set(Object.keys(res.rules || {}));
    sheetKey = key;
    sheetDirty = false;
    drawBoard();
  } catch (e) {
    if (seq !== sheetSeq) return;
    sheetKey = "";
    const w = $("#boardwrap");
    if (w)
      w.innerHTML =
        '<div class="box empty">' +
        msg(e.message) +
        btn(t("Try again", "Thử lại", "Coba lagi"), "loadSheet()", "btn") +
        "</div>";
  }
}
function tiles(group) {
  const counts = {};
  for (const r of group) counts[r.state] = (counts[r.state] || 0) + 1;
  const count = (k) => counts[k] || 0,
    total = group.length,
    done = count("yes"),
    pc = total ? Math.round((done * 100) / total) : 0;
  const tile = (k, label, hint, icon) =>
    `<button type="button" class="tile t-${k} ${sheetMode === k ? "on" : ""}" aria-pressed="${sheetMode === k}" onclick="filterDays(sheetMode==='${k}'?'all':'${k}')"><span class="k"><span class="dot">${ico(icon, 15)}</span>${label}</span><span class="n">${count(k)}</span><span class="h">${hint}</span></button>`;
  return `<div class="tiles">
 ${tile("check", t("Needs review", "Cần xem", "Perlu ditinjau"), t("Open and check the times", "Mở và kiểm tra giờ", "Buka dan periksa waktunya"), "alert")}
 ${tile("ready", t("Ready to confirm", "Sẵn sàng xác nhận", "Siap untuk konfirmasi"), t("Clock records match the shift", "Giờ chấm khớp với ca", "Catatan absensi cocok dengan sif"), "check")}
 ${tile("wait", t("Waiting", "Đang chờ", "Menunggu"), t("Waiting for an update, an approval or the end of the shift", "Chờ cập nhật, phê duyệt hoặc hết ca", "Menunggu pembaruan, persetujuan, atau akhir sif"), "clock")}
 ${tile("yes", t("Confirmed", "Đã xác nhận", "Dikonfirmasi"), t("Done", "Đã xong", "Selesai"), "done")}
 <div class="box prog"><div class="ring" style="--deg:${pc * 3.6}deg" aria-hidden="true"><b>${pc}%</b></div><div><b>${done} ${t("of", "/", "dari")} ${total} ${t("days done", "ngày đã xong", "hari selesai")}</b><small>${esc(periodLabel())}</small></div></div></div>`;
}
function drawBoard() {
  const w = $("#boardwrap");
  if (!w) return;
  forgetShown();
  sheetDays = team === -1 ? sheetAll : sheetAll.filter((r) => esc(r.dep) === teams()[team]);
  const group = searchRows(sheetDays),
    days = shownDays(),
    multi = from !== to,
    cal = multi && sheetView === "cal",
    ready = days.filter((r) => r.state === "ready"),
    readyIds = new Set(ready.map((r) => r.id));
  for (const k of [...selectedDays]) if (!readyIds.has(k)) selectedDays.delete(k);
  const people = new Set([...group, ...calendarStaff()].map((r) => r.person)).size;
  const title = repeatKey
    ? t("Repeated issue", "Vấn đề lặp lại", "Masalah berulang")
    : sheetMode === "ready"
      ? t("Ready to confirm", "Sẵn sàng xác nhận", "Siap untuk konfirmasi")
      : statusNames()[sheetMode];
  const counted = cal
    ? people + " " + (people === 1 ? t("person", "người", "orang") : t("people", "người", "orang"))
    : days.length + " " + (days.length === 1 ? t("day", "ngày", "hari") : t("days", "ngày", "hari"));
  const viewSwitch = multi
    ? `<div class="seg sm" role="group" aria-label="${t("View", "Kiểu xem", "Tampilan")}"><button type="button" class="${cal ? "on" : ""}" aria-pressed="${cal}" onclick="setView('cal')">${ico("grid", 15)}${t("Calendar", "Lịch", "Kalender")}</button><button type="button" class="${cal ? "" : "on"}" aria-pressed="${!cal}" onclick="setView('list')">${ico("list", 15)}${t("List", "Danh sách", "Daftar")}</button></div>`
    : "";
  w.innerHTML =
    tiles(group) +
    `<section class="box board" aria-label="${t("Team attendance", "Chấm công nhóm", "Kehadiran tim")}"><div class="tbar"><h2>${title} <span class="cnt">· ${counted}</span></h2>
 ${sheetMode !== "all" || repeatKey ? btn(t("Clear", "Bỏ lọc", "Kosongkan"), "filterDays('all')", "fchip", "close") : ""}
 <span class="sp"></span>
 ${btn("", "refreshBoard()", "btn quiet sm", "refresh", "", t("Refresh the list", "Tải lại danh sách", "Segarkan daftarnya"))}
 ${btn(t("Rules", "Quy định", "Aturan"), "showRules()", "btn sm", "info")}
 ${repeatKey ? btn(t("Clear group", "Bỏ nhóm", "Hapus grup"), "filterDays('check')", "btn sm") : btn(t("Repeated issues", "Vấn đề lặp lại", "Masalah yang berulang"), "recurring()", "btn sm", "history")}
 ${!cal && ready.length ? btn(t("Select all ready", "Chọn tất cả ngày sẵn sàng", "Pilih semua siap") + " (" + ready.length + ")", "pickAllDays(true)", "btn ok sm", "check") : ""}
 ${viewSwitch}</div>
 <div id="dayrows">${cal ? calendarView(group) : listView(days, multi)}</div></section><div id="batchbar"></div>`;
  updateSelection();
  restoreFocus();
  saveView();
}
function setView(v) {
  sheetView = v;
  sheetLimit = 50;
  selectedDays.clear();
  drawBoard();
}
function emptyBoard() {
  const none = !sheetDays.length;
  const [head, sub] =
    sheetMode === "check" && !none
      ? [
          t("Nothing to review here", "Không có gì cần xem", "Tidak ada yang perlu diulas di sini"),
          t("Every day in this view has been checked.", "Mọi ngày ở đây đã được kiểm tra.", "Setiap hari dalam tampilan ini telah diperiksa."),
        ]
      : none
        ? [
            from === to
              ? t("No shifts on this day", "Không có ca làm trong ngày này", "Tidak ada sif pada hari ini")
              : t("No shifts on these dates", "Không có ca làm trong những ngày này", "Tidak ada perubahan pada tanggal-tanggal tersebut"),
            t("Try another date or team.", "Hãy chọn ngày hoặc nhóm khác.", "Coba tanggal atau tim lain."),
          ]
        : [
            t("No days match", "Không có ngày phù hợp", "Tidak ada hari yang cocok"),
            t("Try another date, team or name.", "Hãy đổi ngày, nhóm hoặc tên.", "Coba tanggal, tim, atau nama lain."),
          ];
  const filtered = !none && (q.trim() || sheetMode !== "all" || repeatKey || team !== -1);
  return `<div class="empty"><span class="badge">${ico(sheetMode === "check" && !none ? "done" : "search", 26)}</span><h2>${head}</h2><p>${sub}</p><div class="row">${filtered ? btn(t("Clear filters", "Bỏ lọc", "Hapus filter"), "clearFilters()", "btn primary", "close") : ""}${isDefault() ? "" : btn(t("Back to today", "Về hôm nay", "Kembali ke hari ini"), "backToday()", "btn")}</div></div>`;
}
// Clears search, team, counter and group filters but keeps the dates.
function clearFilters() {
  q = "";
  team = -1;
  repeatKey = "";
  sheetMode = "all";
  sheetLimit = 50;
  selectedDays.clear();
  render();
}
const fmt = (x) => (x == null ? "—" : dur(x));
function rowBar(r) {
  const parts = (r.shift || "").split(" – ");
  if (parts.length !== 2) return "";
  const s0 = mins(parts[0]),
    s1 = mins(parts[1]) + (mins(parts[1]) <= mins(parts[0]) ? 1440 : 0);
  const [fa, fb] = rowTimes(r);
  const a = /^\d/.test(fa) ? mins(fa) : null;
  let b = /^\d/.test(fb) ? mins(fb) : null;
  if (b != null && (r.next || (a != null && b < a))) b += 1440;
  const lo = Math.min(s0, a ?? s0, b ?? s0) - 60,
    hi = Math.max(s1, b ?? s1, a ?? s1) + 60,
    p = (m) => Math.max(0, Math.min(100, ((m - lo) / (hi - lo)) * 100)),
    seg = (c, x, y) =>
      y > x ? `<i class="${c}" style="left:${p(x)}%;width:${p(y) - p(x)}%"></i>` : "";
  let h = seg("sh", s0, s1);
  if (a != null && b != null) {
    h += seg("w", a, b);
    if (r.ot) h += seg("o", Math.max(a, b - r.ot), b);
  } else if (a != null) h += seg("f", a, Math.min(hi, a + 180));
  else if (b != null) h += seg("fb", Math.max(lo, b - 180), b);
  return `<span class="tl" aria-hidden="true">${h}</span>`;
}
function lateTag(r) {
  return r.ded > 0
    ? `<span class="rtag">${r.late} ${t("min late", "phút đến muộn", "menit terlambat")} · −${dur(r.ded)}</span>`
    : "";
}
function listView(days, multi) {
  if (!days.length) return emptyBoard();
  const label = t("Select all ready days", "Chọn tất cả ngày sẵn sàng", "Pilih semua hari siap");
  const any = days.some((r) => r.state === "ready");
  let h = `<div class="dhead ${multi ? "multi" : ""}" aria-hidden="false"><span><input type="checkbox" class="allready" aria-label="${label}" ${any ? "" : "disabled"} onchange="pickAllDays(this.checked)"></span><span>${t("Employee", "Nhân viên", "Karyawan")}</span><span>${multi ? t("Date", "Ngày", "Tanggal") : ""}</span><span>${t("Clock in → out", "Giờ vào → ra", "Jam masuk → keluar")}</span><span>${t("Normal", "Giờ thường", "Reguler")}</span><span>${t("Break", "Nghỉ", "Istirahat")}</span><span>${t("Overtime", "Tăng ca", "Lembur")}</span><span>${t("Status", "Trạng thái", "Status")}</span><span></span></div>`;
  let last = "";
  for (const r of days.slice(0, sheetLimit)) {
    if (multi && r.date !== last) {
      last = r.date;
      const n = days.filter((x) => x.date === r.date).length;
      h += `<div class="daysep">${date(r.date, true)} <small>${n} ${n === 1 ? t("day", "ngày", "hari") : t("days", "ngày", "hari")}</small></div>`;
    }
    const sel = selectedDays.has(r.id),
      name = esc(r.name);
    const [ta, tb] = rowTimes(r),
      known = (x) => /^\d/.test(x);
    const io = r.k === "unassigned" ? esc(sameDayTaps(r).join(" · ")) : ta || tb
      ? `<span class="${known(ta) ? "" : "q"}">${esc(ta)}</span> → <span class="${known(tb) ? "" : r.live ? "live" : "q"}">${esc(tb)}</span>${r.next && known(tb) ? " <small>+1</small>" : ""}`
      : `<span class="q">—</span> → <span class="q">—</span>`;
    const mobsum = [
      r.normal ? t("Normal", "Giờ thường", "Reguler") + " " + dur(r.normal) : "",
      r.ot ? t("Overtime", "Tăng ca", "Lembur") + " " + dur(r.ot) : "",
    ]
      .filter(Boolean)
      .join(" · ");
    const act =
      r.state === "ready"
        ? `<button type="button" class="btn ok sm" onclick="event.stopPropagation();confirmOne(${r.id})" aria-label="${t("Confirm", "Xác nhận", "Konfirmasi")} ${name} · ${date(r.date)}">${ico("check", 15)}${t("Confirm", "Xác nhận", "Konfirmasi")}</button>`
        : r.state === "check" && (r.k === "unassigned" || byId.has(r.id))
          ? `<button type="button" class="btn warn sm" onclick="event.stopPropagation();openRow(${r.id})">${t("Review", "Kiểm tra", "Tinjau")}${ico("right", 14)}</button>`
          : r.state === "yes" && (hr() || r.mine)
            ? `<button type="button" class="btn quiet sm" onclick="event.stopPropagation();reopenDay(${r.id})" aria-label="${t("Reopen", "Mở lại", "Buka kembali")} ${name} · ${date(r.date)}">${ico("undo", 14)}${t("Reopen", "Mở lại", "Buka kembali")}</button>`
            : "";
    h += `<div class="drow ${multi ? "multi" : ""} ${r.state === "check" ? "rv" : ""} ${sel ? "picked" : ""}" data-day="${r.id}" tabindex="0" role="button" aria-label="${name}, ${date(r.date, true)}, ${pillText(r)}" onclick="openRow(${r.id})" onkeydown="rowKey(event,${r.id})">
 <span class="dtick" onclick="event.stopPropagation()">${r.state === "ready" ? `<input type="checkbox" class="dchoice" aria-label="${t("Select", "Chọn", "Pilih")} ${name} · ${date(r.date)}" ${sel ? "checked" : ""} onchange="pickDay(${r.id},this.checked)">` : ""}</span>
 <span class="emp">${avatar(r.name)}<span><b>${name}</b><small>${esc([r.code, r.dep].filter(Boolean).join(" · "))}</small></span></span>
 <span class="dt">${multi ? `<b>${date(r.date)}</b><small>${r.k === "unassigned" ? t("No shift", "Không có ca", "Tidak ada sif") : r.night ? t("Night", "Ca đêm", "Malam") : t("Day", "Ca ngày", "Hari")}</small>` : ""}</span>
 <span class="iocell"><span class="io">${io}${lateTag(r)}</span>${rowBar(r)}</span>
 <span class="num n"><span class="mobcap">${t("Normal", "Giờ thường", "Reguler")}</span>${fmt(r.normal)}</span><span class="num"><span class="mobcap">${t("Break", "Nghỉ", "Istirahat")}</span>${fmt(r.breaks)}</span><span class="num o"><span class="mobcap">${t("Overtime", "Tăng ca", "Lembur")}</span>${fmt(r.ot)}</span>
 <span class="st">${pill(r)}</span>
 ${mobsum ? `<span class="mobsum">${mobsum}</span>` : ""}
 <span class="acts">${act}</span></div>`;
  }
  h += `<div class="dayfoot">${Math.min(days.length, sheetLimit)} / ${days.length} · ${t("One row per person per day. +1 means next day. Overtime is approved separately.", "Mỗi dòng là một ngày công. +1 là ngày hôm sau. Tăng ca duyệt riêng.", "Satu baris per orang per hari. +1 berarti hari berikutnya. Lembur disetujui secara terpisah.")}${days.length > sheetLimit ? btn(t("Show 50 more", "Xem thêm 50", "Tampilkan 50 lainnya"), "sheetLimit+=50;drawBoard()", "btn sm") : ""}</div>`;
  return h;
}
function rowKey(e, key) {
  if (e.key === "Enter" && e.target === e.currentTarget) {
    e.preventDefault();
    openRow(key);
  }
}
const glyph = { yes: "✓", check: "!", wait: "…", ready: "" };
function calendarView(group) {
  const ds = [];
  for (let k = from; k <= to; k = plus(k, 1)) ds.push(k);
  const people = new Map();
  for (const r of group) {
    if (!people.has(r.person)) people.set(r.person, { r, days: {} });
    (people.get(r.person).days[r.date] ||= []).push(r);
  }
  for (const p of calendarStaff()) {
    if (!people.has(p.person)) people.set(p.person, { r: p, days: {} });
  }
  if (!people.size) return emptyBoard();
  const all = [...people.values()].sort((a, b) => a.r.name.localeCompare(b.r.name)),
    wide = ds.length <= 7,
    loc = locale(),
    wd = (k) =>
      calDate(k).toLocaleDateString(loc, {
        weekday: wide ? "short" : "narrow",
        timeZone: "UTC",
      });
  const legend = `<div class="glegend">${[
    ["yes", t("Confirmed ✓", "Đã xác nhận ✓", "Dikonfirmasi ✓")],
    ["ready", t("Ready to confirm", "Sẵn sàng xác nhận", "Siap untuk konfirmasi")],
    ["check", t("Needs review !", "Cần xem !", "Perlu peninjauan!")],
    ["wait", t("Waiting …", "Đang chờ …", "Menunggu…")],
    ["leave", t("On leave L", "Nghỉ phép P", "Cuti L")],
    ["none", t("No shift", "Không có ca", "Tidak ada sif")],
  ]
    .map(([k, l]) => `<span><i class="cell c-${k}"></i>${l}</span>`)
    .join("")}<span class="gnote">${t("Click a square to open the day. Click a date to see that day as a list.", "Chọn một ô để mở ngày đó. Chọn một ngày để xem dạng danh sách.", "Klik kotak untuk membuka hari. Klik tanggal untuk melihat hari itu sebagai daftar.")}</span></div>`;
  let h = `${legend}<div class="gridwrap"><table class="cgrid" style="min-width:${240 + ds.length * (wide ? 84 : 36)}px"><thead><tr><th class="nm" scope="col">${t("Employee", "Nhân viên", "Karyawan")}</th>${ds.map((k) => `<th scope="col" class="${k === today() ? "tod" : ""}"><button type="button" onclick="setDay('${k}')" aria-label="${t("Show", "Xem", "Tampilkan")} ${date(k, true)}" title="${date(k, true)}">${wd(k)}<b>${Number(k.slice(-2))}</b></button></th>`).join("")}</tr></thead><tbody>`;
  for (const p of all.slice(0, sheetLimit)) {
    const name = esc(p.r.name);
    h += `<tr><th class="nm" scope="row"><span class="emp">${avatar(p.r.name)}<span><b>${name}</b><small>${esc([p.r.code, p.r.dep].filter(Boolean).join(" · "))}</small></span></span></th>`;
    for (const k of ds) {
      const rs = (p.days[k] || []).sort((x, y) => rank[x.state] - rank[y.state]);
      if (!rs.length) {
        if (sheetLeave.has(p.r.person + "|" + k)) {
          const away = `${date(k, true)} · ${t("On leave", "Nghỉ phép", "Cuti")}`;
          h += `<td><button onclick="manageDays(${p.r.person}, '${k}')" class="cell c-leave" aria-label="${name}, ${away}" title="${away}">${t("L", "P", "C")}</button></td>`;
          continue;
        }
        h += `<td><button class="cell c-none" onclick="manageDays(${p.r.person}, '${k}')" aria-label="${name}, ${date(k,true)}, ${t('No shift','Không có ca', "Tidak ada sif")}" title="${t('Manage shifts','Quản lý ca', "Kelola sif")}">+</button></td>`;
        continue;
      }
      const r = rs[0],
        dim = !matchState(r),
        text =
          wide && r.normal != null && (r.state === "yes" || r.state === "ready")
            ? dur(r.normal + (r.ot || 0))
            : glyph[r.state];
      h += `<td><button type="button" class="cell c-${r.state}${dim ? " dim" : ""}" onclick="openRow(${r.id})" aria-label="${name}, ${date(k, true)}, ${pillText(r)}" title="${date(k, true)} · ${pillText(r)}${r.first || r.last ? " · " + esc(r.first || "—") + " → " + esc(r.last || "—") : ""}">${text}</button></td>`;
    }
    h += "</tr>";
  }
  h += `</tbody></table></div>${all.length > sheetLimit ? `<div class="dayfoot">${sheetLimit} / ${all.length} ${t("people", "người", "orang")}${btn(t("Show 50 more", "Xem thêm 50", "Tampilkan 50 lainnya"), "sheetLimit+=50;drawBoard()", "btn sm")}</div>` : ""}`;
  return h;
}
function recurring() {
  const groups = new Map();
  for (const row of sheetDays.filter((r) => r.state === "check")) {
    const key = issueGroup(row);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(row);
  }
  const repeated = [...groups.values()]
    .filter((g) => g.length > 1)
    .sort((a, b) => b.length - a.length);
  if (!repeated.length) {
    dialog(
      t("Repeated issues", "Vấn đề lặp lại", "Masalah yang berulang"),
      '<div class="day-notes"><p>' + t("No issues repeat.", "Không có vấn đề lặp lại.", "Tidak ada masalah yang terulang.") + "</p></div>",
    );
    return;
  }
  dialog(
    t("Repeated issues", "Vấn đề lặp lại", "Masalah yang berulang"),
    '<div class="day-notes"><p>' +
      t(
        "Choose a group to check each day together.",
        "Chọn một nhóm để xem từng ngày.", "Pilih kelompok untuk diperiksa bersama setiap hari.",
      ) +
      '</p><div class="daylist">' +
      (repeated
        .map(
          (g) =>
            '<button class="dayline full plain" onclick="groupDays(' +
            g[0].id +
            ')"><span>' +
            esc(g[0].name) +
            "<small>" +
            esc(g[0].code) +
            " · " +
            (issues()[g[0].k] || t("Check times", "Xem giờ", "Periksa waktu")) +
            "</small></span><b>" +
            g.length +
            " " +
            t("days", "ngày", "hari") +
            "</b></button>",
        )
        .join("") || t("No issues repeat.", "Không có vấn đề lặp lại.", "Tidak ada masalah yang terulang.")) +
      "</div></div>",
  );
}
function groupDays(key) {
  closeD();
  q = "";
  const box = $("#query");
  if (box) box.value = "";
  sheetView = "list";
  filterDays("check");
  repeatKey = issueGroup(sheetDays.find((r) => r.id === key));
  drawBoard();
  updateReset();
}
function filterDays(m) {
  repeatKey = "";
  sheetMode = m;
  selectedDays.clear();
  sheetLimit = 50;
  drawBoard();
  updateReset();
}
function pickAllDays(enabled) {
  selectedDays = new Set(enabled ? readyDays().map((r) => r.id) : []);
  updateSelection();
}
function pickDay(k, on) {
  if (on) selectedDays.add(k);
  else selectedDays.delete(k);
  updateSelection();
}
function updateSelection() {
  const ready = readyDays(),
    chosen = ready.filter((r) => selectedDays.has(r.id));
  for (const x of document.querySelectorAll("#dayrows .allready")) {
    x.checked = !!ready.length && chosen.length === ready.length;
    x.indeterminate = !!chosen.length && !x.checked;
    x.disabled = !ready.length;
  }
  for (const el of document.querySelectorAll("#dayrows .drow[data-day]")) {
    const on = selectedDays.has(+el.dataset.day),
      box = el.querySelector("input.dchoice");
    el.classList.toggle("picked", on);
    if (box) box.checked = on;
  }
  const bar = $("#batchbar");
  if (!bar) return;
  const n = chosen.length;
  bar.innerHTML =
    n && !drawerOpen
      ? `<div class="daybatch" role="region" aria-label="${t("Selected days", "Ngày đã chọn", "Hari yang dipilih")}"><div class="daytot"><b>${n} ${t("selected", "đã chọn", "dipilih")}</b><small>${t("Normal", "Giờ thường", "Reguler")} ${sheetSum(chosen, "normal")} · ${t("Overtime", "Tăng ca", "Lembur")} ${sheetSum(chosen, "ot")}</small></div>${btn(t("Clear", "Bỏ chọn", "Kosongkan"), "pickAllDays(false)", "ghost")}<button type="button" class="btn primary" id="dayconfirm" onclick="askDays()">${ico("check")} ${t("Confirm", "Xác nhận", "Konfirmasi")} ${n} ${n === 1 ? t("day", "ngày", "hari") : t("days", "ngày", "hari")}</button></div>`
      : "";
}
/* Rows change in place after a confirm or an undo. The evidence (version) is
   unchanged, so no reload is needed. */
function markDays(ids, state) {
  const changed = new Set(ids);
  for (const r of sheetAll)
    if (changed.has(r.id)) {
      r.state = state;
      r.by = state === "yes" ? session.user : "";
      r.mine = state === "yes";
      selectedDays.delete(r.id);
    }
  drawBoard();
}
const dayText = (r) => r.name + " · " + date(r.date);
async function sendConfirm(rows) {
  await api("confirm_days", {
    items: rows.map((r) => ({ id: r.id, version: rowVersion(r) })),
  });
  markDays(
    rows.map((r) => r.id),
    "yes",
  );
}
async function sendUnconfirm(rows) {
  await api("unconfirm_days", { items: rows.map((r) => ({ id: r.id })) });
  markDays(
    rows.map((r) => r.id),
    "ready",
  );
}
async function guarded(work) {
  if (busy) return;
  busy = true;
  try {
    await work();
  } catch (e) {
    toast(e.message, null, "alert");
    sheetDirty = true;
    if (tab === 3 && !drawerOpen) showBoard();
  } finally {
    busy = false;
  }
}
function confirmOne(key) {
  const r = rowName(key);
  if (!r || r.state !== "ready") return;
  guarded(async () => {
    await sendConfirm([r]);
    toast(dayText(r) + " " + t("confirmed", "đã xác nhận", "dikonfirmasi"), () =>
      guarded(async () => {
        await sendUnconfirm([r]);
        toast(t("Undone. The day is ready to confirm again.", "Đã hoàn tác. Ngày này lại sẵn sàng xác nhận.", "Dibatalkan. Harinya siap konfirmasi lagi."));
      }),
    );
  });
}
function reopenDay(key) {
  const r = rowName(key);
  if (!r || r.state !== "yes" || !(hr() || r.mine)) return;
  guarded(async () => {
    await sendUnconfirm([r]);
    toast(dayText(r) + " " + t("reopened", "đã mở lại", "dibuka kembali"), () =>
      guarded(async () => {
        await sendConfirm([r]);
        toast(dayText(r) + " " + t("confirmed", "đã xác nhận", "dikonfirmasi"));
      }),
    );
  });
}
function askDays(single) {
  const sel = (single ? sheetDays : readyDays()).filter(
    (r) => r.state === "ready" && (single ? single === r.id : selectedDays.has(r.id)),
  );
  if (!sel.length) return;
  dialog(
    t("Confirm attendance?", "Xác nhận chấm công?", "Konfirmasi kehadiran?"),
    `<div class="day-notes"><b>${sel.length} ${t("selected", "đã chọn", "dipilih")} · ${period()}</b><div class="daylist">${sel.map((r) => `<div class="dayline"><span>${esc(r.name)}<small>${date(r.date)} · ${esc(r.first)} → ${esc(r.last)}${r.next ? " +1" : ""}</small></span><b>${dur(r.normal)}<small>${t("Normal", "Giờ thường", "Reguler")}</small></b></div>`).join("")}</div><div class="boxnote">${t("This is a team check. Final approval, overtime and payroll are separate.", "Bạn chỉ xác nhận ngày công. Tăng ca, điều chỉnh và bảng lương vẫn được duyệt riêng.", "Ini adalah pemeriksaan tim. Persetujuan akhir, lembur dan penggajian terpisah.")}</div><button id="senddays" class="btn primary full">${ico("check")} ${t("Confirm", "Xác nhận", "Konfirmasi")} (${sel.length})</button></div>`,
  );
  $("#senddays").onclick = async () => {
    if (busy) return;
    busy = true;
    const submit = $("#senddays");
    submit.disabled = true;
    try {
      await sendConfirm(sel);
      if (submit.isConnected) closeD();
      const n = sel.length;
      toast(
        n === 1
          ? dayText(sel[0]) + " " + t("confirmed", "đã xác nhận", "dikonfirmasi")
          : n + " " + t("days confirmed", "ngày đã xác nhận", "hari dikonfirmasi"),
        () =>
          guarded(async () => {
            await sendUnconfirm(sel);
            toast(t("Undone. The days are ready to confirm again.", "Đã hoàn tác. Các ngày này lại sẵn sàng xác nhận.", "Dibatalkan. Hari-harinya siap konfirmasi lagi."));
          }),
      );
    } catch (e) {
      // The server refused: what is on screen is out of date. Forget the
      // cache and reload, like the one-click path. The chosen days may have
      // changed, so the user picks them again instead of retrying.
      if (submit.isConnected)
        $("#warn").textContent =
          e.message +
          " " +
          t("The list has been refreshed. Close this and choose the days again.", "Danh sách đã được tải lại. Hãy đóng hộp này và chọn lại các ngày.", "Daftar telah disegarkan. Tutup ini dan pilih hari lagi.");
      sheetDirty = true;
      if (tab === 3 && !drawerOpen) showBoard();
    } finally {
      busy = false;
    }
  };
}
/* ---------- rules: only what the calculator really does ---------- */
function bandRange(b) {
  const lo = +b.min.toFixed(2);
  if (b.max == null) return lo + " " + t("min or more", "phút trở lên", "menit atau lebih");
  const top = Number.isInteger(b.min) && Number.isInteger(b.max) ? b.max - 1 : +b.max.toFixed(2);
  return (top <= lo ? lo : lo + "–" + top) + " " + t("min", "phút", "menit");
}
const hrs = (h) => dur(Math.round(h * 60));
function bandEffect(b) {
  const h = hrs(b.hours);
  return b.hours
    ? b.pay_late
      ? t(`Late minutes are paid, but ${h} is taken off.`, `Phút đến muộn vẫn được trả, nhưng bị trừ ${h}.`, `Waktu keterlambatan dibayar, tetapi ada potongan ${h}.`)
      : t(`Late minutes are not paid, and ${h} more is taken off.`, `Phút đến muộn không được trả, và bị trừ thêm ${h}.`, `Waktu keterlambatan tidak dibayar. Ada potongan tambahan ${h}.`)
    : b.pay_late
      ? t("Late minutes are paid. Nothing is taken off.", "Phút đến muộn vẫn được trả. Không bị trừ giờ.", "Menit terlambat dibayar. Tidak ada yang diambil.")
      : t("Late minutes are not paid. Nothing more is taken off.", "Phút đến muộn không được trả. Không bị trừ thêm.", "Menit terlambat tidak dibayar. Tidak ada lagi yang diambil.");
}
const at = (start, offset) => time(Math.round((start + offset) * 60) % 1440);
function showRules() {
  const book = Object.entries(ruleBook).filter(([k]) => sheetPolicies.has(k));
  const groups = [
    ["worker", t("Arriving late · workers", "Đến muộn · công nhân", "Datang terlambat · pekerja")],
    ["manager", t("Arriving late · managers and supervisors", "Đến muộn · quản lý và tổ trưởng", "Datang terlambat · manajer dan penyelia")],
  ];
  const body = book.length
    ? book
        .map(([, p]) => {
          const late = groups
            .filter(([g]) => (p.bands[g] || []).length)
            .map(
              ([g, label]) =>
                `<h4>${label}</h4><table class="rtable"><tbody>${p.bands[g].map((b) => `<tr><td>${bandRange(b)} ${t("late", "đến muộn", "terlambat")}</td><td>${bandEffect(b)}</td></tr>`).join("")}</tbody></table>`,
            )
            .join("");
          const shifts = p.shifts
            .map((s) => {
              const breaks = [
                s.break_hours ? hrs(s.break_hours) + " " + t("from", "từ", "mulai") + " " + at(s.start, s.break_start) : "",
                s.second_break_hours ? hrs(s.second_break_hours) + " " + t("from", "từ", "mulai") + " " + at(s.start, s.second_break_start) : "",
              ].filter(Boolean);
              return `<tr><td>${esc(s.name)}<small>${at(s.start, 0)} – ${at(s.end, 0)}</small></td><td>${breaks.length ? t("Unpaid break", "Nghỉ không lương", "Istirahat yang tidak dibayar") + ": " + breaks.join(" " + t("and", "và", "dan") + " ") + "." : t("No unpaid break.", "Không có giờ nghỉ không lương.", "Tidak ada istirahat yang tidak dibayar.")}<small>${t("On a normal working day: normal time up to", "Ngày làm việc bình thường: giờ thường tối đa", "Pada hari kerja normal: waktu normal sampai dengan")} ${hrs(s.normal_hours)}, ${t("and time after", "và thời gian sau", "dan waktu setelahnya")} ${at(s.start, s.normal_end)} ${t("counts as overtime.", "được tính là tăng ca.", "dihitung sebagai lembur.")} ${t("On a rest day or public holiday, all time worked counts as overtime.", "Vào ngày nghỉ hoặc ngày lễ, mọi giờ làm đều được tính là tăng ca.", "Pada hari istirahat atau hari libur, seluruh waktu kerja dihitung sebagai lembur.")}</small></td></tr>`;
            })
            .join("");
          return `<h3>${esc(p.name)}</h3>${late || "<p>" + t("No late rules.", "Không có quy định đi muộn.", "Tidak ada aturan terlambat.") + "</p>"}${shifts ? `<h4>${t("Breaks and overtime", "Giờ nghỉ và tăng ca", "Istirahat dan lembur")}</h4><table class="rtable"><tbody>${shifts}</tbody></table>` : ""}`;
        })
        .join("")
    : "<p>" + t("No rules found for the days on screen.", "Không tìm thấy quy định cho các ngày đang xem.", "Tidak ada aturan yang ditemukan untuk hari-hari di layar.") + "</p>";
  dialog(
    t("Rules used on this screen", "Quy định dùng trên màn hình này", "Aturan yang digunakan di layar ini"),
    `<div class="rulesbody"><p>${t("These come from your company's attendance settings.", "Các quy định này lấy từ cài đặt chấm công của công ty bạn.", "Ini berasal dari pengaturan kehadiran perusahaan Anda.")}</p>${body}<p>${t("Overtime is approved separately.", "Tăng ca được duyệt riêng.", "Lembur disetujui secara terpisah.")}</p></div>`,
  );
  $("#modal").classList.add("wide");
}
/* ---------- review drawer ---------- */
let drawerOpen = false,
  drawerFrom = 0;
function openRow(key) {
  const r = rowName(key);
  if (r?.k === "unassigned") return manageDays(r.person, r.date);
  if (!r) return;
  if ((r.state === "check" || r.state === "wait") && byId.has(key)) openDrawer(key);
  else seeDay(key);
}
// Previous / next and Skip move through the rows that need a review.
const drawerQueue = () =>
  shownDays().filter(
    (r) => (r.state === "check" && byId.has(r.id)) || r.id === id,
  );
const navList = () => (drawerOpen ? drawerQueue() : list());
const suggestionOf = (row) =>
  row && row.state === "check" && row.suggest ? { key: row.id, ...row.suggest } : null;
// Only these kinds of day can come with suggested times (sheet.py).
const maySuggest = (row) =>
  (row?.light || row?.owed) && row.state === "check" && ["shift", "night", "missing"].includes(row.k);
function openDrawer(key) {
  if (!byId.has(key)) {
    seeDay(key);
    return;
  }
  const row = rowName(key);
  let el = $("#drawer");
  if (!el) {
    el = document.createElement("div");
    el.id = "drawer";
    document.body.append(el);
  }
  if (!drawerOpen) drawerFrom = key;
  drawerOpen = true;
  id = key;
  resetEdit();
  suggestionFor = suggestionOf(row);
  $("#main").inert = $("#header").inert = true;
  el.hidden = false;
  el.innerHTML = `<div class="scrim" onclick="closeDrawer()"></div><aside class="drawer" role="dialog" aria-modal="true" aria-labelledby="drawertitle" tabindex="-1"><section id="detail" class="dpane"></section></aside>`;
  updateSelection();
  drawDetail();
  el.querySelector(".drawer").focus({ preventScroll: true });
}
function closeDrawer() {
  if (!drawerOpen) return;
  drawerOpen = false;
  resetEdit();
  const el = $("#drawer");
  el.innerHTML = "";
  el.hidden = true;
  $("#main").inert = $("#header").inert = false;
  focusAfter = drawerFrom;
  if (sheetDirty) render();
  else drawBoard();
}
// After the drawer closes, keyboard focus goes back to the day it came from.
let focusAfter = 0;
function restoreFocus() {
  if (!focusAfter) return;
  const back =
    document.querySelector('#dayrows [data-day="' + focusAfter + '"]') ||
    document.querySelector('#dayrows button[onclick="openRow(' + focusAfter + ')"]');
  focusAfter = 0;
  back?.focus({ preventScroll: false });
}
async function refreshRecords() {
  applyList(await api("list"));
}
async function afterDrawerSave(message, next, plain = false) {
  const row = rowName(id);
  toast(plain ? message : (row ? dayText(row) + " · " : "") + message);
  if (row) row.state = "wait";
  forgetShown();
  // The list tabs count their own period. A period the user chose there
  // (or the "Show them all" range) is never replaced; only when the lists
  // have no period yet do they start on the month of the day just saved.
  const day = row?.date || cur()?.date;
  if (tab === 3 && day && !listPeriod) listPeriod = [firstM(day), lastM(day)];
  sheetDirty = true;
  try {
    await refreshRecords();
    updateTabCounts();
  } catch (e) {
    /* the board reloads on close */
  }
  if (drawerOpen && next && byId.has(next)) openDrawer(next);
  else closeDrawer();
}
document.addEventListener("keydown", (e) => {
  if (!drawerOpen || $("#modal").open) return;
  const typing = /INPUT|TEXTAREA|SELECT/.test(e.target.tagName);
  if (e.key === "Escape") {
    e.preventDefault();
    // First Esc in a field only leaves the field, so typed text is not lost.
    if (typing) e.target.blur();
    else closeDrawer();
  } else if (!typing && (e.key === "ArrowRight" || e.key === "ArrowLeft")) {
    e.preventDefault();
    move(e.key === "ArrowRight" ? 1 : -1);
  }
});
/* ---------- On leave (ATTREVIEW-V2 phase 2) ---------- */
// A no-punch day asks "What happened on this day?" first. On leave sends a
// normal leave request for the person; the day waits for the decision.
let leaveSeq = 0;
const num = (x) => Number(x || 0).toLocaleString(locale(), { maximumFractionDigits: 2 });
const daysText = (n) => num(n) + " " + (n === 1 ? t("day", "ngày", "hari") : t("days", "ngày", "hari"));
const hoursText = (n) => num(n) + " " + (n === 1 ? t("hour", "giờ", "jam") : t("hours", "giờ", "jam"));
const amountText = (n, unit) => (unit === "hour" ? hoursText(n) : daysText(n));
const hoursLeft = (n) => (language === "id" ? "Sisa " + hoursText(n) : language === "vi" ? "Còn " + num(n) + " giờ" : hoursText(n) + " left");
// 13.25 -> "13:15"; hours past midnight start again at 00.
const hm = (h) => {
  const m = Math.round(h * 60) % 1440;
  return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0");
};
const partText = (p) =>
  p.part === "am"
    ? t("morning", "buổi sáng", "pagi hari")
    : p.part === "pm"
      ? t("afternoon", "buổi chiều", "sore hari")
      : p.part === "hours"
        ? hm(p.hour_from) + "–" + hm(p.hour_to)
        : t("whole day", "cả ngày", "sepanjang hari");
function leavePartLine(l) {
  const state = {
    waiting: t("waiting for approval", "đang chờ duyệt", "menunggu persetujuan"),
    approved: t("approved", "đã duyệt", "disetujui"),
    refused: t("refused", "bị từ chối", "menolak"),
    cancelled: t("cancelled", "đã hủy", "dibatalkan"),
  }[l.state];
  return `<p class="lpartline">${ico("leave", 15)}<span>${t("Leave", "Nghỉ phép", "Cuti")}: ${partText(l)}, ${esc(l.kind)} — ${state}</span></p>`;
}
const daysLeft = (n) => (language === "id" ? "Sisa " + daysText(n) : language === "vi" ? "Còn " + num(n) + " ngày" : n === 1 ? "1 day left" : num(n) + " days left");
function whatCard(k, icon, label, sub) {
  const on = edit.choice === k;
  return `<button type="button" class="what ${on ? "on" : ""}" aria-pressed="${on}" onclick="chooseWhat('${k}')"><span class="ci">${ico(icon, 19)}</span><b>${label}</b><small>${sub}</small></button>`;
}
function chooseWhat(k) {
  if (busy || edit.choice === k) return;
  edit.choice = k;
  displayDay();
  if (k === "leave" && !edit.lopts) loadLeave();
  keepFocus("#detail .what.on");
}
async function loadLeave() {
  const key = id,
    seq = ++leaveSeq;
  try {
    const o = await api("leave_options", { id: key });
    if (seq !== leaveSeq || key !== id || !facts) return;
    // Nothing is preselected: the manager always picks the kind.
    edit.lopts = o;
  } catch (e) {
    if (seq !== leaveSeq || key !== id || !facts) return;
    edit.lopts = { kinds: [], problem: e.message, problem_code: e.code };
  }
  drawLeave();
}
// Names in `records` are HTML-escaped; toasts and alerts use plain text.
const plainName = (s) => {
  const d = document.createElement("textarea");
  d.innerHTML = String(s || "");
  return d.value;
};
// The server's leave sentences carry a stable key; say them in the reader's
// language. Anything without a known key shows the server's own words.
function said(code, text) {
  const who = plainName((rowName(id) || cur() || {}).name || "");
  const m = {
    leave_waiting: ["A leave request for this day is already waiting for a decision.", "Đơn nghỉ cho ngày này đang chờ quyết định."],
    day_waiting: ["This day is already waiting for a decision.", "Ngày này đang chờ quyết định."],
    reviewed: ["This day is already reviewed. Reopen it first.", "Ngày này đã được xem. Hãy mở lại trước."],
    locked: ["This day is closed or locked, so it cannot be marked as leave here.", "Ngày này đã đóng hoặc đã khóa, nên không thể đánh dấu nghỉ ở đây."],
    correction_waiting: ["A time correction is waiting for this day.", "Đang có một yêu cầu sửa giờ chờ duyệt cho ngày này."],
    before_joining: [`This day is before ${who} joined, so it cannot be marked as leave.`, `Ngày này là trước khi ${who} vào làm, nên không thể đánh dấu nghỉ.`],
    has_clock: ["This day has clock records, so it cannot be marked as leave.", "Ngày này có giờ chấm công, nên không thể đánh dấu nghỉ."],
    overlap: [`${who} already has leave on this day.`, `${who} đã có đơn nghỉ vào ngày này.`],
    no_days: [`${who} has no days left of this kind. Choose another kind.`, `${who} đã hết ngày nghỉ loại này. Hãy chọn loại khác.`],
    no_hours: [`${who} has no hours left of this kind. Choose another kind.`, `${who} đã hết giờ nghỉ loại này. Hãy chọn loại khác.`],
    not_enough_hours: [`${who} does not have enough hours of this kind left. Choose less time or another kind.`, `${who} không còn đủ giờ nghỉ loại này. Hãy chọn ít thời gian hơn hoặc loại khác.`],
    not_working: [`${who} is not due to work on this day in their work calendar, so no leave can be counted. Ask HR.`, `Theo lịch làm việc, ${who} không phải làm vào ngày này, nên không thể tính ngày nghỉ. Hãy hỏi bộ phận nhân sự.`],
    nobody: ["Nobody is set up to approve this leave yet. Ask the person who looks after approvals to fix it.", "Chưa có ai được cài đặt để duyệt đơn nghỉ này. Hãy nhờ người phụ trách phê duyệt sửa lại."],
    own_entry: ["Your approval rules do not let you approve leave that you send, and nobody else can approve this step. Ask the person who looks after approvals to add another approver.", "Quy định phê duyệt không cho bạn tự duyệt đơn nghỉ do chính bạn gửi, và không có ai khác duyệt được bước này. Hãy nhờ người phụ trách phê duyệt thêm một người duyệt khác."],
    cannot: ["This leave request could not be made. Ask HR to enter it.", "Không thể tạo đơn nghỉ này. Hãy nhờ bộ phận nhân sự nhập."],
    overlap_part: [`${who} already has leave at this time.`, `${who} đã có đơn nghỉ vào thời gian này.`],
    not_enough: [`${who} does not have enough leave of this kind left. Choose less time or another kind.`, `${who} không còn đủ ngày nghỉ loại này. Hãy chọn ít thời gian hơn hoặc loại khác.`],
    not_working_part: [`${who} is not due to work at this time in their work calendar, so no leave can be counted. Ask HR.`, `Theo lịch làm việc, ${who} không phải làm vào thời gian này, nên không thể tính ngày nghỉ. Hãy hỏi bộ phận nhân sự.`],
    choose_part: ["Choose which part of the day.", "Chọn phần nào trong ngày."],
    only_hours: ["This kind of leave is counted in hours. Choose the start and end time.", "Loại nghỉ này tính theo giờ. Hãy chọn giờ bắt đầu và giờ kết thúc."],
    only_half: ["This kind of leave is for a whole day, a morning or an afternoon.", "Loại nghỉ này dành cho cả ngày, buổi sáng hoặc buổi chiều."],
    only_whole: ["This kind of leave is for whole days only.", "Loại nghỉ này chỉ dành cho cả ngày."],
    bad_hours: ["Choose a start time and an end time. The end must be after the start.", "Chọn giờ bắt đầu và giờ kết thúc. Giờ kết thúc phải sau giờ bắt đầu."],
    quarter: ["Use quarter hours, for example 13:00 or 13:15.", "Hãy dùng mốc 15 phút, ví dụ 13:00 hoặc 13:15."],
    other_zone: [`These hours fall on two dates on the clock ${who} works by. Ask HR to enter this leave.`, `Các giờ này rơi vào hai ngày theo múi giờ làm việc của ${who}. Hãy nhờ bộ phận nhân sự nhập đơn nghỉ này.`],
    outside_shift: ["Choose times inside the planned shift.", "Chọn giờ nằm trong ca đã xếp."],
    after_midnight: ["This shift passes midnight. Only the hours before midnight can be sent from here. Ask HR for the rest.", "Ca này qua nửa đêm. Ở đây chỉ gửi được các giờ trước nửa đêm. Hãy hỏi bộ phận nhân sự cho phần còn lại."],
    choose_kind: ["Choose a kind of leave.", "Chọn một loại nghỉ."],
    changed: ["This day changed. Refresh the list and check again.", "Ngày này đã thay đổi. Hãy tải lại danh sách và kiểm tra lại."],
    note_long: ["Keep the note to 300 characters or fewer.", "Ghi chú tối đa 300 ký tự."],
  }[code];
  return m && language !== "id" ? t(m[0], m[1]) : String(text || "");
}
const leaveKind = () => (edit.lopts?.kinds || []).find((k) => k.id === edit.ltype);
function pickLeave(k) {
  if (busy) return;
  const same = edit.ltype === k;
  edit.ltype = k;
  edit.lprev = null;
  const kind = leaveKind(),
    o = edit.lopts;
  if (!kind) return;
  if (!same) edit.lpart = kind.unit === "hour" ? "hours" : kind.unit === "day" || o.whole ? "full" : "";
  // Times the manager typed stay when they try another kind in hours.
  if (kind.unit === "hour" && edit.lfrom === undefined)
    [edit.lfrom, edit.lto] = o.times.fill.map(hm);
  drawPart();
  // On a phone the choice sits below a long list of kinds.
  $("#lpart")?.scrollIntoView({ block: "nearest" });
  previewLeave();
}
function pickPart(p) {
  if (busy || edit.lpart === p) return;
  edit.lpart = p;
  drawPart();
  $("#lpart .on")?.focus({ preventScroll: true });
  previewLeave();
}
let leaveTyping = 0;
function setLeaveTime(key, value) {
  edit[key] = value;
  edit.lprev = null;
  ++leaveSeq;
  clearTimeout(leaveTyping);
  drawLeave();
  const now = edit;
  leaveTyping = setTimeout(() => edit === now && previewLeave(), 400);
}
const hourOf = (v) => Number(v.slice(0, 2)) + Number(v.slice(3, 5)) / 60;
// What is asked for, or null while a part or a time is still missing.
function leaveAsk() {
  if (!edit.ltype || !edit.lpart) return null;
  if (edit.lpart !== "hours") return { part: edit.lpart };
  if (!edit.lfrom || !edit.lto) return null;
  // 00:00 as the end is midnight at the end of the day.
  return { part: "hours", hour_from: hourOf(edit.lfrom), hour_to: hourOf(edit.lto) || 24 };
}
function leavePartPick() {
  const kind = leaveKind();
  if (!kind || kind.unit === "day") return "";
  if (kind.unit === "hour") {
    const [a, b] = edit.lopts.times.shift;
    const box = (key, label) =>
      `<label>${label}<input type="time" class="field" step="900" value="${edit[key] || ""}" oninput="setLeaveTime('${key}',this.value)"></label>`;
    return `<div class="lhours">${box("lfrom", t("From", "Từ", "Dari"))}${box("lto", t("To", "Đến", "Sampai"))}</div><p class="lmore">${t("Planned shift", "Ca đã xếp", "Sif yang direncanakan")} ${hm(a)}–${hm(b)}</p>`;
  }
  const opt = (k, label) =>
    `<button type="button" class="ltype ${edit.lpart === k ? "on" : ""}" aria-pressed="${edit.lpart === k}" onclick="pickPart('${k}')"><b>${label}</b></button>`;
  return `<div class="lparts" role="group" aria-label="${t("Part of the day", "Phần trong ngày", "Bagian hari")}">${edit.lopts.whole ? opt("full", t("Whole day", "Cả ngày", "Sepanjang hari")) : ""}${opt("am", t("Morning", "Buổi sáng", "Pagi"))}${opt("pm", t("Afternoon", "Buổi chiều", "Siang"))}</div>`;
}
function drawPart() {
  const el = $("#lpart");
  if (el) el.innerHTML = leavePartPick();
}
// A re-render replaces the cards; keep keyboard focus on the chosen one.
function keepFocus(selector) {
  const a = document.activeElement;
  if (a && a !== document.body && a.isConnected) return;
  document.querySelector(selector)?.focus({ preventScroll: true });
}
async function previewLeave() {
  const key = id,
    k = edit.ltype,
    ask = leaveAsk(),
    seq = ++leaveSeq;
  clearTimeout(leaveTyping);
  edit.lprev = null;
  drawLeave();
  if (!ask) return;
  try {
    const p = await api("leave_preview", { id: key, type: k, ...ask });
    if (seq !== leaveSeq || key !== id || edit.ltype !== k) return;
    edit.lprev = p;
  } catch (e) {
    if (seq !== leaveSeq || key !== id || edit.ltype !== k) return;
    edit.lprev = { error: said(e.code, e.message) };
  }
  drawLeave();
}
const leaveOk = () => edit.lopts && !edit.lopts.problem && edit.lopts.kinds.length;
const leaveReady = () => !!(leaveOk() && edit.ltype && edit.lprev && !edit.lprev.error);
function leaveKinds() {
  const o = edit.lopts;
  if (!o) return `<p class="muted" role="status">${t("Getting the kinds of leave…", "Đang tải các loại nghỉ…", "Mendapatkan jenis cuti…")}</p>`;
  if (o.problem) return `<p class="lprob">${ico("alert", 16)}<span>${esc(said(o.problem_code, o.problem))}</span></p>`;
  if (!o.kinds.length)
    return `<p class="lprob">${ico("info", 16)}<span>${t("This person has no kind of leave that can be chosen here. Ask HR.", "Người này không có loại nghỉ nào có thể chọn ở đây. Hãy hỏi bộ phận nhân sự.", "Orang ini tidak memiliki cuti yang dapat dipilih di sini. Tanya HR.")}</span></p>`;
  return (
    `<div class="ltypes" role="group" aria-label="${t("Kind of leave", "Loại nghỉ", "Jenis cuti")}">` +
    o.kinds
      .map((k) => {
        const none = k.counted && !(k.left > 0),
          on = edit.ltype === k.id;
        const sub = k.counted
          ? none
            ? k.left_unit === "hour"
              ? t("No hours left", "Hết giờ nghỉ", "Tidak ada jam tersisa")
              : t("No days left", "Hết ngày nghỉ", "Tidak ada hari lagi")
            : k.left_unit === "hour"
              ? hoursLeft(k.left)
              : daysLeft(k.left)
          : k.unpaid
            ? t("Unpaid · not counted", "Không lương · không trừ ngày", "Belum dibayar · tidak dihitung")
            : t("Not counted", "Không trừ ngày", "Tidak dihitung");
        return `<button type="button" class="ltype ${on ? "on" : ""} ${none ? "none" : ""}" data-k="${k.id}" aria-pressed="${on}" ${none ? "disabled" : ""} onclick="pickLeave(${k.id})"><b>${esc(k.name)}</b><small>${sub}</small></button>`;
      })
      .join("") +
    "</div>" +
    (o.partly ? `<p class="lmore">${t("This person already has leave for part of this day.", "Người này đã có đơn nghỉ cho một phần của ngày này.", "Orang ini sudah mendapat cuti sebagian hari ini.")}</p>` : "")
  );
}
function leaveSum() {
  const p = edit.lprev,
    r = cur();
  if (!leaveOk()) return "";
  if (!edit.ltype) return `<p>${ico("info", 16)}<span>${t("Choose the kind of leave.", "Chọn loại nghỉ.", "Pilih jenis cuti.")}</span></p>`;
  if (!leaveAsk())
    return `<p>${ico("info", 16)}<span>${edit.lpart === "hours" ? t("Choose the start and end time.", "Chọn giờ bắt đầu và giờ kết thúc.", "Pilih waktu mulai dan berakhir.") : t("Choose morning or afternoon.", "Chọn buổi sáng hoặc buổi chiều.", "Pilih pagi atau sore hari.")}</span></p>`;
  if (!p) return `<p role="status">${ico("clock", 16)}<span>${t("Checking…", "Đang kiểm tra…", "Sedang memeriksa…")}</span></p>`;
  if (p.error) return `<p class="lprob">${ico("alert", 16)}<span>${esc(p.error)}</span></p>`;
  const day = date(r.date, true),
    names = esc(p.names);
  const kind = esc(p.kind),
    on = language === "id" ? " pada " + day : language === "vi" ? " vào " + day : " on " + day,
    size = " (" + amountText(p.amount, p.unit) + ")";
  let what;
  if (p.part === "hours") what = kind + " " + hm(p.hours[0]) + "–" + hm(p.hours[1]) + on + size + ".";
  else if (p.part !== "full")
    what =
      (language === "id" ? `${kind} setengah hari (${partText(p)})` : language === "vi" ? `Nửa ngày (${partText(p)}) ${kind}` : `Half day (${partText(p)}) of ${kind}`) + on + (p.amount === 0.5 ? "" : size) + ".";
  else what = daysText(p.amount) + (language === "en" ? " of " : " ") + kind + on + ".";
  if (p.counted && p.after != null)
    what += " " + (language === "id" ? "Sisa setelah pengajuan ini " + amountText(p.after, p.unit) + "." : language === "vi" ? "Còn " + amountText(p.after, p.unit) + " sau đơn này." : amountText(p.after, p.unit) + " left after this.");
  const who =
    p.self_step && p.approved
      ? t("Your choice approves this leave. Nobody else needs to approve it.", "Lựa chọn của bạn sẽ duyệt đơn nghỉ này. Không cần ai duyệt thêm.", "Pilihan Anda menyetujui cuti ini. Tidak ada orang lain yang perlu menyetujuinya.")
      : p.self_step
        ? t(`Your choice counts as your approval. It then goes to ${names}.`, `Lựa chọn của bạn được tính là bạn đã duyệt. Sau đó đơn được gửi đến ${names}.`, `Pilihan Anda dianggap sebagai persetujuan. Selanjutnya pengajuan diteruskan kepada ${names}.`)
        : p.auto
          ? t("No approval is needed. The leave is recorded at once.", "Không cần duyệt. Đơn nghỉ được ghi nhận ngay.", "Tidak diperlukan persetujuan. Cuti dicatat sekaligus.")
          : names
            ? t(`This goes to ${names} for approval.`, `Đơn được gửi đến ${names} để duyệt.`, `Pengajuan diteruskan kepada ${names} untuk disetujui.`)
            : t("This goes to the usual approver.", "Đơn được gửi đến người duyệt như thường lệ.", "Ini berlaku untuk pemberi persetujuan biasa.");
  const rest =
    p.waits ? "" : " " + t("You still need to check the rest of this day.", "Bạn vẫn cần kiểm tra phần còn lại của ngày này.", "Anda masih perlu memeriksa sisa hari ini.");
  return `<p>${ico("info", 16)}<span><b>${what}</b> ${who}${rest}</span></p>`;
}
function leavePanel() {
  if (!leaveOk()) return `<div id="lkinds">${leaveKinds()}</div>`;
  return `<div id="lkinds">${leaveKinds()}</div><div id="lpart">${leavePartPick()}</div><div id="lsum" class="lsum" aria-live="polite">${leaveSum()}</div>
 <label class="lnote" for="leavenote">${t("Note (optional)", "Ghi chú (không bắt buộc)", "Catatan (opsional)")}</label><textarea id="leavenote" class="field" rows="2" maxlength="300" placeholder="${t("For example: called in sick in the morning", "Ví dụ: gọi điện báo ốm vào buổi sáng", "Misalnya: menelepon sakit di pagi hari")}" oninput="edit.lnote=this.value">${esc(edit.lnote || "")}</textarea>`;
}
function drawLeave() {
  const pane = $("#leavepanel");
  if (!pane) return;
  if ($("#leavenote") && leaveOk()) {
    $("#lkinds").innerHTML = leaveKinds();
    $("#lsum").innerHTML = leaveSum();
  } else pane.innerHTML = leavePanel();
  const b = $("#sendLeave");
  if (b) b.disabled = !leaveReady();
  dhint();
  if (edit.ltype) keepFocus('#leavepanel .ltype[data-k="' + edit.ltype + '"]');
}
function leaveHint() {
  const o = edit.lopts,
    p = edit.lprev;
  if (!o) return "";
  if (o.problem) return t("This day cannot be sent as leave", "Không thể gửi ngày này là nghỉ phép", "Hari ini tidak dapat dikirim sebagai cuti");
  if (!o.kinds.length) return t("No kind of leave to choose", "Không có loại nghỉ để chọn", "Tidak ada izin untuk memilih");
  if (!edit.ltype) return t("Choose the kind of leave", "Chọn loại nghỉ", "Pilih jenis cuti");
  if (!leaveAsk()) return edit.lpart === "hours" ? t("Choose the times", "Chọn giờ nghỉ", "Pilih waktunya") : t("Choose morning or afternoon", "Chọn buổi sáng hoặc buổi chiều", "Pilih pagi atau sore hari");
  if (p && p.error) return t("This leave cannot be sent", "Không thể gửi đơn nghỉ này", "Cuti ini tidak dapat dikirim");
  return "";
}
const leaveButton = () =>
  `<button type="button" class="btn primary" id="sendLeave" ${leaveReady() ? "" : "disabled"} onclick="sendLeave()">${ico("send", 16)}${t("Send leave request", "Gửi đơn nghỉ", "Kirim permintaan cuti")}</button>`;
function leaveWaitText() {
  const l = facts.leave;
  return (
    (l.kind ? esc(l.kind) + " · " : "") +
    (l.waiting_for ? t("Waiting for", "Đang chờ", "Menunggu") + " " + esc(l.waiting_for) : t("Waiting for approval", "Đang chờ duyệt", "Menunggu persetujuan"))
  );
}
function leaveWaitPanel() {
  const l = facts.leave;
  return `<section class="step"><h3>${t("Leave request", "Đơn nghỉ", "Pengajuan cuti")}</h3><div class="panel lwait"><div class="dayline"><span>${t("Kind of leave", "Loại nghỉ", "Jenis cuti")}</span><b>${esc(l.kind) || "—"}</b></div><div class="dayline"><span>${t("Waiting for", "Đang chờ", "Menunggu")}</span><b>${esc(l.waiting_for) || t("The approver", "Người duyệt", "Pemberi persetujuan")}</b></div><p class="lmore">${t("No other change can be made to this day until the leave is decided. If it is refused, the day comes back for review.", "Không thể thay đổi ngày này cho đến khi đơn nghỉ được quyết định. Nếu đơn bị từ chối, ngày này sẽ quay lại để xem.", "Tidak ada perubahan lain yang dapat dilakukan sampai hari ini sampai cuti diputuskan. Jika ditolak, hari itu kembali untuk ditinjau.")}</p></div></section>`;
}
// Part-day leave does not settle the day: stay on it and show it again.
async function afterPartLeave(message) {
  const key = id;
  toast(message);
  if (!drawerOpen) return loadDays(key);
  sheetDirty = true;
  try {
    await refreshRecords();
    updateTabCounts();
  } catch (e) {
    /* the board reloads on close */
  }
  if (byId.has(key)) openDrawer(key);
  else closeDrawer();
}
// After a refused send: read the day again, keep what the manager picked
// where it is still possible, and leave the reason on screen.
async function recheckDay(text) {
  const key = id,
    old = edit;
  sheetDirty = true;
  resetEdit();
  await drawDetail();
  if (key !== id || !facts) return;
  if (facts.can_leave) {
    Object.assign(edit, { choice: "leave", lnote: old.lnote });
    displayDay();
    await loadLeave();
    if (key !== id || !facts) return;
    const kind = leaveOk() && edit.lopts.kinds.find((k) => k.id === old.ltype);
    if (kind && !(kind.counted && !(kind.left > 0))) {
      Object.assign(edit, { ltype: old.ltype, lpart: old.lpart, lfrom: old.lfrom, lto: old.lto });
      if (edit.lpart === "full" && !edit.lopts.whole) edit.lpart = "";
      drawPart();
      await previewLeave();
    }
  }
  const el = $("#err");
  if (key === id && el) el.textContent = text;
}
async function sendLeave() {
  if (busy || !leaveReady()) return;
  const r = cur(),
    row = rowName(id),
    arr = navList(),
    next = arr[arr.findIndex((x) => x.id === id) + 1]?.id,
    err = $("#err");
  busy = true;
  document.body.classList.add("busy");
  err.classList.add("pending");
  err.textContent = t("Sending…", "Đang gửi…", "Mengirim…");
  try {
    const res = await api("leave", { id, version: facts.version, type: edit.ltype, ...leaveAsk(), note: (edit.lnote || "").trim() });
    err.textContent = "";
    const message =
      plainName(row ? row.name : r.name) +
      " · " +
      (res.state === "validate" ? t("leave approved", "đã duyệt nghỉ", "cuti disetujui") : t("leave request sent", "đã gửi đơn nghỉ", "permintaan cuti terkirim"));
    if (res.waits === false) await afterPartLeave(message);
    else if (drawerOpen) await afterDrawerSave(message, next, true);
    else {
      // The To review pane: same as a saved correction there.
      toast(message);
      await loadDays(next);
    }
  } catch (e) {
    err.classList.remove("pending");
    err.textContent = said(e.code, e.message);
    // The server said no (not a lost connection): the day may have changed.
    if (e.code !== undefined) await recheckDay(err.textContent);
  } finally {
    busy = false;
    document.body.classList.remove("busy");
  }
}
/* ---------- toast with Undo ---------- */
let undoAction = null;
function toast(message, undo = null, icon = "check") {
  clearTimeout(timer);
  undoAction = undo;
  const el = $("#toast");
  el.innerHTML =
    `<span class="tk ${icon}">${ico(icon, 15)}</span><span class="tm"></span>` +
    (undo ? btn(t("Undo", "Hoàn tác", "Batalkan"), "runUndo()", "undo", "undo") : "");
  el.querySelector(".tm").textContent = message;
  timer = setTimeout(
    () => {
      el.innerHTML = "";
      undoAction = null;
    },
    undo ? 7000 : 4600,
  );
}
async function runUndo() {
  const work = undoAction;
  undoAction = null;
  clearTimeout(timer);
  $("#toast").innerHTML = "";
  if (!work) return;
  // Never drop an Undo: if another save is still running, wait for it.
  if (busy) {
    $("#toast").innerHTML = `<span class="tk check">${ico("clock", 15)}</span><span class="tm">${t("Undoing…", "Đang hoàn tác…", "Membatalkan…")}</span>`;
    while (busy) await new Promise((done) => setTimeout(done, 150));
    $("#toast").innerHTML = "";
  }
  work();
}
// The rules box for a board row, from the row's late/ded/pol/cat and the
// `rules` payload (same step match as the calculator: min <= late < max).
function rowRules(r) {
  const book = ruleBook[String(r.pol)],
    steps = (book && book.bands[r.cat]) || [];
  return {
    late: r.late,
    deduction: r.ded || 0,
    normal: r.normal || 0,
    steps,
    step: steps.findIndex((b) => r.late >= b.min && (b.max == null || r.late < b.max)),
  };
}
let seeSequence = 0;
async function seeLightDay(r) {
  const seq = ++seeSequence,
    head = `<p>${esc(r.code)} · ${esc(r.dep)} · ${date(r.date, true)}</p>`,
    waiting = () => seq === seeSequence && $("#modal").open && $("#daywait");
  dialog(
    esc(r.name),
    `<div class="day-notes" id="daywait">${head}<p role="status">${t("Getting clock records…", "Đang tải giờ chấm công…", "Mendapatkan catatan absensi…")}</p></div>`,
  );
  try {
    const full = await fullDay(r.id);
    if (!waiting()) return;
    if (full) return seeDay(r.id);
    waiting().innerHTML =
      head +
      msg(t("This day changed. Refresh the list to see it.", "Ngày này đã thay đổi. Hãy tải lại danh sách để xem.", "Hari ini berubah. Segarkan daftar untuk melihatnya.")) +
      btn(t("Refresh the list", "Tải lại danh sách", "Segarkan daftarnya"), "closeD();refreshBoard()", "btn primary full", "refresh");
  } catch (e) {
    if (waiting())
      waiting().innerHTML =
        head + msg(e.message) + btn(t("Try again", "Thử lại", "Coba lagi"), "seeDay(" + r.id + ")", "btn primary full");
  }
}
function seeDay(key) {
  const r = sheetAll.find((x) => x.id === key);
  if (!r) return;
  if (r.light) return seeLightDay(r);
  const item = (l, v) =>
    `<div class="dayline"><span>${l}</span><b>${v}</b></div>`;
  const x = r.state === "check",
    suggestion = x && r.suggest;
  const note =
    {
      absent: t(
        "No punches. Check leave, a closure or the workshop record before entering a time.",
        "Không có giờ chấm. Kiểm tra đơn nghỉ hoặc sổ xưởng trước khi nhập giờ.", "Tidak ada catatan absensi. Periksa cuti, penutupan atau catatan bengkel sebelum memasukkan waktu.",
      ),
      locked: t(
        "This day is protected. Check the approval status.",
        "Ngày đã khóa. Kiểm tra trạng thái duyệt.", "Hari ini dilindungi. Periksa status persetujuan.",
      ),
      unclear: t(
        "Check the times against the workshop record.",
        "Đối chiếu giờ với sổ của xưởng.", "Periksa waktu dengan catatan bengkel.",
      ),
      missing: t(
        "There is only one clock record. Ask the worker or the team leader for the right time before you add it.",
        "Chỉ có một lần chấm. Hỏi nhân viên hoặc tổ trưởng giờ đúng trước khi thêm.", "Hanya ada satu catatan absensi. Tanyakan kepada pekerja atau pemimpin tim waktu yang tepat sebelum Anda menambahkannya.",
      ),
      double: t(
        "Two taps are close together. If both were at the end of one shift, use the last exit.",
        "Hai lần chấm gần nhau. Nếu cùng kết thúc một ca, dùng giờ ra cuối.", "Dua keran saling berdekatan. Jika keduanya berada di akhir sif yang sama, gunakan pintu keluar terakhir.",
      ),
      night: t(
        "The evening punch and the next morning fit a night shift. Check both dates before using this pair.",
        "Giờ tối và sáng hôm sau phù hợp với ca đêm. Kiểm tra cả hai ngày.", "Catatan absensi sore dan keesokan paginya sesuai dengan sif malam. Periksa kedua tanggal sebelum menggunakan pasangan ini.",
      ),
      shift: t(
        "Check the shift and the first and last punches.",
        "Kiểm tra ca làm và lần chấm đầu, cuối.", "Periksa sif dan catatan absensi pertama dan terakhir.",
      ),
      overlap: t(
        "Check the previous shift first. Use the morning time once only.",
        "Xem ca trước. Chỉ dùng giờ sáng một lần.", "Periksa sif sebelumnya terlebih dahulu. Gunakan waktu pagi hari sekali saja.",
      ),
      draft: t(
        "The roster needs to be published first.",
        "Cần công bố lịch làm việc trước.", "Daftarnya perlu dipublikasikan terlebih dahulu.",
      ),
    }[r.k] ||
    t(
      "Check the clock records with your team.",
      "Kiểm tra giờ chấm công với nhóm.", "Periksa catatan absensi dengan tim Anda.",
    );
  const detail = byId.get(key);
  const link =
    detail && r.state !== "yes" && r.state !== "ready"
      ? btn(
          suggestion
            ? t("Check suggestion", "Xem đề xuất", "Periksa saran")
            : t("Open review", "Mở chi tiết", "Buka tinjauan"),
          "closeD();openDrawer(" + key + ")",
          "btn primary full",
          "",
          "arrow",
        )
      : "";
  dialog(
    esc(r.name),
    `<div class="day-notes"><p>${esc(r.code)} · ${esc(r.dep)} · ${date(r.date, true)}</p>
 ${manageButton(r)}
 ${item(t("Shift", "Ca làm", "Sif"), esc(r.shift))}${item(t("Clock records", "Giờ chấm công", "Catatan absensi"), r.taps.map((x) => esc(x.replace(/^(\d\d:\d\d):\d\d/, "$1"))).join(" · ") || "—")}
 ${r.normal != null ? item(t("Normal hours", "Giờ thường", "Jam biasa"), dur(r.normal)) + item(t("Unpaid break", "Nghỉ không lương", "Istirahat yang tidak dibayar"), dur(r.breaks)) + item(t("Calculated overtime", "Giờ tăng ca đã tính", "Hasil hitung lembur"), dur(r.ot)) + item(t("Approved overtime", "Tăng ca đã duyệt", "Waktu lembur yang disetujui"), dur(r.approved)) : ""}
 ${x ? `<div class="boxnote"><b>${ico("help")}${suggestion ? t("Suggested match", "Ca đề xuất", "Pertandingan yang disarankan") : t("Check first", "Cần kiểm tra", "Periksa dulu")}</b>${note}${suggestion ? `<p><strong>${esc(suggestion.first.slice(11, 16))} → ${esc(suggestion.last.slice(11, 16))}${suggestion.last.slice(0, 10) > r.date ? " +1" : ""}</strong></p>${suggestion.label ? "<p>" + t("Suggested shift", "Ca đề xuất", "Sif yang disarankan") + " · " + esc(suggestion.label) + "</p>" : ""}${suggestion.examples ? "<p>" + t("An estimate only. The same time appears on", "Chỉ là ước tính. Giờ này xuất hiện trong", "Hanya perkiraan. Waktu yang sama muncul") + " " + suggestion.examples + " / " + suggestion.total + " " + t("recent shifts. Check the signed form first.", "ca gần đây. Hãy kiểm tra phiếu đã ký.", "sif terkini. Periksa formulir yang ditandatangani terlebih dahulu.") + "</p>" : ""}<small>${t("Check this pair and add a reason. It will go to an attendance manager.", "Kiểm tra giờ và thêm lý do. Đề xuất sẽ được gửi cho quản lý chấm công.", "Periksa pasangan ini dan tambahkan alasannya. Ini akan pergi ke manajer kehadiran.")}</small>` : ""}</div>` : ""}
 ${r.late > 0 ? rulesBox(rowRules(r)) : ""}
 ${r.state === "wait" ? "<p>" + (r.leave === "wait" ? t("A leave request was sent for this day. It is waiting for approval.", "Đã gửi đơn nghỉ cho ngày này. Đơn đang chờ duyệt.", "Permintaan cuti telah dikirim untuk hari ini. Itu sedang menunggu persetujuan.") : r.live ? t("This shift is still running. You can check the day after it ends.", "Ca này vẫn đang diễn ra. Bạn có thể kiểm tra sau khi hết ca.", "Sif ini masih berjalan. Anda dapat memeriksanya sehari setelah itu berakhir.") : t("Waiting for an update or a manager to check this day.", "Đang chờ cập nhật hoặc quản lý kiểm tra.", "Menunggu pembaruan atau manajer untuk memeriksa hari ini.")) + "</p>" : ""}
 ${r.state === "yes" ? "<p>" + t("Confirmed by", "Đã xác nhận bởi", "Dikonfirmasi oleh") + " " + esc(r.by) + "</p>" : ""}
 ${r.state === "ready" ? btn(t("Confirm this day", "Xác nhận ngày này", "Konfirmasikan hari ini"), "askDays(" + key + ")", "btn primary full", "check") : link}</div>`,
  );
}
let suggestionFor = null;

document.addEventListener("DOMContentLoaded", () => startDayReview(), {once:true});
