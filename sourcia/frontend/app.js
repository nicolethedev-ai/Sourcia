"use strict";

const API = "/api";
const app = document.getElementById("app");
const errorBox = document.getElementById("error");

const CRITERIA = [
  ["technical", "Kỹ năng"],
  ["experience", "Kinh nghiệm"],
  ["domain", "Lĩnh vực"],
  ["location", "Địa điểm"],
  ["availability", "Sẵn sàng"],
];
const STATUS_LABEL = {
  scored: "đã chấm",
  unverified: "chưa xác minh",
  not_applicable: "JD không yêu cầu",
};
const GATE_LABEL = {
  passed: "Đủ Must-have",
  failed: "Thiếu Must-have",
  unknown: "Chưa xác minh",
};
const KIND_LABEL = {
  must_have: "Bắt buộc",
  nice_to_have: "Ưu tiên",
  unclear: "Chưa rõ",
};

const state = {
  searchId: null,
  jobId: null,
  rows: [],
  decisions: {},
  filter: "all",
  expanded: new Set(),
};
const ui = {};

/* ---------- Tiện ích ---------- */

// Tạo phần tử DOM. Văn bản luôn đi qua createTextNode, KHÔNG dùng innerHTML (chống XSS).
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value == null || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "value") node.value = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child == null || child === false) continue;
    node.append(
      child instanceof Node ? child : document.createTextNode(String(child)),
    );
  }
  return node;
}

async function api(path, options = {}) {
  const res = await fetch(API + path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail =
        typeof body.detail === "string"
          ? body.detail
          : JSON.stringify(body.detail);
    } catch {
      /* không có nội dung JSON */
    }
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.status === 204 ? null : res.json();
}

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}
function clearError() {
  errorBox.textContent = "";
  errorBox.hidden = true;
}
function setBusy(message) {
  app.replaceChildren(el("p", { class: "busy" }, message));
}
function renderMessage(text) {
  app.replaceChildren(
    el("p", {}, text),
    el("a", { href: "#/", class: "button" }, "Tìm kiếm mới"),
  );
}

/* ---------- Màn 1: nhập JD ---------- */

function renderHome(error = "", text = "") {
  clearError();
  if (error) showError(error);
  const textarea = el("textarea", {
    rows: 14,
    placeholder: "Dán nội dung JD vào đây…",
    value: text,
  });

  async function start() {
    const jd = textarea.value.trim();
    if (jd.length < 20)
      return renderHome("JD cần có ít nhất 20 ký tự.", textarea.value);
    setBusy("Đang phân tích JD (có thể mất vài giây)…");
    try {
      const view = await api("/searches", {
        method: "POST",
        body: JSON.stringify({ text: jd }),
      });
      location.hash = `#/s/${view.search_id}`;
    } catch (e) {
      renderHome(e.message, jd);
    }
  }

  app.replaceChildren(
    el("h1", {}, "Tìm ứng viên từ JD"),
    el(
      "p",
      { class: "muted" },
      "Dán JD, kiểm tra các yêu cầu AI trích xuất, rồi xem danh sách ứng viên kèm bằng chứng.",
    ),
    textarea,
    el(
      "div",
      { class: "actions" },
      el("button", { class: "primary", onclick: start }, "Phân tích JD"),
    ),
  );
}

/* ---------- Màn 2: xác nhận yêu cầu ---------- */

function field(label, input) {
  return el("label", { class: "field" }, el("span", {}, label), input);
}

function reqRow(req, onDelete) {
  return el(
    "div",
    { class: "req-row" },
    el(
      "select",
      {
        onchange: (e) => {
          req.kind = e.target.value;
        },
      },
      ...Object.entries(KIND_LABEL).map(([value, label]) =>
        el("option", { value, selected: value === req.kind }, label),
      ),
    ),
    el("input", {
      type: "text",
      value: req.skill,
      oninput: (e) => {
        req.skill = e.target.value;
      },
    }),
    el(
      "small",
      { class: "evidence" },
      req.evidence ? `Trích từ JD: “${req.evidence}”` : "Do bạn thêm",
    ),
    el(
      "button",
      { class: "ghost", title: "Xoá yêu cầu", onclick: onDelete },
      "✕",
    ),
  );
}

