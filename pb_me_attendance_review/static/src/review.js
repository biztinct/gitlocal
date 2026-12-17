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
let vi = false,
  team = -1,
  from = "",
  to = "",
  tab = 0,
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
const t = (a, b) => (vi ? b : a),
  tabs = () => [
    t("To review", "Cần xem"),
    t("Waiting", "Đang chờ"),
    t("Reviewed", "Đã xem"),
  ],
  issues = () => ({
    shift: t("Check the shift", "Kiểm tra ca làm"),
    missing: t("Check punches", "Kiểm tra giờ"),
    night: t("Check the night shift", "Kiểm tra ca đêm"),
    ot: t("Check overtime", "Kiểm tra tăng ca"),
    double: t("Two clock-outs", "Hai lần chấm giờ ra"),
    draft: t("Unpublished shift", "Ca chưa công bố"),
    locked: t("Day locked", "Ngày đã khóa"),
    overlap: t("Shifts overlap", "Hai ca trùng giờ"),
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
    (Math.floor(n / 60) || !n ? Math.floor(n / 60) + t(" h", " giờ") : "") +
    (n % 60 ? " " + (n % 60) + t(" min", " phút") : "");
const date = (d, full = false) =>
    new Date(d + "T12:00:00").toLocaleDateString(vi ? "vi-VN" : "en-GB", {
      day: "numeric",
      month: "short",
      ...(full ? { weekday: "short", year: "numeric" } : {}),
    }),
  period = () =>
    modeOf(from, to) === "month" ? fullMonth(from) : interval(from, to);
const allowed = () => teams(),
  who = () =>
    team === -1
      ? hr()
        ? t("All teams", "Tất cả nhóm")
        : t("My teams", "Nhóm của tôi")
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
function go(n) {
  tab = n;
  resetList();
}
function render() {
  document.documentElement.lang = vi ? "vi" : "en";
  document.title = t("Attendance review", "Duyệt chấm công") + " · My Payobook";
  $("#header").innerHTML =
    `<div class="shell between"><div class="logo"><span class="brand">P</span>My Payobook<span class="org">${esc(session.company)}</span></div><div class="row">${btn('<span class="guideText">' + t("Quick guide", "Hướng dẫn") + "</span>", "guide()", "plain", "help", "", t("Quick guide", "Hướng dẫn"))}${btn(t("Tiếng Việt", "English"), "vi=!vi;render()", "plain", "globe")}<span class="split"></span><div class="profile">${avatar(session.user, 0)}<span>${esc(session.user)}<small>${hr() ? t("Attendance manager", "Quản lý chấm công") : t("Team manager", "Quản lý nhóm")}</small></span></div></div></div>`;
  const all = scope(),
    counts = tabs().map((_, i) => all.filter((r) => r.status === i).length);
  $("#main").className = "shell" + (mobile ? " showcase" : "");
  $("#main").innerHTML =
    `<div class="crumb row">${ico("home", 15)} ${ico("right", 13)} <a href="/my">${t("Home", "Trang chủ")}</a>${hr() ? "" : ' / <a href="/my/team">' + t("My team", "Nhóm của tôi") + "</a>"}${ico("right", 13)}<span class="v">${t("Attendance review", "Duyệt chấm công")}</span></div>
 <div class="heading between"><div class="row"><h1>${t("Attendance review", "Duyệt chấm công")}</h1></div><div class="row">${btn(who(), "teamPicker()", "btn", "users", "down")}${btn(period(), "dates()", "btn", "calendar", "down")}</div></div>
 <div class="box tabs">${tabs()
   .map(
     (x, i) =>
       `<button aria-pressed="${i === tab}" class="tab ${i === tab ? "on" : ""}" onclick="go(${i})">${ico(["inbox", "msg", "done"][i], 18)}${x}<em>${counts[i]}</em></button>`,
   )
   .join("")}
 <div class="row meter"><svg width="34" height="34" viewBox="0 0 36 36"><circle cx="18" cy="18" r="14" fill="none" stroke="#e8eaf4" stroke-width="4"/><circle cx="18" cy="18" r="14" fill="none" stroke="#168879" stroke-width="4" pathLength="100" stroke-linecap="round" stroke-dasharray="${all.length ? (100 * counts[2]) / all.length : 0} 100"/></svg><span><b>${counts[2]} ${t("of", "/")} ${all.length}</b> <span class="muted">${t("days reviewed", "ngày đã xem")}</span></span></div></div>
 <div class="mobile between">${btn(t("Back to list", "Về danh sách"), "mobile=false;render()", "plain", "back")}<span class="muted small">${list().findIndex((r) => r.id === id) + 1} / ${list().length}</span></div>
 <div class="workspace"><aside><div class="box inbox"><div class="tools row"><label class="search">${ico("search")}<input type="search" id="query" aria-label="${t("Find an employee", "Tìm nhân viên")}" placeholder="${t("Find a name or employee ID", "Tìm tên hoặc mã nhân viên")}" value="${esc(q)}" oninput="search(this.value)"></label>${btn("", "filterOpen=!filterOpen;drawList()", "btn " + (filter || filterOpen ? "active" : ""), "filter", "", t("Filter by issue", "Lọc theo vấn đề"))}</div><div id="filters"></div><div id="listtop"></div><div id="list" class="list"></div><div id="bulk"></div></div>
<div class="aside row">${btn(t("Refresh list", "Tải lại"), "loadDays()", "muted", "history")}</div></aside>
 <section id="detail" class="box detail"></section></div>`;
  drawList();
  drawDetail();
}
function search(v) {
  q = v;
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
            (issues()[k] || t("All issues", "Tất cả vấn đề")) +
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
    `<div class="between listtop"><span class="muted">${filter ? btn(issues()[filter], "filter='';resetList(false)", "v", "", "close") : data.length + t(data.length === 1 ? " day" : " days", " ngày")}</span>${tab === 0 && data.some(canBatch) ? btn(batch ? t("Cancel", "Hủy") : t("Select several", "Chọn nhiều"), "batch=!batch;selection=[];drawList();drawDetail()", "", batch ? "close" : "multi") : ""}</div>` +
    (batch
      ? '<div class="bulkbar">' +
        t(
          "Choose up to 20 days. Check the times before saving.",
          "Chỉ chọn ca ngày đã xác minh. Kiểm tra giờ của từng người.",
        ) +
        "</div>"
      : "");
  $("#list").innerHTML =
    data
      .filter((r) => !batch || canBatch(r))
      .map(
        (r) =>
          `<button class="item ${(batch ? selection.includes(r.id) : id === r.id) ? "sel" : ""} ${batch ? "marked" : ""}" onclick="pick(${r.id})" aria-pressed="${batch ? selection.includes(r.id) : id === r.id}">${batch ? '<span class="tick">' + (selection.includes(r.id) ? ico("check", 15) : "") + "</span>" : avatar(r.name, r.id)}<span class="grow"><span class="between"><strong>${r.name}</strong><span class="date">${date(r.date)}</span></span><span class="reason"><i class="dot" style="--dot:${tab === 2 ? "#178678" : tab === 1 ? "#7864ca" : colors[r.k] || "#de8b1c"}"></i>${batch ? teams()[r.dep] : tab === 2 ? tabs()[2] : issues()[r.k]}</span></span></button>`,
      )
      .join("") ||
    `<div class="empty">${ico("search", 25)}<h3>${t("No days here", "Không có ngày nào")}</h3>${btn(t("Choose dates", "Chọn ngày"), "dates()", "btn")}</div>`;
  $("#bulk").innerHTML = batch
    ? '<div class="bulkbar">' +
      btn(
        t("Check selection", "Xem lại") + " (" + selection.length + ")",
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
  const arr = list();
  if (arr.length)
    pick(
      arr[(arr.findIndex((r) => r.id === id) + dir + arr.length) % arr.length]
        .id,
    );
}
function results(c, custom) {
  return c
    ? `<div class="results"><span class="row">${ico("clock", 16)}${t("Normal", "Giờ thường")} <b>${dur(c.normal)}</b></span><i class="divider"></i><span class="row">${t("Overtime to request", "Đề nghị tăng ca")} <b class="green">${dur(custom ?? c.overtime)}</b></span><i class="divider"></i><span class="row">${t("Unpaid break", "Nghỉ không lương")} <b>${dur(c.breaks)}</b></span></div>`
    : "";
}
function dialog(title, body) {
  $("#modal").classList.remove("timeSheet");
  $("#modal").classList.remove("calendar");
  const d = $("#modal");
  d.innerHTML =
    '<div class="dialoghead between"><h2 id="dialogtitle">' +
    title +
    "</h2>" +
    btn("", "closeD()", "icon", "close", "", t("Close", "Đóng")) +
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
    t("Choose a team", "Chọn nhóm"),
    [
      hr() ? t("All teams", "Tất cả nhóm") : t("My teams", "Nhóm của tôi"),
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
  calDate(k).toLocaleDateString(vi ? "vi-VN" : "en-GB", {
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
    `<div class="unit">${btn("", "nudge(" + i + ",1)", "", "down", "", i ? t("Add one minute", "Thêm một phút") : t("Add one hour", "Thêm một giờ"))}<label class="tDigits"><input type="text" inputmode="numeric" autocomplete="off" maxlength="2" pattern="[0-9]*" id="dig${i}" onfocus="this.select()" onclick="this.select()" oninput="readDigits(${i})" onkeydown="digitKey(event,${i})" onblur="finishDigits(this)" onpaste="pasteClock(event)"><span>${label}</span></label>${btn("", "nudge(" + i + ",-1)", "", "down", "", i ? t("Subtract one minute", "Bớt một phút") : t("Subtract one hour", "Bớt một giờ"))}</div>`;
  d.innerHTML = `<div class="tHead between"><div class="row"><span class="badge">${ico("clock", 22)}</span><div><h2 id="dialogtitle">${isIn ? t("Choose clock-in time", "Chọn giờ vào") : t("Choose clock-out time", "Chọn giờ ra")}</h2><p class="muted">${r.name} · ${r.code}</p></div></div>${btn("", "closeD()", "icon", "close", "", t("Close", "Đóng"))}</div>
 <div class="tWrap"><div class="tDay">
 ${btn(t("Same day", "Cùng ngày") + " · " + date(r.date), "switchDate(false)", "", "sun")}
 ${btn(t("Next day", "Hôm sau") + " · " + date(plus(r.date, 1)), "switchDate(true)", "", "moon")}</div>
 <div class="tPanel"><div class="between tPanelTop"><div class="row">${ico("clock", 15)} ${isIn ? t("Clock-out", "Giờ ra") : t("Clock-in", "Giờ vào")} <b id="clockInHint"></b></div><div class="tFormat">${btn(t("12 hr", "12 giờ"), "formatClock(true)", "")}${btn(t("24 hr", "24 giờ"), "formatClock(false)", "")}</div></div>
 <div class="tFace">${clockFace()}<div class="tNumbers">${unit(0, t("Hour", "Giờ"))}<span class="tColon">:</span>${unit(1, t("Minute", "Phút"))}<div class="tHalf">${btn("AM", "setHalf(0)", "")}${btn("PM", "setHalf(1)", "")}</div></div></div>
 <p class="tInfo">${t("Type the time, tap the arrows or drag the clock hands.", "Nhập giờ, chạm mũi tên hoặc kéo kim đồng hồ.")}</p></div>
 <span class="tHeading">${t("Quick times", "Chọn nhanh")}</span><div class="tQuick"></div>
 <div class="tResult" role="status" aria-live="polite"></div></div>
 <div class="tBottom row"><div class="grow tSummary"></div>${btn(t("Cancel", "Hủy"), "closeD()", "plain")}${btn(t("Use time", "Dùng giờ này"), "acceptTime()", "btn primary", "check")}</div>`;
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
    ? t("Check the hours and minutes.", "Kiểm tra giờ và phút.")
    : !validDay
      ? t(
          "Clock-out must be after clock-in. Check the date.",
          "Giờ ra phải sau giờ vào. Kiểm tra ngày.",
        )
      : t("Checking hours…", "Đang tính giờ…");
  $(".tSummary").innerHTML =
    (tm.invalid ? t("Check time", "Kiểm tra giờ") : timeLabel(tm.value)) +
    " · " +
    date(chosenDate()) +
    "<small>" +
    esc(facts.tz) +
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
          "Chọn cả hai giờ để xem kết quả.",
        );
        return;
      }
      try {
        const c = await api("preview", params);
        if (stamp !== clockSequence) return;
        result.innerHTML = [
          t("Normal", "Giờ thường"),
          t("Overtime", "Tăng ca"),
          t("Unpaid break", "Nghỉ không lương"),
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
    (r) => (team < 0 || r.dep === team) && r.status === tab,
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
    let text = date(x, true) + (num ? " · " + num + " " + tabs()[tab] : "");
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
  return `<section aria-label="${fullMonth(k)}"><div class="monthtitle">${btn("", "stepCal(-1)", "icon prev", "left", "", t("Previous month", "Tháng trước"))}${btn(fullMonth(k), "showMonths(" + i + ")", "jumper", "", "down")}${btn("", "stepCal(1)", "icon next", "right", "", t("Next month", "Tháng sau"))}</div><div class="days weekhdr">${(vi ? ["T2", "T3", "T4", "T5", "T6", "T7", "CN"] : ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]).map((w) => "<span>" + w + "</span>").join("")}</div><div class="days" onpointerleave="peekDay('')">${days}</div></section>`;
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
          ? count + " " + tabs()[tab].toLowerCase()
          : t("No records", "Không có dữ liệu")) +
        "</small>",
      "useMonth('" + k + "')",
      firstM(cal.a) === k ? "on" : "",
    );
  }).join("");
  return `<div class="yearhead">${btn("", "cal.year--;drawCal()", "icon", "left", "", t("Previous year", "Năm trước"))}<b>${cal.year}</b>${btn("", "cal.year++;drawCal()", "icon", "right", "", t("Next year", "Năm sau"))}</div><div class="months">${items}</div>${btn(t("Back to calendar", "Trở về lịch"), "cal.jump=0;drawCal()", "plain", "back")}`;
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
    day: t("Choose one day.", "Chọn một ngày."),
    week: t(
      "Pick a day to select Monday to Sunday.",
      "Chọn một ngày để lấy cả tuần từ thứ Hai đến Chủ nhật.",
    ),
    month: t(
      "Choose any day to select its full month.",
      "Chọn một ngày để lấy cả tháng.",
    ),
    range:
      part === "b"
        ? t("Now choose the end date.", "Chọn ngày kết thúc.")
        : part === "a"
          ? t("Choose a new start date.", "Chọn lại ngày bắt đầu.")
          : t(
              "Select the first and last day, or edit From and To.",
              "Chọn ngày đầu và ngày cuối hoặc sửa hai ngày ở trên.",
            ),
  };
  let modes = ["day", "week", "month", "range"]
    .map(
      (m, i) =>
        `<button class="${m === mode ? "on" : ""}" aria-pressed="${m === mode}" onclick="calMode('${m}')">${ico(["oneDay", "oneWeek", "calendar", "spanDates"][i], 16)}${(vi ? ["Ngày", "Tuần", "Tháng", "Khoảng ngày"] : ["Day", "Week", "Month", "Date range"])[i]}</button>`,
    )
    .join("");
  let ranges = `<div class="rangebar">${["a", "b"].map((key, i) => btn(ico("calendar", 18) + "<span><small>" + (i ? t("To", "Đến ngày") : t("From", "Từ ngày")) + "</small>" + (cal[key] ? pretty(cal[key]) : t("Select end date", "Chọn ngày kết thúc")) + "</span>", "editEnd('" + key + "')", part === key ? "on" : "")).join(ico("arrow", 17))}</div>`;
  let legend = `<div class="between calmeta"><span class="v" role="status">${copy[mode]}</span><span class="row"><i class="legendmark"></i>${tabs()[tab]}</span></div>`;
  let quick = `<div class="calquick">${[t("Yesterday", "Hôm qua"), t("Last week", "Tuần trước"), t("This month", "Tháng này")].map((x, i) => btn(x, "shortcut(" + i + ")", "")).join("")}${cal.scoped.length ? btn(t("Latest entry", "Mới nhất"), "shortcut(3)", "") : ""}</div>`;
  let foot = `<div class="calfoot"><div class="calsummary" aria-live="polite"><b>${b ? (mode === "month" ? fullMonth(a) : interval(a, b)) : t("Choose the end date", "Chọn ngày kết thúc")}</b><small>${b ? n + t(n === 1 ? " day" : " days", " ngày") + " &nbsp;·&nbsp; " + total + " " + tabs()[tab].toLowerCase() : pretty(a) + " → …"}</small></div>${btn(t("Cancel", "Hủy"), "closeD()", "plain")}<button class="btn primary" onclick="applyCal()" ${b ? "" : "disabled"}>${ico("check", 17)}${t("Show days", "Xem ngày")}</button></div>`;
  $("#modal").innerHTML =
    `<div class="calhead between"><div class="row"><div class="badge">${ico("calendar", 22)}</div><div><h2 id="dialogtitle">${t("Choose dates", "Chọn ngày")}</h2><div class="muted">${who()} · ${tabs()[tab]}</div></div></div>${btn("", "closeD()", "icon", "close", "", t("Close", "Đóng"))}</div><div class="calbody"><div class="calmodes">${modes}</div>${jump ? calJump() : ranges + '<div class="calgrid">' + calDays(pivot, 1) + calDays(jumpM(pivot, 1), 2) + "</div>" + legend + quick}</div>${jump ? '<div style="height:18px"></div>' : foot}`;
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
      "Kiểm tra ngày bắt đầu và ngày kết thúc.",
    );
    return;
  }
  from = a;
  to = b;
  closeD();
  resetList();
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
vi = document.documentElement.lang.startsWith("vi");
const teams = () => departments,
  chosen = () => facts.shifts.find((s) => s.id === edit.shift);
