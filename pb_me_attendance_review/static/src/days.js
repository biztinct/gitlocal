/* Shared day desk, also opened from the Workforce day drawer. */
let dayPeople = [],
  dayIndex,
  dayData,
  daySequenceId = 0,
  dayBusy = false,
  dayChanged = false;
const desk = document.createElement("dialog");
desk.id = "dayDesk";
desk.setAttribute("aria-labelledby", "dayTitle");
document.body.append(desk);
desk.oncancel = (e) => {
  if (dayBusy) e.preventDefault();
};
desk.onclose = () => {
  daySequenceId++;
  if (dayChanged) {
    dayChanged = false;
    if (drawerOpen) closeDrawer();
    closeD();
    loadDays();
  }
};
function calendarStaff() {
  if (sheetMode !== "all" || repeatKey) return [];
  return dayPeople.filter(
    (p) =>
      (team < 0 || esc(p.dep) === teams()[team]) &&
      norm([p.name, p.code, p.dep].join(" ")).includes(norm(q.trim())),
  );
}
function manageButton(r) {
  return `<button class="btn full day-launch" onclick="manageDays(${r.person}, '${r.date}')">${ico("grid", 16)}${t("Manage shifts, times and leave", "Quản lý ca, giờ và nghỉ phép", "Kelola sif, jam kerja, dan cuti")}</button>`;
}
async function startDayReview() {
  const query = new URLSearchParams(location.search);
  if (
    query.get("shifts") === "1" &&
    /^\d+$/.test(query.get("person")) &&
    /^\d{4}-\d{2}-\d{2}$/.test(query.get("date"))
  ) {
    from = mon(query.get("date"));
    to = plus(from, 6);
    tab = 3;
    await loadDays();
    if (session?.company) manageDays(Number(query.get("person")), query.get("date"));
  } else {
    await loadDays();
    if (query.get("shifts") === "1" && session?.company) manageDays();
  }
}
async function refreshDayIndex() {
  try {
    dayIndex = await api("day_index");
    const n = $("#dayrequests");
    if (n) n.textContent = dayIndex.waiting.length || "";
  } catch {
    dayIndex = null;
  }
}
const dayOps = () => ({
  assign: t("Assign or change shift", "Xếp hoặc đổi ca", "Tetapkan atau ubah sif"),
  times: t("Correct clock times", "Sửa giờ chấm công", "Koreksi jam absensi"),
  leave: t("Change leave", "Thay đổi nghỉ phép", "Ganti cuti"),
  remove: t("Remove a shift", "Bỏ ca", "Hapus sif"),
  pause: t("Pause automatic shifts", "Tạm dừng xếp ca tự động", "Jeda sif otomatis"),
  resume: t("Resume automatic shifts", "Tiếp tục xếp ca tự động", "Lanjutkan sif otomatis"),
  custom: t("Request a one-off shift", "Đề nghị ca riêng", "Ajukan sif khusus satu kali"),
  reopen: t("Request reopening", "Đề nghị mở lại", "Minta pembukaan kembali"),
  other: t("Add information or request a change", "Bổ sung hoặc đề nghị thay đổi", "Tambahkan informasi atau minta perubahan"),
});
const dayParts = () => ({
  cancel: t("Cancel leave for this day", "Hủy nghỉ ngày này", "Batalkan cuti untuk hari ini"),
  morning: t("Keep morning leave only", "Chỉ nghỉ buổi sáng", "Pertahankan cuti pagi saja"),
  afternoon: t("Keep afternoon leave only", "Chỉ nghỉ buổi chiều", "Hanya cuti siang"),
  full: t("Request a full day", "Xin nghỉ cả ngày", "Minta sehari penuh"),
});
const dayStates = () => ({
  waiting: t("Waiting for review", "Chờ xem xét", "Menunggu tinjauan"),
  applied: t("Applied", "Đã áp dụng", "Sudah diterapkan"),
  sent: t("Sent for approval", "Đã gửi duyệt", "Dikirim untuk persetujuan"),
  returned: t("Returned", "Đã trả lại", "Dikembalikan"),
  resolved: t("Resolved", "Đã xử lý", "Terselesaikan"),
});
function dayHead() {
  return `<div class="dialoghead between"><h2 id="dayTitle">${t("Manage shifts", "Quản lý ca", "Kelola sif")}</h2>
  <button class="icon" aria-label="${t("Close", "Đóng", "Tutup")}" onclick="desk.close()">${ico("close")}</button></div>`;
}
async function manageDays(person = 0, day = from, notice = "") {
  if (dayBusy) return;
  const seq = ++daySequenceId;
  if (!desk.open) desk.showModal();
  desk.innerHTML =
    dayHead() + `<div class="empty" role="status">${t("Opening calendar…", "Đang tải lịch…", "Membuka kalender…")}</div>`;
  try {
    if (!dayIndex) dayIndex = await api("day_index");
    if (seq !== daySequenceId) return;
    if (!person) {
      const matches = calendarStaff();
      const people = matches.length ? matches : dayIndex.people;
      const waiting = dayIndex.waiting;
      desk.innerHTML =
        dayHead() +
        `<div class="dd-list">
      ${
        waiting.length
          ? `<details open><summary>${t("Requests to check", "Yêu cầu cần xem", "Permintaan untuk memeriksa")} · ${waiting.length}</summary>
      <div class="dd-pending">${waiting.map((w) => `<button onclick="manageDays(${w.person},'${w.date}')">${esc(dayIndex.people.find((p) => p.person === w.person)?.name)} · ${date(w.date, true)}<small>${dayOps()[w.kind]}</small></button>`).join("")}</div></details>`
          : ""
      }
      <label>${t("Find a person", "Tìm nhân viên", "Cari seseorang")}<input type="search" id="daySearch" placeholder="${t("Name, employee code or team", "Tên, mã nhân viên hoặc nhóm", "Nama, kode karyawan atau tim")}"></label><div id="dayPeople"></div></div>`;
      const list = (ps) => {
        $("#dayPeople").innerHTML =
          ps
            .map(
              (p) => `<button onclick="manageDays(${p.person},'${day}')">${avatar(p.name)}
          <span>${esc(p.name)}<small>${esc(p.code)} · ${esc(p.dep)}</small></span>${ico("right", 16)}</button>`,
            )
            .join("") || `<p>${t("No matching people", "Không tìm thấy nhân viên", "Tidak ada orang yang cocok")}</p>`;
      };
      list(people);
      $("#daySearch").oninput = (e) =>
        list(
          dayIndex.people.filter((p) =>
            norm([p.name, p.code, p.dep].join(" ")).includes(norm(e.target.value.trim())),
          ),
        );
      return;
    }
    const data = await api("day_view", { person, date: day });
    if (seq !== daySequenceId) return;
    dayData = data;
    drawDayDesk(notice);
  } catch (e) {
    if (seq === daySequenceId)
      desk.innerHTML = dayHead() + `<p class="dd-list" role="alert">${esc(e.message)}</p>`;
  }
}
function dayKind(d) {
  return (
    {
      holiday: t("Public holiday", "Ngày lễ", "Hari libur nasional"),
      weekend: t("Rest day", "Ngày nghỉ", "Hari istirahat"),
      weekday: t("Working day", "Ngày làm việc", "Hari kerja"),
    }[d.kind] || ""
  );
}
function dayHistory(r) {
  const s = r.details,
    shift = dayData.choices.find((c) => c.id === s.shift),
    active = dayData.admin && r.state === "waiting",
    direct = ["times", "assign", "remove", "pause", "resume"].includes(r.kind);
  return `<article class="dd-history"><strong>${dayOps()[r.kind]} · ${dayStates()[r.state]}</strong>
    <small>${esc(r.by)} · ${date(r.first, true)}${r.last === r.first ? "" : " – " + date(r.last, true)}</small>
    ${s.shift ? `<p>${esc(shift?.name || t("Check shift", "Kiểm tra ca", "Periksa sif"))}</p>` : ""}
    ${s.part ? dayParts()[s.part] : ""}${s.start ? `${esc(s.start)} – ${esc(s.finish)}${s.next ? " +1" : ""}` : ""}
    <p>${esc(r.reason)}</p>
    ${r.decision ? `<small>${esc(r.decision)} · ${esc(r.reply || dayStates()[r.state])}</small>` : ""}
    ${r.result ? daySummary(r.result) : ""}
    ${
      active
        ? `<div class="dd-actions">${
            direct
              ? `<button class="btn primary" onclick="previewRequest(${r.id})">${t("Review request", "Xem yêu cầu", "Tinjau pengajuan")}</button>`
              : `<p>${t("Use the usual approval process first. Record the outcome here.", "Hoàn tất phê duyệt theo quy trình trước. Ghi kết quả ở đây.", "Gunakan proses persetujuan biasa terlebih dahulu. Catat hasilnya di sini.")}</p>`
          }
    <button class="btn" onclick="dayReply(${r.id},'returned')">${t("Return", "Trả lại", "Kembali")}</button>
    <button class="btn" onclick="dayReply(${r.id},'resolved')">${t("Record outcome", "Ghi kết quả", "Catat hasilnya")}</button></div>
    <div id="reply${r.id}"></div>`
        : ""
    }</article>`;
}
function drawDayDesk(notice) {
  const { person: p, days, date: k, zone, history } = dayData,
    d = days.find((x) => x.date === k),
    waiting = history.filter((r) => r.state === "waiting"),
    prev = jumpM(k, -1),
    next = jumpM(k, 1);
  desk.innerHTML =
    dayHead() +
    `<div class="dd-body"><section>
  <button class="dd-person" onclick="manageDays(0,'${k}')">${avatar(p.name)}<span>${esc(p.name)}
  <small>${esc(p.code)} · ${esc(p.dep)}</small></span>${ico("right", 15)}</button>
  <div class="between dd-month"><button class="icon" aria-label="${t("Previous month", "Tháng trước", "Bulan sebelumnya")}" onclick="manageDays(${p.person},'${prev}')">${ico("left", 16)}</button>
  <b>${fullMonth(k)}</b><button class="icon" aria-label="${t("Next month", "Tháng sau", "Bulan berikutnya")}" onclick="manageDays(${p.person},'${next}')">${ico("right", 16)}</button></div>
  <div class="dd-monthgrid">${(language === "id" ? "Sn Sl Rb Km Jm Sb Mg" : language === "vi" ? "T2 T3 T4 T5 T6 T7 CN" : "Mo Tu We Th Fr Sa Su")
    .split(" ")
    .map((s) => `<small>${s}</small>`)
    .join("")}
  ${days
    .map((x, i) => {
      const alert = x.taps.length && !x.shifts.length,
        state = alert
          ? "warn"
          : x.leave.length
            ? "away"
            : x.shifts.length
              ? "planned"
              : x.kind === "holiday"
                ? "holiday"
                : "";
      const text = [
        date(x.date, true),
        dayKind(x),
        x.shifts.map((y) => y.name).join(", ") || t("No shift", "Không có ca", "Tidak ada sif"),
        x.taps.join(", "),
      ].join(" · ");
      return `<button class="${state}" ${i ? "" : `style="grid-column:${1 + ((calDate(x.date).getUTCDay() + 6) % 7)}"`}
      title="${esc(text)}" aria-label="${esc(text)}" aria-pressed="${x.date === k}" onclick="manageDays(${p.person},'${x.date}')">${i + 1}${alert ? "!" : ""}</button>`;
    })
    .join("")}</div>
  <div class="dd-key"><span>${t("Shift", "Có ca", "Sif")}</span><span>${t("Leave", "Nghỉ phép", "Cuti")}</span><span>${t("! Check punches", "! Xem giờ chấm", "! Periksa absensi")}</span></div>
  <label>${t("Jump to date", "Đến ngày", "Lompat ke tanggal")}<input type="date" value="${k}" onchange="if(this.value)manageDays(${p.person},this.value)"></label>
  </section><section class="dd-work">
  ${notice ? `<p class="dd-notice" role="status">${esc(notice)}</p>` : ""}
  <h3>${date(k, true)} · ${dayKind(d)}</h3>
  ${history.find((r) => r.state === "applied" && ["pause", "resume"].includes(r.kind))?.kind === "pause" ? `<p class="dd-notice">${t("Automatic shifts are paused. Choose Resume automatic shifts to start again.", "Đã tạm dừng xếp ca tự động. Chọn Tiếp tục xếp ca tự động để bắt đầu lại.", "Sif otomatis dijeda. Pilih Lanjutkan sif otomatis untuk memulai lagi.")}</p>` : ""}
  <div class="dd-evidence"><b>${d.shifts.map((y) => esc(y.name) + (y.state === "draft" ? t(" · Draft", " · Nháp", " · Draf") : "")).join(", ") || t("No shift", "Không có ca", "Tidak ada sif")}</b>
  ${d.leave.length ? `<p>${d.leave.includes("validate") ? t("Approved leave", "Đã duyệt nghỉ", "Cuti yang disetujui") : t("Leave requested", "Đã xin nghỉ", "Cuti diajukan")}</p>` : ""}
  <small>${t("Clock records", "Giờ chấm công", "Catatan absensi")} · ${esc(zone)}</small>
  <strong>${d.taps.join(" · ") || t("No clock records", "Không có giờ chấm", "Tidak ada catatan absensi")}</strong>
  ${!d.shifts.length && d.taps.length ? `<p>${t("Check the previous night before assigning a shift.", "Kiểm tra ca đêm trước khi xếp ca.", "Periksa malam sebelumnya sebelum menetapkan sif.")}</p>` : ""}
  ${d.guard ? `<p>${esc(d.guard)}</p>` : ""}</div>
  ${waiting.map(dayHistory).join("")}
  <form id="dayEdit"><label>${t("What needs to change?", "Cần thay đổi gì?", "Apa yang perlu diubah?")}<select name="kind">${Object.entries(
    dayOps(),
  )
    .map(([v, l]) => `<option value="${v}">${l}</option>`)
    .join("")}</select></label>
  <div id="dayFields"></div><label>${t("Reason", "Lý do", "Alasan")}<textarea required maxlength="500" rows="2" name="reason" placeholder="${t("What did you check?", "Bạn đã kiểm tra gì?", "Apa yang kamu periksa?")}"></textarea></label>
  <div class="dd-actions"><button class="btn primary">${t("Preview change", "Xem trước", "Pratinjau perubahan")}</button></div>
  </form><div id="dayPlan" aria-live="polite"></div>
  ${
    history.length > waiting.length
      ? `<details><summary>${t("Change history", "Lịch sử thay đổi", "Ubah riwayat")} · ${history.length - waiting.length}</summary>${history
          .filter((r) => r.state !== "waiting")
          .map(dayHistory)
          .join("")}</details>`
      : ""
  }
  </section></div><div id="dayError" role="alert"></div>`;
  const form = $("#dayEdit");
  form.elements.kind.value = d.guard ? "reopen" : d.leave.length ? "leave" : "assign";
  form.elements.kind.onchange = dayFields;
  form.oninput = () => $("#dayPlan").replaceChildren();
  form.onsubmit = (e) => {
    e.preventDefault();
    previewDayChange(form);
  };
  dayFields();
}