function renderConfirm(view) {
  clearError();
  const ex = view.extraction;
  const reqs = (ex.requirements || []).map((r) => ({ ...r }));
  const title = el("input", { type: "text", value: ex.job_title ?? "" });
  const years = el("input", {
    type: "number",
    min: 0,
    max: 40,
    value: ex.min_years_experience ?? "",
  });
  const locations = el("input", {
    type: "text",
    value: (ex.locations || []).join(", "),
  });
  const domain = el("input", { type: "text", value: ex.domain ?? "" });
  const list = el("div", {});

  const drawReqs = () =>
    list.replaceChildren(
      ...reqs.map((r, i) =>
        reqRow(r, () => {
          reqs.splice(i, 1);
          drawReqs();
        }),
      ),
    );
  drawReqs();

  function collect() {
    const raw = years.value.trim();
    const minYears = raw === "" ? null : Number.parseInt(raw, 10);
    if (minYears !== null && Number.isNaN(minYears))
      throw new Error("Số năm kinh nghiệm phải là số nguyên.");
    return {
      job_title: title.value.trim() || null,
      min_years_experience: minYears,
      locations: locations.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      domain: domain.value.trim() || null,
      requirements: reqs
        .map((r) => ({
          skill: r.skill.trim(),
          kind: r.kind,
          evidence: r.evidence || "",
        }))
        .filter((r) => r.skill),
    };
  }

  const page = el(
    "div",
    {},
    el("h1", {}, "Xác nhận yêu cầu"),
    el(
      "p",
      { class: "muted" },
      "AI đã đề xuất các yêu cầu dưới đây. Hãy sửa cho đúng ý bạn trước khi tìm ứng viên.",
    ),
    (view.unverified_evidence || []).length
      ? el(
          "div",
          { class: "warn" },
          el(
            "strong",
            {},
            "Các câu trích dẫn sau không có nguyên văn trong JD, hãy kiểm tra kỹ:",
          ),
          el("ul", {}, ...view.unverified_evidence.map((e) => el("li", {}, e))),
        )
      : null,
    el(
      "div",
      { class: "grid" },
      field("Chức danh", title),
      field("Số năm kinh nghiệm tối thiểu", years),
      field("Địa điểm (cách nhau bằng dấu phẩy)", locations),
      field("Lĩnh vực", domain),
    ),
    el("h2", {}, "Yêu cầu"),
    list,
    el(
      "button",
      {
        onclick: () => {
          reqs.push({ skill: "", kind: "must_have", evidence: "" });
          drawReqs();
        },
      },
      "+ Thêm yêu cầu",
    ),
    el(
      "div",
      { class: "actions" },
      el(
        "button",
        { class: "primary", onclick: () => submit(true) },
        "Xác nhận và tìm ứng viên",
      ),
      el("button", { onclick: () => submit(false) }, "Huỷ"),
    ),
  );
  app.replaceChildren(page);

  async function submit(approve) {
    let body;
    try {
      body = approve
        ? { approve: true, extraction: collect() }
        : { approve: false };
    } catch (e) {
      return showError(e.message);
    }
    clearError();
    setBusy(approve ? "Đang truy xuất và chấm điểm ứng viên…" : "Đang huỷ…");
    try {
      const result = await api(`/searches/${state.searchId}/confirm`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      if (result.status === "done") await renderResults(result);
      else renderMessage("Đã huỷ lượt tìm kiếm này.");
    } catch (e) {
      app.replaceChildren(page); // giữ nguyên những gì người dùng đã sửa
      showError(e.message);
    }
  }
}

/* ---------- Màn 3: kết quả ---------- */

async function renderResults(view) {
  setBusy("Đang tải kết quả…");
  const [rows, decisions] = await Promise.all([
    api(`/jobs/${view.job_id}/ranking?limit=100`),
    api(`/jobs/${view.job_id}/decisions`),
  ]);
  Object.assign(state, {
    jobId: view.job_id,
    rows,
    decisions,
    filter: "all",
    expanded: new Set(),
  });

  ui.summary = el("p", { class: "muted" });
  ui.tabs = el("div", { class: "tabs" });
  ui.tbody = el("tbody", {});
  app.replaceChildren(
    el("h1", {}, "Kết quả"),
    ui.summary,
    el(
      "div",
      { class: "actions" },
      el("button", { onclick: downloadShortlist }, "Tải CSV Shortlist"),
    ),
    ui.tabs,
    el(
      "div",
      { class: "table-wrap" },
      el(
        "table",
        {},
        el(
          "thead",
          {},
          el(
            "tr",
            {},
            ...[
              "#",
              "Ứng viên",
              "Điểm",
              "Tin cậy",
              "Cổng Must-have",
              "Cờ",
              "Quyết định",
            ].map((h) => el("th", {}, h)),
          ),
        ),
        ui.tbody,
      ),
    ),
  );
  refreshTable();
}

function counts() {
  const values = Object.values(state.decisions);
  const shortlisted = values.filter((v) => v === "shortlisted").length;
  const rejected = values.filter((v) => v === "rejected").length;
  return {
    all: state.rows.length,
    pending: state.rows.length - shortlisted - rejected,
    shortlisted,
    rejected,
  };
}

function visibleRows() {
  return state.rows.filter((r) => {
    const d = state.decisions[r.candidate_id];
    if (state.filter === "shortlisted") return d === "shortlisted";
    if (state.filter === "rejected") return d === "rejected";
    if (state.filter === "pending") return !d;
    return true;
  });
}

function refreshTable() {
  const c = counts();
  ui.summary.textContent = `${c.all} ứng viên đã chấm. Điểm chỉ để tham khảo, quyết định cuối cùng là của bạn.`;
  ui.tabs.replaceChildren(
    ...[
      ["all", "Tất cả"],
      ["pending", "Chưa xử lý"],
      ["shortlisted", "Shortlist"],
      ["rejected", "Đã loại"],
    ].map(([key, label]) =>
      el(
        "button",
        {
          class: `tab ${state.filter === key ? "on" : ""}`,
          onclick: () => {
            state.filter = key;
            refreshTable();
          },
        },
        `${label} (${c[key]})`,
      ),
    ),
  );
  ui.tbody.replaceChildren(...visibleRows().flatMap(candidateRows));
}

function toggle(id) {
  if (state.expanded.has(id)) state.expanded.delete(id);
  else state.expanded.add(id);
  refreshTable();
}

function candidateRows(r) {
  const rank = state.rows.indexOf(r) + 1;
  const decision = state.decisions[r.candidate_id];
  const open = state.expanded.has(r.candidate_id);
  const total = r.total == null ? "n/a" : Number(r.total).toFixed(1);
  const rows = [
    el(
      "tr",
      { class: `cand ${decision || ""}` },
      el("td", {}, rank),
      el(
        "td",
        {},
        el(
          "button",
          { class: "link", onclick: () => toggle(r.candidate_id) },
          `${open ? "▾" : "▸"} ${r.full_name}`,
        ),
        el("div", { class: "sub" }, r.headline || "—"),
      ),
      el("td", { class: "num" }, total),
      el("td", { class: "num" }, `${Math.round(Number(r.coverage) * 100)}%`),
      el(
        "td",
        {},
        el("span", { class: `badge ${r.gate}` }, GATE_LABEL[r.gate]),
      ),
      el("td", { class: "num" }, (r.flags || []).length || ""),
      el("td", {}, decisionButtons(r)),
    ),
  ];
  if (open)
    rows.push(
      el("tr", { class: "detail" }, el("td", { colspan: 7 }, detailPanel(r))),
    );
  return rows;
}

function detailPanel(r) {
  const box = el("div", {});
  for (const [key, label] of CRITERIA) {
    const c = (r.criteria || {})[key];
    if (!c) continue;
    box.append(
      el(
        "div",
        { class: "crit" },
        el(
          "div",
          { class: "crit-head" },
          el("strong", {}, label),
          el("span", { class: `badge ${c.status}` }, STATUS_LABEL[c.status]),
          c.score == null ? null : el("span", {}, `${Math.round(c.score)}/100`),
        ),
        c.note ? el("div", { class: "note" }, c.note) : null,
        el("ul", {}, ...(c.evidence || []).map((line) => el("li", {}, line))),
      ),
    );
  }
  if ((r.flags || []).length) {
    box.append(
      el(
        "div",
        { class: "flags" },
        el("strong", {}, "Cờ cảnh báo"),
        el("ul", {}, ...r.flags.map((f) => el("li", {}, f))),
      ),
    );
  }
  return box;
}

function decisionButtons(r) {
  const current = state.decisions[r.candidate_id];
  const make = (value, label) =>
    el(
      "button",
      {
        class: `chip ${value} ${current === value ? "on" : ""}`,
        onclick: () => decide(r.candidate_id, current === value ? null : value),
      },
      label,
    );
  return el(
    "div",
    { class: "chips" },
    make("shortlisted", "Shortlist"),
    make("rejected", "Loại"),
  );
}

async function decide(candidateId, value) {
  clearError();
  const path = `/jobs/${state.jobId}/decisions/${candidateId}`;
  try {
    if (value === null) {
      await api(path, { method: "DELETE" });
      delete state.decisions[candidateId];
    } else {
      await api(path, {
        method: "PUT",
        body: JSON.stringify({ decision: value }),
      });
      state.decisions[candidateId] = value;
    }
    refreshTable();
  } catch (e) {
    showError(e.message);
  }
}

/* ---------- Xuất CSV ---------- */

function csvCell(value) {
  let s = String(value ?? "");
  if (/^[=+\-@\t\r]/.test(s)) s = "'" + s; // chặn "công thức" độc hại khi mở bằng Excel
  return `"${s.replaceAll('"', '""')}"`;
}

function downloadShortlist() {
  const picked = state.rows.filter(
    (r) => state.decisions[r.candidate_id] === "shortlisted",
  );
  if (!picked.length) return showError("Chưa có ứng viên nào được Shortlist.");
  const lines = [
    ["Hạng", "Tên", "Chức danh", "Tổng điểm", "Độ tin cậy", "Cổng Must-have"]
      .map(csvCell)
      .join(","),
  ];
  for (const r of picked) {
    lines.push(
      [
        state.rows.indexOf(r) + 1,
        r.full_name,
        r.headline,
        r.total,
        r.coverage,
        r.gate,
      ]
        .map(csvCell)
        .join(","),
    );
  }
  const blob = new Blob(["\ufeff" + lines.join("\r\n")], {
    type: "text/csv;charset=utf-8",
  });
  const link = el("a", {
    href: URL.createObjectURL(blob),
    download: "shortlist.csv",
  });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

/* ---------- Định tuyến theo địa chỉ ---------- */

async function route() {
  clearError();
  const match = location.hash.match(/^#\/s\/([0-9a-fA-F-]{36})$/);
  if (!match) return renderHome();
  state.searchId = match[1];
  setBusy("Đang tải…");
  try {
    const view = await api(`/searches/${state.searchId}`);
    if (view.status === "awaiting_confirmation") renderConfirm(view);
    else if (view.status === "done") await renderResults(view);
    else if (view.status === "cancelled")
      renderMessage("Lượt tìm kiếm này đã bị huỷ.");
    else
      renderMessage(
        "Lượt tìm kiếm đang được xử lý, hãy tải lại trang sau ít giây.",
      );
  } catch (e) {
    renderMessage(
      e.message.startsWith("404")
        ? "Không tìm thấy lượt tìm kiếm này."
        : `Lỗi: ${e.message}`,
    );
  }
}

window.addEventListener("hashchange", route);
route();
