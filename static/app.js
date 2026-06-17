const state = {
  profiles: [],
  rules: [],
  signatureMethods: [],
  activeProfileId: null,
  activeRuleId: null,
  pipelineSteps: [],
};

const $ = (id) => document.getElementById(id);

function setStatus(text) {
  $("status").textContent = text;
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || response.statusText);
  }
  return payload;
}

function parseJsonField(id, fallback = {}) {
  const value = $(id).value.trim();
  if (!value) return fallback;
  return JSON.parse(value);
}

function pretty(value) {
  return JSON.stringify(value, null, 2);
}

function defaultSignature() {
  return {
    enabled: false,
    secret: "",
    header: "X-Signature",
    methodId: "hmac_sha256_hex",
    target: "header",
    bodyField: "signature",
    contentTemplate: "{{method}}\n{{path}}\n{{body}}",
    params: {},
    bodyFields: {
      enabled: false,
      fields: [],
      separator: "&",
      itemTemplate: "{{key}}={{value}}",
      skipMissing: false,
    },
    timestamp: {
      enabled: false,
      field: "timestamp",
      format: "unix",
    },
  };
}

function readSignature(prefix) {
  return {
    enabled: $(`${prefix}Enabled`).checked,
    secret: $(`${prefix}Secret`).value,
    header: $(`${prefix}Header`).value.trim() || "X-Signature",
    methodId: $(`${prefix}Method`).value || "hmac_sha256_hex",
    target: $(`${prefix}Target`).value || "header",
    bodyField: $(`${prefix}BodyField`).value.trim() || "signature",
    contentTemplate: $(`${prefix}ContentTemplate`).value || "{{method}}\n{{path}}\n{{body}}",
    params: parseJsonField(`${prefix}Params`),
    bodyFields: {
      enabled: $(`${prefix}BodyFieldsEnabled`).checked,
      fields: $(`${prefix}BodyFields`).value
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean),
      separator: $(`${prefix}BodyFieldsSeparator`).value,
      itemTemplate: $(`${prefix}BodyFieldsItemTemplate`).value || "{{key}}={{value}}",
      skipMissing: $(`${prefix}BodyFieldsSkipMissing`).checked,
    },
    timestamp: {
      enabled: $(`${prefix}TimestampEnabled`).checked,
      field: $(`${prefix}TimestampField`).value.trim() || "timestamp",
      format: $(`${prefix}TimestampFormat`).value.trim() || "unix",
    },
  };
}

function writeSignature(prefix, signature = {}) {
  const defaults = defaultSignature();
  const merged = {
    ...defaults,
    ...signature,
    bodyFields: { ...defaults.bodyFields, ...(signature.bodyFields || {}) },
    timestamp: { ...defaults.timestamp, ...(signature.timestamp || {}) },
  };
  $(`${prefix}Enabled`).checked = Boolean(merged.enabled);
  $(`${prefix}Secret`).value = merged.secret || "";
  $(`${prefix}Header`).value = merged.header || "X-Signature";
  $(`${prefix}Method`).value = merged.methodId || "hmac_sha256_hex";
  $(`${prefix}Target`).value = merged.target || "header";
  $(`${prefix}BodyField`).value = merged.bodyField || "signature";
  $(`${prefix}ContentTemplate`).value = merged.contentTemplate || "{{method}}\n{{path}}\n{{body}}";
  $(`${prefix}Params`).value = pretty(merged.params || {});
  $(`${prefix}BodyFieldsEnabled`).checked = Boolean(merged.bodyFields?.enabled);
  $(`${prefix}BodyFields`).value = (merged.bodyFields?.fields || []).join(",");
  $(`${prefix}BodyFieldsSeparator`).value = merged.bodyFields?.separator ?? "&";
  $(`${prefix}BodyFieldsItemTemplate`).value = merged.bodyFields?.itemTemplate || "{{key}}={{value}}";
  $(`${prefix}BodyFieldsSkipMissing`).checked = Boolean(merged.bodyFields?.skipMissing);
  $(`${prefix}TimestampEnabled`).checked = Boolean(merged.timestamp?.enabled);
  $(`${prefix}TimestampField`).value = merged.timestamp?.field || "timestamp";
  $(`${prefix}TimestampFormat`).value = merged.timestamp?.format || "unix";
}

