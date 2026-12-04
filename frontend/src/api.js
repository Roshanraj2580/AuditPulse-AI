const API_BASE = "";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json();
}

export const formatINR = (val) => {
  const num = Number(val || 0);
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(num);
};

export const api = {
  getOverview: () => request("/api/overview"),
  getFindings: (severity) =>
    request(`/api/findings${severity && severity !== "All" ? `?severity=${encodeURIComponent(severity)}` : ""}`),
  getForensics: (limit = 50, costCenter = "") =>
    request(`/api/forensics?limit=${limit}${costCenter ? `&cost_center=${encodeURIComponent(costCenter)}` : ""}`),
  getControls: (limit = 50) => request(`/api/controls?limit=${limit}`),
  investigate: (question) =>
    request("/api/agent/investigate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    }),
  runSql: (sql, limit = 100) =>
    request("/api/sql", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sql, limit }),
    }),
  uploadInvoicesCsv: async (file) => {
    const formData = new FormData();
    formData.append("file", file);
    return request("/api/upload/invoices", {
      method: "POST",
      body: formData,
    });
  },
  resetAudit: () => request("/api/audit/reset", { method: "POST" }),
};
