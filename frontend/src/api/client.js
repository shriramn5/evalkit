let _basicAuth = null;

export function setBasicAuth(username, password) {
  _basicAuth = btoa(`${username}:${password}`);
  try {
    sessionStorage.setItem("evalkit:auth", _basicAuth);
  } catch {
    /* sessionStorage may be unavailable */
  }
}

export function loadBasicAuth() {
  try {
    _basicAuth = sessionStorage.getItem("evalkit:auth");
  } catch {
    _basicAuth = null;
  }
  return _basicAuth;
}

export function clearBasicAuth() {
  _basicAuth = null;
  try {
    sessionStorage.removeItem("evalkit:auth");
  } catch {
    /* noop */
  }
}

function headers(extra = {}) {
  const h = { "Content-Type": "application/json", ...extra };
  if (_basicAuth) h["Authorization"] = `Basic ${_basicAuth}`;
  return h;
}

async function request(method, path, { body, query } = {}) {
  let url = path;
  if (query) {
    const qs = new URLSearchParams();
    Object.entries(query).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") qs.append(k, v);
    });
    const s = qs.toString();
    if (s) url += `?${s}`;
  }
  const resp = await fetch(url, {
    method,
    headers: headers(),
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await resp.text();
  const ct = resp.headers.get("content-type") || "";
  const parsed = ct.includes("application/json") && text ? JSON.parse(text) : text;
  if (!resp.ok) {
    const err = new Error(
      typeof parsed === "object" && parsed?.detail
        ? typeof parsed.detail === "string"
          ? parsed.detail
          : JSON.stringify(parsed.detail)
        : `HTTP ${resp.status}`
    );
    err.status = resp.status;
    err.body = parsed;
    throw err;
  }
  return parsed;
}

export const api = {
  getConfig: () => request("GET", "/api/config"),
  getHealth: () => request("GET", "/api/health"),
  listSessions: (query) => request("GET", "/api/sessions", { query }),
  getSession: (sessionId) => request("GET", `/api/sessions/${encodeURIComponent(sessionId)}`),
  createEval: (body) => request("POST", "/api/evals", { body }),
  patchEval: (id, body) => request("PATCH", `/api/evals/${encodeURIComponent(id)}`, { body }),
  listEvalSets: () => request("GET", "/api/eval-sets"),
  analyze: (body) => request("POST", "/api/analyze", { body }),
  judge: (body) => request("POST", "/api/checks/judge", { body }),
  runChecks: (body) => request("POST", "/api/checks/run", { body }),

  // 003: Eval Set CRUD (the canonical names; old `*Dataset*` aliases below).
  createEvalSetEntry: (body) =>
    request("POST", "/api/eval-sets/entries", { body }),
  listEvalSetEntries: (name, query) =>
    request("GET", `/api/eval-sets/${encodeURIComponent(name)}/entries`, { query }),
  getEvalSetEntry: (name, id, query) =>
    request("GET", `/api/eval-sets/${encodeURIComponent(name)}/entries/${encodeURIComponent(id)}`, { query }),
  patchEvalSetEntry: (name, id, body) =>
    request("PATCH", `/api/eval-sets/${encodeURIComponent(name)}/entries/${encodeURIComponent(id)}`, { body }),
  deleteEvalSetEntry: (name, id) =>
    request("DELETE", `/api/eval-sets/${encodeURIComponent(name)}/entries/${encodeURIComponent(id)}`),

  // 004: Eval Playbook.
  listPlaybookEntries: (query) =>
    request("GET", "/api/eval-playbook/entries", { query }),
  createPlaybookEntry: (body) =>
    request("POST", "/api/eval-playbook/entries", { body }),
  patchPlaybookEntry: (id, body) =>
    request("PATCH", `/api/eval-playbook/entries/${encodeURIComponent(id)}`, { body }),
  archivePlaybookEntry: (id) =>
    request("DELETE", `/api/eval-playbook/entries/${encodeURIComponent(id)}`),
  previewPlaybookSection: (query) =>
    request("GET", "/api/eval-playbook/preview", { query }),

  // 005: agent index used by Playbook + Agents pages.
  listAgents: () => request("GET", "/api/agents"),

  // 005: Agent-type-aware insights.
  generateInsights: (body) =>
    request("POST", "/api/insights/generate", { body }),
  listPromptSuggestions: (query) =>
    request("GET", "/api/prompt-suggestions", { query }),
  createPromptSuggestion: (body) =>
    request("POST", "/api/prompt-suggestions", { body }),
  patchPromptSuggestion: (id, body) =>
    request("PATCH", `/api/prompt-suggestions/${encodeURIComponent(id)}`, { body }),

  // Legacy aliases. Prefer `*EvalSet*` above for new code.
  listDatasets: () => request("GET", "/api/datasets"),
  createDatasetEntry: (body) => request("POST", "/api/eval-sets/entries", { body }),
  datasetExportUrl: (name) =>
    `/api/eval-sets/${encodeURIComponent(name)}/export?format=json`,
  exportUrl: (name, format) =>
    `/api/eval-sets/${encodeURIComponent(name)}/export?format=${format}`,
};