function dayFields() {
  const { date: k, choices, days } = dayData,
    d = days.find((x) => x.date === k);
  const op = $("#dayEdit").elements.kind.value;
  const hint = {
    assign: t(
      "A range skips holidays, rest days and manual shifts. Select just one day to change it.",
      "Khoảng ngày bỏ qua ngày lễ, ngày nghỉ và ca xếp thủ công. Chọn riêng từng ngày để đổi.", "Ada rentang yang melewatkan hari libur, hari istirahat, dan sif manual. Pilih satu hari saja untuk mengubahnya.",
    ),
    remove: t(
      "A range removes only unchanged automatic shifts. Clock records stay safe. Removed days stay off the roster.",
      "Khi chọn nhiều ngày, chỉ bỏ ca tự động chưa chỉnh sửa. Giữ giờ chấm công. Lịch tự động sẽ bỏ qua các ngày đã xóa.", "Rentang hanya menghilangkan sif otomatis yang tidak berubah. Catatan absensi tetap aman. Hari yang dihapus tidak dimasukkan dalam daftar.",
    ),
    pause: t(
      "Stops new automatic shifts from this date until you resume. Only automatic shifts up to the end date below can be removed.",
      "Dừng tạo ca tự động từ ngày này đến khi tiếp tục. Chỉ bỏ ca tự động đến ngày kết thúc bên dưới.", "Menghentikan sif otomatis baru mulai tanggal ini hingga Anda melanjutkan. Hanya sif otomatis hingga tanggal akhir di bawah yang dapat dihapus.",
    ),
    resume: t(
      "The next roster run can create automatic shifts from this day.",
      "Lần xếp lịch tới có thể tạo ca từ ngày này.", "Proses roster berikutnya dapat membuat pergantian otomatis mulai hari ini.",
    ),
    times: t(
      "Use the signed form. Corrected times go for approval. Original punches stay on file.",
      "Dùng phiếu đã ký. Giờ sửa cần được duyệt. Giữ lại giờ chấm gốc.", "Gunakan formulir yang ditandatangani. Waktu yang dikoreksi harus disetujui. Catatan absensi asli tetap ada di file.",
    ),
    leave: t(
      "A manager will check this request. Leave balances change only through the leave process.",
      "Quản lý sẽ kiểm tra yêu cầu. Số dư phép chỉ thay đổi qua quy trình nghỉ phép.", "Seorang manajer akan memeriksa permintaan ini. Saldo cuti hanya berubah melalui proses cuti.",
    ),
    custom: t(
      "A manager must check the breaks and set up this shift before assigning it.",
      "Quản lý cần kiểm tra giờ nghỉ và thiết lập ca trước khi xếp.", "Seorang manajer harus memeriksa waktu istirahat dan mengatur sif ini sebelum menugaskannya.",
    ),
    reopen: t(
      "A manager will review your request. The period stays locked until it is reopened.",
      "Quản lý sẽ xem xét yêu cầu. Kỳ vẫn khóa cho đến khi được mở lại.", "Seorang manajer akan meninjau permintaan Anda. Periode ini tetap terkunci sampai dibuka kembali.",
    ),
    other: t(
      "Include the date and what you checked. A manager will review it.",
      "Ghi ngày và thông tin đã kiểm tra. Quản lý sẽ xem xét.", "Cantumkan tanggal dan apa yang Anda periksa. Seorang manajer akan meninjaunya.",
    ),
  };
  $("#dayFields").innerHTML = `${
    op === "assign"
      ? `<label>${t("Shift", "Ca làm", "Sif")}
    <select required name="shift"><option value="">${choices.length ? t("Choose a shift", "Chọn ca", "Pilih sif") : t("No shifts in this policy", "Chưa có ca trong quy định", "Tidak ada sif dalam kebijakan ini")}</option>
      ${choices.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join("")}</select></label>`
      : ""
  }
  ${
    ["times", "custom"].includes(op)
      ? `<div class="dd-pair">${["start", "finish"].map((key, i) => `<label>${i ? t("Finish", "Giờ ra", "Selesai") : t("Start", "Giờ vào", "Mulai")}<input required name="${key}" type="time"></label>`).join("")}</div>
  <label class="dd-check"><input name="next" type="checkbox">${t("Finishes next day", "Kết thúc ngày hôm sau", "Selesai keesokan harinya")}</label>`
      : ""
  }
  ${
    op === "leave"
      ? `<label>${t("Leave for this day", "Nghỉ ngày này", "Cuti pada tanggal ini")}<select name="part" required><option value="">${t("Choose", "Chọn", "Pilih")}</option>
    ${Object.entries(dayParts())
      .map(([v, l]) => `<option value="${v}">${l}</option>`)
      .join("")}</select></label>`
      : ""
  }
  ${["assign", "remove", "pause"].includes(op) ? `<label>${t("Through", "Đến hết", "Melalui")}<input type="date" name="end" value="${k}" required min="${k}" max="${plus(k, 92)}"></label>` : ""}
  <small>${hint[op]}</small>`;
}
function daySummary(plan) {
  return `<p>${t("Days selected", "Ngày đã chọn", "Hari dipilih")} · ${plan.changed.length} &nbsp; ${t("Skipped", "Bỏ qua", "Dilewati")} · ${plan.skipped.length}</p>
   ${plan.changed.length ? `<details><summary>${t("See dates", "Xem ngày", "Lihat tanggal")}</summary>${plan.changed.map((k) => `<small>${date(k, true)} · ${esc(plan.before[k].join(", ") || t("No prior shift", "Trước đó chưa có ca", "Tidak ada sif sebelumnya"))}</small>`).join("")}</details>` : ""}
   ${plan.skipped.map(([d, s]) => `<small>${date(d, true)} · ${esc(s)}</small>`).join("")}
   ${plan.checks.length ? `<p>${t("Check clock times", "Xem lại giờ chấm", "Periksa jam absensi")} · ${plan.checks.map((k) => date(k, true)).join(", ")}</p>` : ""}`;
}
function dayReply(id, decision) {
  const area = $("#reply" + id);
  area.innerHTML = `<label>${t("What happened?", "Kết quả xử lý", "Apa yang terjadi?")}<textarea maxlength="500"></textarea></label>
    <button class="btn primary">${t("Save response", "Lưu phản hồi", "Simpan respons")}</button>`;
  area.querySelector("button").onclick = () =>
    sendDay("day_decide", { request: id, decision, reason: area.querySelector("textarea").value });
}
function dayParams() {
  return { person: dayData.person.person, date: dayData.date };
}
async function dayTask(fn) {
  if (dayBusy) return;
  dayBusy = true;
  const warn = $("#dayError"),
    body = desk.querySelector(".dd-body");
  warn.textContent = t("Please wait…", "Vui lòng chờ…", "Harap tunggu…");
  body.inert = true;
  desk.querySelector(".dialoghead button").disabled = true;
  try {
    await fn();
    warn.textContent = "";
  } catch (e) {
    warn.textContent = e.message;
  } finally {
    dayBusy = false;
    body.inert = false;
    desk.querySelector(".dialoghead button").disabled = false;
  }
}
function previewRequest(id) {
  const request = dayData.history.find((r) => r.id === id);
  previewDayChange(null, request);
}
async function previewDayChange(form, request) {
  const data = form ? Object.fromEntries(new FormData(form)) : request.details;
  const params = { ...dayParams(), ...data };
  const target = request ? $("#reply" + request.id) : $("#dayPlan");
  target.replaceChildren();
  await dayTask(async () => {
    const plan = await api("day_preview", params);
    const direct = dayData.admin && ["assign", "remove", "pause", "resume", "times"].includes(data.kind);
    const stale = request && plan.signature !== data.signature;
    const allowed = !stale && (!direct || plan.changed.length || data.kind === "pause");
    const label = direct
      ? data.kind === "times"
        ? t("Send for approval", "Gửi duyệt", "Kirim untuk persetujuan")
        : t("Apply change", "Áp dụng", "Terapkan perubahan")
      : t("Send request", "Gửi yêu cầu", "Kirim permintaan");
    const result = document.createElement("div");
    result.className = "dd-plan";
    result.innerHTML = `<b>${dayOps()[data.kind]} · ${date(params.date, true)}</b>${daySummary(plan)}
      ${stale ? `<p>${t("The day has changed. Return this request for a fresh check.", "Ngày này đã thay đổi. Trả lại để kiểm tra lại.", "Hari telah berubah. Kembalikan permintaan ini untuk mendapatkan cek baru.")}</p>` : ""}
      ${allowed ? `<button class="btn primary full">${label}</button>` : ""}`;
    target.append(result);
    if (allowed)
      result.querySelector("button").onclick = () =>
        request
          ? sendDay("day_decide", { request: request.id, decision: "apply" })
          : sendDay("day_send", { ...params, signature: plan.signature });
    result.scrollIntoView({ block: "nearest" });
  });
}
async function sendDay(op, params) {
  const here = dayParams();
  let notice;
  await dayTask(async () => {
    const result = await api(op, { ...here, ...params });
    dayChanged = true;
    notice = result.checks?.length
      ? t("Shift saved. Check the clock times.", "Đã lưu ca. Kiểm tra giờ chấm.", "Sif disimpan. Periksa waktu jam.")
      : dayStates()[result.state] || t("Response saved", "Đã lưu phản hồi", "Respons disimpan");
  });
  if (notice) {
    if (new URLSearchParams(location.search).has("shifts"))
      notice += t(" · Refresh the Hours grid to see updates.", " · Tải lại bảng giờ để xem cập nhật.", " · Muat ulang tabel jam kerja untuk melihat pembaruan.");
    dayIndex = null;
    await manageDays(here.person, here.date, notice);
  }
}