const msg = (error) => '<p role="alert" class="error">' + esc(error) + "</p>";
async function api(op, params = {}) {
  const response = await fetch("/my/team/attendance/data", {
    method: "POST",
    credentials: "same-origin",
    body: new URLSearchParams({
      csrf_token: document.body.dataset.token,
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
        "Tải lại trang và đăng nhập lại.",
      ),
    );
  const data = await response.json();
  if (data.error) throw Error(data.error);
  return data;
}
function notify(message) {
  clearTimeout(timer);
  $("#toast").textContent = message;
  timer = setTimeout(() => ($("#toast").textContent = ""), 4600);
}
async function loadDays(next) {
  ++daySequence;
  ++previewSequence;
  const old = departments[team];
  $("#main").innerHTML =
    '<div class="box empty" role="status">' +
    t("Loading attendance…", "Đang tải chấm công…") +
    "</div>";
  try {
    session = await api("list");
    departments = [...new Set(session.days.map((r) => r.dep))].sort().map(esc);
    team = departments.indexOf(old);
    records = session.days.map((r) => ({
      ...r,
      name: esc(r.name),
      code: esc(r.code),
      dep: departments.indexOf(esc(r.dep)),
    }));
    byId = new Map(records.map((r) => [r.id, r]));
    if (!from) {
      const start = records.find((r) => !r.status)?.date || session.today;
      from = firstM(start);
      to = lastM(start);
    }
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
      btn(t("Try again", "Thử lại"), "loadDays()", "btn primary") +
      "</div>";
  }
}
function resetEdit() {
  facts = null;
  edit = {};
  ++daySequence;
  ++previewSequence;
}
function guide() {
  dialog(
    t("Review a day", "Duyệt một ngày"),
    [
      t(
        "Choose a team and dates. Find a person by name or employee ID.",
        "Chọn nhóm và khoảng ngày. Tìm theo tên hoặc mã nhân viên.",
      ),
      t(
        "Check the original clock times. A night shift belongs to the day it started.",
        "Kiểm tra giờ chấm công gốc. Ca đêm tính vào ngày bắt đầu ca.",
      ),
      t(
        "Choose the shift. For a missing time, check the signed form before entering it.",
        "Chọn ca. Xem phiếu đã ký trước khi bổ sung giờ còn thiếu.",
      ),
      t(
        "Add a reason and check the hours. Changes to punches follow your approval rules. Overtime is approved separately.",
        "Nhập lý do và kiểm tra giờ. Thay đổi giờ chấm công theo quy trình phê duyệt. Tăng ca được duyệt riêng.",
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
    (s.end <= s.start ? t(" next day", " hôm sau") : "")
  );
}
function chooseShift() {
  dialog(
    t("Choose the shift", "Chọn ca làm"),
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
        ? t("Select days on the left", "Chọn ngày bên trái")
        : t("No days here", "Không có ngày nào")) +
      "</h2><p>" +
      (batch
        ? t(
            "Check each shift before saving.",
            "Kiểm tra từng ca trước khi lưu.",
          )
        : t("Try another date or filter.", "Chọn ngày hoặc bộ lọc khác.")) +
      "</p></div>";
    return;
  }
  if (facts && edit.id === id) return displayDay();
  el.innerHTML =
    '<div class="empty" role="status">' +
    t("Getting clock records…", "Đang tải giờ chấm công…") +
    "</div>";
  try {
    const f = await api("detail", { id });
    if (seq !== daySequence) return;
    facts = f;
    edit = makeEdit(r, f);
    edit.reason = f.proposal ? f.log[0].reason : "";
    if (!facts.proposal) {
      if (f.saved.length === 2) [edit.first, edit.last] = f.saved;
      else fillTimes();
    }
    displayDay();
  } catch (e) {
    if (seq === daySequence)
      el.innerHTML =
        '<div class="empty">' +
        msg(e.message) +
        btn(t("Try again", "Thử lại"), "drawDetail()") +
        "</div>";
  }
}
function historyPanel() {
  const names = {
    ask: t("Asked for help", "Đã hỏi"),
    suggest: t("Suggested a change", "Đã đề xuất"),
    save: t("Saved", "Đã lưu"),
    submit: t("Sent for approval", "Đã gửi duyệt"),
    publish: t("Published", "Đã công bố"),
    return: t("Returned", "Đã trả lại"),
    refuse: t("Declined", "Từ chối"),
    reopen: t("Reopened", "Đã mở lại"),
  };
  return !facts.log.length
    ? ""
    : `<details class="log" ${tab === 1 ? "open" : ""}><summary>${ico("history")} ${t("Review history", "Lịch sử xử lý")} (${facts.log.length}) ${ico("down")}</summary>${facts.log.map((e) => `<entry><b>${esc(e.user)} · ${names[e.action]}</b> <small class="muted">${esc(e.at)}</small><p>${esc(e.reason)}</p>${e.times ? esc(e.times) : ""}</entry>`).join("")}</details>`;
}
function displayDay() {
  let r = cur(),
    el = $("#detail"),
    s = chosen(),
    done = tab === 2,
    draft = facts.state === "draft",
    waiting = facts.pending && !hr(),
    locked = !!facts.guard;
  let read = done || draft || waiting || locked || facts.submitted,
    canEdit = !read && s;
  const stamp = (key) => {
    const v = edit[key],
      text = v
        ? v.slice(11, 16) +
          (v.slice(0, 10) > r.date ? t(" next day", " hôm sau") : "")
        : t("Choose time", "Chọn giờ");
    return canEdit
      ? `<button id="${key}Time" onclick="openTime('${key}')">${text} ${ico("edit", 16)}</button>`
      : "<b>" + (v ? text : "—") + "</b>";
  };
  const title = done
    ? t("Day reviewed", "Đã xem ngày này")
    : locked
      ? t("This day is protected", "Ngày đã được bảo vệ")
      : draft
        ? t("Is this the planned shift?", "Đây có phải ca đã xếp?")
        : facts.submitted
          ? t("Check the corrected times", "Kiểm tra giờ đã sửa")
          : waiting
            ? t("Waiting for review", "Đang chờ duyệt")
            : !edit.first || !edit.last
              ? t("What time did they work?", "Giờ làm việc là khi nào?")
              : t("Is this the right shift?", "Ca làm này đúng không?");
  const desc = done
    ? t("The original clock times are kept.", "Giờ gốc vẫn được giữ.")
    : locked
      ? esc(facts.guard)
      : draft
        ? t(
            "Publish the roster before checking hours.",
            "Công bố lịch trước khi kiểm tra giờ.",
          )
        : facts.stale
          ? t(
              "This day changed. Return it for another check.",
              "Dữ liệu đã thay đổi. Hãy trả lại để kiểm tra.",
            )
          : !edit.first || !edit.last
            ? t(
                "Check the signed correction form before adding a time.",
                "Xem phiếu điều chỉnh đã ký trước khi thêm giờ.",
              )
            : t(
                "Compare both times with the clock records.",
                "So sánh cả hai giờ với dữ liệu gốc.",
              );
  const history = facts.punches
    .map((p) => date(p.slice(0, 10)) + " · " + p.slice(11))
    .join("<br>");
  const back = btn(
    t("Back to review", "Về danh sách cần xem"),
    "go(0)",
    "btn primary",
    "back",
  );
  const ask = btn(
    t("Ask for help", "Nhờ hỗ trợ"),
    "reasonDialog('ask')",
    "btn",
    "msg",
  );
  const sendBack = btn(
    t("Return to team", "Trả lại nhóm"),
    "reasonDialog('return')",
    "btn",
    "msg",
  );
  let actions = done
    ? (hr() && !locked
        ? btn(t("Reopen", "Mở lại"), "reasonDialog('reopen')", "btn", "history")
        : "") + back
    : waiting
      ? back
      : (list().length > 1
          ? btn(t("Skip for now", "Để sau"), "move()", "plain", "", "right")
          : "") +
        (facts.pending && hr() && !facts.submitted
          ? sendBack
          : !hr()
            ? ask
            : "") +
        (draft && hr() && !locked
          ? btn(
              t("Publish shift", "Công bố ca"),
              "reasonDialog('publish')",
              "btn primary",
            )
          : facts.mine && hr() && !facts.stale && !locked
            ? btn(
                t("Approve correction", "Duyệt điều chỉnh"),
                "confirmChange('approve')",
                "btn primary",
                "check",
              )
            : canEdit
              ? '<button class="btn primary" id="saveDay" disabled onclick="confirmChange(\'save\')">' +
                t("Check and save", "Kiểm tra và lưu") +
                "</button>"
              : "");

  el.innerHTML = `<div class="person between"><div class="row">${avatar(r.name, r.id)}<div><h3>${r.name}</h3><small>${r.code} · ${teams()[r.dep]}</small></div></div><div class="row"><span class="row date">${ico("calendar", 16)}${date(r.date, true)}</span>${list().length > 1 ? '<div class="row arrows">' + btn("", "move(-1)", "icon", "left", "", t("Previous", "Trước")) + btn("", "move(1)", "icon", "right", "", t("Next", "Sau")) + "</div>" : ""}</div></div>
 <div class="content cardfade"><div class="ask"><h2>${title}</h2><p>${desc}</p></div>
 ${facts.pending ? '<div class="hint dtext">' + esc(facts.log[0].reason) + "</div>" : ""}
 <div class="clockbox">
 <details><summary><span class="row">${ico("clock", 16)} ${t("Clock records", "Dữ liệu chấm công")} (${facts.punches.length})</span>${ico("down", 16)}</summary>
 <p>${esc(facts.tz)} · ${t("This day and the next day", "Ngày này và ngày hôm sau")}</p>
 <p>${history || t("No clock records", "Không có lần chấm công nào")}</p></details>
 <div class="between clocks"><div><small>${t("Clock-in", "Giờ vào")}</small>${stamp("first")}</div><div class="end"><small>${t("Clock-out", "Giờ ra")}</small>${stamp("last")}</div></div>
 <div id="bar"></div></div>
 <div class="choice"><div class="badge">${ico(s && s.start > s.end ? "moon" : "sun", 22)}</div><div class="grow"><span class="eyebrow">${edit.shift === facts.shift ? t("Roster shift", "Ca đã xếp") : t("Selected shift", "Ca đã chọn")}</span><b>${s ? shiftName(s) : t("Choose a shift", "Chọn ca")}</b></div>${!read ? btn(t("Change", "Đổi"), "chooseShift()", "btn", "", "down") : ""}</div>
 <div id="preview" aria-live="polite"></div>
 ${
   canEdit
     ? `<details class="log" ${edit.extra !== null ? "open" : ""}><summary>${t("Change overtime minutes", "Điều chỉnh số phút tăng ca")} ${ico("down", 15)}</summary>
 <p>${t("Leave this empty to use the work rules. Overtime still needs approval.", "Để trống để dùng quy định hiện tại. Tăng ca vẫn cần phê duyệt.")}</p>
 <label>${t("Minutes", "Số phút")} <input class="field" id="otinput" type="number" inputmode="numeric" step="1" min="0" max="1440" value="${edit.extra ?? ""}" oninput="edit.extra=this.value===''?null:Number(this.value);previewDay()"></label></details>
 <label class="formlabel">${t("Reason", "Lý do")}<input id="why" class="field" maxlength="500" placeholder="${t("Why is this correct?", "Vì sao thông tin này đúng?")}" oninput="edit.reason=this.value" value="${esc(edit.reason)}"></label>`
     : ""
 }
 ${historyPanel()}<p id="err" class="error" role="alert"></p></div><div class="actions">${actions}</div>`;
  if (facts.submitted && !done) {
    const p = document.createElement("p");
    p.className = "hint";
    p.textContent =
      t("Waiting for approval", "Đang chờ duyệt") +
      (facts.waiting_for ? " · " + facts.waiting_for : "");
    $(".ask").append(p);
    if (facts.request) {
      const a = document.createElement("a");
      a.href = "/my/team/approvals/" + facts.request;
      a.textContent = t("View approval", "Xem yêu cầu");
      a.className = "btn";
      $(".actions").prepend(a);
    }
  }
  if (done)
    $("#preview").innerHTML =
      '<div class="results">' +
      t("Normal", "Giờ thường") +
      " <b>" +
      dur(Math.round(facts.normal * 60)) +
      "</b> · " +
      t("Overtime", "Tăng ca") +
      " <b>" +
      dur(Math.round(facts.overtime * 60)) +
      "</b></div>";
  else if (!draft && !locked && s) previewDay();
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
  return `<div class="timeline" aria-hidden="true">${html}</div><div class="legend"><span><i class="segment"></i>${t("Normal time", "Giờ thường")}</span><span><i class="segment free"></i>${t("Break", "Giờ nghỉ")}</span><span><i class="segment ot"></i>${t("Extra time", "Giờ thêm")}</span></div>`;
}
let currentPreview, previewTimer;
function previewDay() {
  const n = ++previewSequence,
    save = $("#saveDay"),
    box = $("#preview");
  clearTimeout(previewTimer);
  currentPreview = null;
  const approve = document.querySelector('.actions button[onclick*="approve"]');
  if (approve) approve.disabled = true;
  if (save) save.disabled = true;
  $("#bar").innerHTML = "";
  if (!edit.first || !edit.last) {
    box.textContent = t(
      "Choose both times to see the hours.",
      "Chọn cả hai giờ để xem kết quả.",
    );
    return;
  }
  box.textContent = t("Checking hours…", "Đang tính giờ…");
  previewTimer = setTimeout(async () => {
    try {
      const c = await api("preview", edit);
      if (n !== previewSequence) return;
      currentPreview = c;
      if (approve) approve.disabled = !!c.warning || facts.stale;
      $("#bar").innerHTML = bar(c);
      box.innerHTML =
        results(c) +
        `<details class="log"><summary>${ico("help", 15)} ${t("How were these hours counted?", "Số giờ này được tính thế nào?")}</summary><p>${t("Time worked after breaks", "Thời gian làm việc sau giờ nghỉ")} · ${dur(c.worked)}<br>${t("Late deduction", "Trừ do đi muộn")} · ${dur(c.deduction)}<br>${t("Night hours included", "Trong đó giờ đêm")} · ${dur(c.night)}</p><p>${t("Work rules decide which hours count. Overtime still needs approval.", "Giờ được tính theo quy định làm việc. Tăng ca vẫn cần duyệt.")}</p></details>` +
        (c.warning ? msg(c.warning) : "");
      if (save) {
        save.disabled = !!c.warning || facts.stale;
        save.textContent =
          hr() && c.correction
            ? t("Send correction", "Gửi điều chỉnh")
            : hr()
              ? t("Confirm shift", "Xác nhận ca")
              : t("Suggest change", "Đề xuất sửa");
      }
    } catch (e) {
      if (n === previewSequence) box.innerHTML = msg(e.message);
    }
  }, 160);
}
function reasonDialog(op) {
  const title = {
    ask: t("Ask for help", "Nhờ hỗ trợ"),
    return: t("Return to team", "Trả lại nhóm"),
    reopen: t("Review this day again", "Xem lại ngày này"),
    publish: t("Publish this roster day", "Công bố ngày này"),
  }[op];
  dialog(
    title,
    `<p>${cur().name} · ${date(cur().date, true)}</p>${op === "reopen" ? "<p>" + t("The saved hours stay in place until a new change is accepted.", "Giờ đã lưu vẫn giữ nguyên cho đến khi thay đổi mới được chấp nhận.") + "</p>" : ""}<label>${t("Reason", "Lý do")}<textarea class="field" id="message" maxlength="500">${esc(edit.reason)}</textarea></label>` +
      btn(title, "commitDay('" + op + "')", "btn primary full"),
  );
}
function confirmChange(op) {
  if (op === "save" && !edit.reason.trim()) {
    $("#err").textContent = t("Add a short reason.", "Vui lòng nhập lý do.");
    $("#why").focus();
    return;
  }
  let title =
    op === "approve"
      ? t("Approve correction", "Duyệt điều chỉnh")
      : hr() && currentPreview?.correction
        ? t("Send correction", "Gửi điều chỉnh")
        : hr()
          ? t("Save to timesheets", "Lưu vào bảng công")
          : t("Send suggestion", "Gửi đề xuất");
  dialog(
    title,
    `<h3>${cur().name}</h3><p>${date(cur().date, true)} · ${shiftName(chosen())}</p><p>${edit.first} → ${edit.last}</p>${results(currentPreview)}<p>${esc(edit.reason || facts.log[0]?.reason)}</p><p>${t("Overtime is approved separately.", "Tăng ca được duyệt riêng.")}</p>` +
      btn(title, "commitDay('" + op + "')", "btn primary full", "check"),
  );
}
async function commitDay(op) {
  if (busy) return;
  const reason = ($("#message")?.value || edit.reason || "").trim();
  if (!reason && op !== "approve") {
    $("#warn").textContent = t("Add a short reason.", "Vui lòng nhập lý do.");
    return;
  }
  const arr = list(),
    next = arr[arr.findIndex((r) => r.id === id) + 1]?.id;
  busy = true;
  document.body.classList.add("busy");
  $("#warn").textContent = t("Saving…", "Đang lưu…");
  try {
    const res = await api(
      op,
      op === "batch" ? { items: batchPlans, reason } : { ...edit, reason },
    );
    closeD();
    notify(
      res.attention
        ? t(
            "Check Approvals. This change could not be applied.",
            "Kiểm tra mục Phê duyệt. Không thể áp dụng thay đổi.",
          )
        : res.sent
          ? t("Sent for review", "Đã gửi duyệt")
          : t("Saved", "Đã lưu"),
    );
    await loadDays(next);
  } catch (e) {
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
    notify(t("Choose 1 to 20 days.", "Chọn từ 1 đến 20 ngày."));
    return;
  }
  const title = t("Check selected days", "Kiểm tra các ngày đã chọn");
  dialog(
    title,
    '<p id="checking">' + t("Checking hours…", "Đang kiểm tra…") + "</p>",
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
          t("Check this day on its own.", "Kiểm tra riêng ngày này."),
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
          t("Check this day on its own.", "Kiểm tra riêng ngày này."),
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
        ? `<label>${t("Reason", "Lý do")}<textarea id="message" class="field" maxlength="500"></textarea></label>` +
          btn(
            t("Confirm selected days", "Xác nhận các ngày đã chọn"),
            "commitDay('batch')",
            "btn primary full",
          )
        : btn(t("Change selection", "Chọn lại"), "closeD()", "btn")),
  );
}
loadDays();