function populateSignatureSelects() {
  for (const id of ["signatureMethod"]) {
    const select = $(id);
    select.innerHTML = "";
    for (const method of state.signatureMethods) {
      const option = document.createElement("option");
      option.value = method.id;
      option.textContent = method.name;
      option.title = method.description;
      select.appendChild(option);
    }
  }
}

function defaultPipelineStep() {
  return {
    enabled: true,
    name: `step${state.pipelineSteps.length + 1}`,
    stage: state.pipelineSteps.length + 1,
    method: "GET",
    url: "",
    headers: {},
    body: "",
    signature: defaultSignature(),
  };
}

function renderPipelineSteps() {
  const container = $("pipelineSteps");
  container.innerHTML = "";
  state.pipelineSteps.forEach((step, index) => {
    const card = document.createElement("section");
    card.className = "pipeline-card";
    card.innerHTML = `
      <div class="pipeline-card-head">
        <label class="check">
          <input type="checkbox" data-field="enabled" ${step.enabled !== false ? "checked" : ""} />
          Enabled
        </label>
        <button class="danger mini" data-action="remove">Remove</button>
      </div>
      <div class="grid-2">
        <label>
          Name
          <input data-field="name" value="${escapeHtml(step.name || "")}" placeholder="login" />
        </label>
        <label>
          Stage
          <input data-field="stage" type="number" min="1" value="${Number(step.stage || index + 1)}" />
        </label>
      </div>
      <div class="row request-line">
        <select data-field="method">
          <option ${step.method === "GET" ? "selected" : ""}>GET</option>
          <option ${step.method === "POST" ? "selected" : ""}>POST</option>
        </select>
        <input data-field="url" value="${escapeHtml(step.url || "")}" placeholder="http://127.0.0.1:8765/mock/other" />
      </div>
      <div class="field-block">
        <div class="label-row">
          <span>Headers JSON</span>
          <button class="secondary mini" data-action="format" data-target="headers">Format JSON</button>
        </div>
        <textarea data-field="headers" spellcheck="false">${escapeHtml(pretty(step.headers || {}))}</textarea>
      </div>
      <div class="field-block">
        <div class="label-row">
          <span>Body</span>
          <button class="secondary mini" data-action="format" data-target="body">Format JSON</button>
        </div>
        <textarea data-field="body" spellcheck="false">${escapeHtml(step.body || "")}</textarea>
      </div>
      <div class="field-block">
        <div class="label-row">
          <span>Signature JSON</span>
          <button class="secondary mini" data-action="format" data-target="signature">Format JSON</button>
        </div>
        <textarea data-field="signature" spellcheck="false">${escapeHtml(pretty(step.signature || defaultSignature()))}</textarea>
      </div>
    `;
    card.querySelector('[data-action="remove"]').addEventListener("click", () => {
      readPipelineSteps();
      state.pipelineSteps.splice(index, 1);
      renderPipelineSteps();
    });
    card.querySelectorAll('[data-action="format"]').forEach((button) => {
      button.addEventListener("click", () => {
        const textarea = card.querySelector(`[data-field="${button.dataset.target}"]`);
        formatTextAreaElement(textarea);
      });
    });
    container.appendChild(card);
  });
}

function readPipelineSteps() {
  state.pipelineSteps = Array.from(document.querySelectorAll(".pipeline-card")).map((card, index) => ({
    enabled: card.querySelector('[data-field="enabled"]').checked,
    name: card.querySelector('[data-field="name"]').value.trim() || `step${index + 1}`,
    stage: Number(card.querySelector('[data-field="stage"]').value || index + 1),
    method: card.querySelector('[data-field="method"]').value,
    url: card.querySelector('[data-field="url"]').value.trim(),
    headers: JSON.parse(card.querySelector('[data-field="headers"]').value.trim() || "{}"),
    body: card.querySelector('[data-field="body"]').value,
    signature: JSON.parse(card.querySelector('[data-field="signature"]').value.trim() || "{}"),
  }));
  return state.pipelineSteps;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function formatJsonTextArea(id) {
  formatTextAreaElement($(id));
}

function formatTextAreaElement(textarea) {
  const value = textarea.value.trim();
  if (!value) {
    textarea.value = "{}";
    setStatus("Formatted");
    return;
  }
  try {
    textarea.value = pretty(JSON.parse(value));
    setStatus("Formatted");
  } catch (error) {
    setStatus("Invalid JSON");
    alert(`Invalid JSON: ${error.message}`);
  }
}

function profileFromForm() {
  return {
    id: state.activeProfileId,
    name: $("profileName").value.trim() || "Untitled request",
    method: $("requestMethod").value,
    url: $("requestUrl").value.trim(),
    headers: parseJsonField("requestHeaders"),
    body: $("requestBody").value,
    signature: readSignature("signature"),
  };
}

function ruleFromForm() {
  let path = $("rulePath").value.trim() || "/";
  if (!path.startsWith("/")) path = "/" + path;
  return {
    id: state.activeRuleId,
    name: $("ruleName").value.trim() || `${$("ruleMethod").value} ${path}`,
    enabled: $("ruleEnabled").checked,
    method: $("ruleMethod").value,
    path,
    status: Number($("ruleStatus").value || 200),
    headers: parseJsonField("ruleHeaders", { "Content-Type": "application/json" }),
    body: $("ruleBody").value,
    pipeline: {
      steps: readPipelineSteps(),
    },
  };
}

function renderProfiles() {
  $("profileList").innerHTML = "";
  for (const profile of state.profiles) {
    const button = document.createElement("button");
    button.className = profile.id === state.activeProfileId ? "active" : "";
    button.textContent = profile.name || `${profile.method} ${profile.url}`;
    button.addEventListener("click", () => selectProfile(profile.id));
    $("profileList").appendChild(button);
  }
}

function renderRules() {
  $("ruleList").innerHTML = "";
  for (const rule of state.rules) {
    const button = document.createElement("button");
    button.className = rule.id === state.activeRuleId ? "active" : "";
    button.textContent = rule.name || `${rule.method} ${rule.path}`;
    button.addEventListener("click", () => selectRule(rule.id));
    $("ruleList").appendChild(button);
  }
}

function selectProfile(id) {
  const profile = state.profiles.find((item) => item.id === id);
  if (!profile) return;
  state.activeProfileId = id;
  $("profileName").value = profile.name || "";
  $("requestMethod").value = profile.method || "GET";
  $("requestUrl").value = profile.url || "";
  $("requestHeaders").value = pretty(profile.headers || {});
  $("requestBody").value = profile.body || "";
  writeSignature("signature", profile.signature);
  renderProfiles();
}

function selectRule(id) {
  const rule = state.rules.find((item) => item.id === id);
  if (!rule) return;
  state.activeRuleId = id;
  $("ruleName").value = rule.name || "";
  $("ruleEnabled").checked = rule.enabled !== false;
  $("ruleMethod").value = rule.method || "GET";
  $("rulePath").value = rule.path || "/";
  $("ruleStatus").value = rule.status || 200;
  $("ruleHeaders").value = pretty(rule.headers || { "Content-Type": "application/json" });
  $("ruleBody").value = rule.body || "";
  state.pipelineSteps = normalizeRuleSteps(rule);
  renderPipelineSteps();
  renderRules();
}

function newProfile() {
  state.activeProfileId = null;
  $("profileName").value = "";
  $("requestMethod").value = "GET";
  $("requestUrl").value = "http://127.0.0.1:8765/mock/hello";
  $("requestHeaders").value = pretty({ Accept: "application/json" });
  $("requestBody").value = "";
  writeSignature("signature", defaultSignature());
  renderProfiles();
}

function newRule() {
  state.activeRuleId = null;
  $("ruleName").value = "";
  $("ruleEnabled").checked = true;
  $("ruleMethod").value = "GET";
  $("rulePath").value = "/hello";
  $("ruleStatus").value = 200;
  $("ruleHeaders").value = pretty({ "Content-Type": "application/json" });
  $("ruleBody").value = pretty({ message: "ok", requestId: "{{request_id}}" });
  state.pipelineSteps = [];
  renderPipelineSteps();
  renderRules();
}

function normalizeRuleSteps(rule) {
  if (Array.isArray(rule.pipeline?.steps)) return rule.pipeline.steps;
  if (rule.linkage?.enabled) {
    return [
      {
        enabled: true,
        name: "linkage",
        stage: 1,
        method: rule.linkage.method || "GET",
        url: rule.linkage.url || "",
        headers: rule.linkage.headers || {},
        body: rule.linkage.body || "",
        signature: rule.linkage.signature || defaultSignature(),
      },
    ];
  }
  return [];
}

async function loadAll() {
  state.signatureMethods = await api("/api/signature-methods");
  populateSignatureSelects();
  state.profiles = await api("/api/profiles");
  state.rules = await api("/api/mock-rules");
  renderProfiles();
  renderRules();
  if (state.profiles[0]) selectProfile(state.profiles[0].id);
  else newProfile();
  if (state.rules[0]) selectRule(state.rules[0].id);
  else newRule();
}

function bindEvents() {
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((item) => item.classList.remove("active"));
      document.querySelectorAll(".workspace").forEach((item) => item.classList.remove("active"));
      tab.classList.add("active");
      document.getElementById(tab.dataset.tab).classList.add("active");
    });
  });

  $("newProfileBtn").addEventListener("click", newProfile);
  $("newRuleBtn").addEventListener("click", newRule);
  $("formatRequestHeadersBtn").addEventListener("click", () => formatJsonTextArea("requestHeaders"));
  $("formatRequestBodyBtn").addEventListener("click", () => formatJsonTextArea("requestBody"));
  $("formatSignatureParamsBtn").addEventListener("click", () => formatJsonTextArea("signatureParams"));
  $("formatRuleHeadersBtn").addEventListener("click", () => formatJsonTextArea("ruleHeaders"));
  $("formatRuleBodyBtn").addEventListener("click", () => formatJsonTextArea("ruleBody"));
  $("addPipelineStepBtn").addEventListener("click", () => {
    readPipelineSteps();
    state.pipelineSteps.push(defaultPipelineStep());
    renderPipelineSteps();
  });

  $("generateSignatureBtn").addEventListener("click", async () => {
    try {
      setStatus("Signing");
      const result = await api("/api/generate-signature", {
        method: "POST",
        body: JSON.stringify(profileFromForm()),
      });
      $("requestHeaders").value = pretty(result.headers || {});
      $("requestBody").value = result.body || "";
      setStatus("Signed");
    } catch (error) {
      alert(error.message);
      setStatus("Error");
    }
  });

  $("sendBtn").addEventListener("click", async () => {
    try {
      setStatus("Sending");
      const result = await api("/api/send-request", {
        method: "POST",
        body: JSON.stringify(profileFromForm()),
      });
      $("responseBox").textContent = pretty(result);
      setStatus("Done");
    } catch (error) {
      $("responseBox").textContent = pretty({ error: error.message });
      setStatus("Error");
    }
  });

  $("saveProfileBtn").addEventListener("click", async () => {
    try {
      setStatus("Saving");
      const profile = await api("/api/profiles", {
        method: "POST",
        body: JSON.stringify(profileFromForm()),
      });
      const index = state.profiles.findIndex((item) => item.id === profile.id);
      if (index >= 0) state.profiles[index] = profile;
      else state.profiles.push(profile);
      selectProfile(profile.id);
      setStatus("Saved");
    } catch (error) {
      alert(error.message);
      setStatus("Error");
    }
  });

  $("deleteProfileBtn").addEventListener("click", async () => {
    if (!state.activeProfileId) return;
    await api("/api/profiles/delete", {
      method: "POST",
      body: JSON.stringify({ id: state.activeProfileId }),
    });
    state.profiles = state.profiles.filter((item) => item.id !== state.activeProfileId);
    renderProfiles();
    state.profiles[0] ? selectProfile(state.profiles[0].id) : newProfile();
  });

  $("saveRuleBtn").addEventListener("click", async () => {
    try {
      setStatus("Saving");
      const rule = await api("/api/mock-rules", {
        method: "POST",
        body: JSON.stringify(ruleFromForm()),
      });
      const index = state.rules.findIndex((item) => item.id === rule.id);
      if (index >= 0) state.rules[index] = rule;
      else state.rules.push(rule);
      selectRule(rule.id);
      setStatus("Saved");
    } catch (error) {
      alert(error.message);
      setStatus("Error");
    }
  });

  $("deleteRuleBtn").addEventListener("click", async () => {
    if (!state.activeRuleId) return;
    await api("/api/mock-rules/delete", {
      method: "POST",
      body: JSON.stringify({ id: state.activeRuleId }),
    });
    state.rules = state.rules.filter((item) => item.id !== state.activeRuleId);
    renderRules();
    state.rules[0] ? selectRule(state.rules[0].id) : newRule();
  });
}

bindEvents();
loadAll().catch((error) => {
  setStatus("Error");
  $("responseBox").textContent = pretty({ error: error.message });
});
