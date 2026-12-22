(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const form = $("configuration-form");
  let original = null;
  let reading = false;
  let autumnId = "";
  let suggestedAutumn = [];
  let parsingResume = false;
  let workingProfile = null;
  let modelConnections = [];
  let activeModelConnectionId = "";
  let assistantModeEdited = false;
  const CAPABILITY_FIELDS = ["vision_enabled"];
  const split = (value) => value.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const MODEL_PRESETS = {
    deepseek: {label: "DeepSeek", api_style: "anthropic", base_url: "https://api.deepseek.com", model: "deepseek-flash"},
  };
  const degreeOption = (value) => {
    const text = String(value || "");
    if (text.includes("博")) return "博士";
    if (text.includes("硕") || text.includes("研究生")) return "硕士";
    return text.includes("本") ? "本科" : "";
  };
  async function post(path, payload = {}) {
    const response = await fetch(`/api/local-ui/configuration/${path}`, {
      method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json", "X-RecruitOps-Local-UI": "1"},
      body: JSON.stringify(payload), signal: AbortSignal.timeout(path === "resume/parse" ? 105000 : path === "model/test" ? 50000 : 30000),
    });
    let result;
    try { result = JSON.parse(await response.text()); }
    catch { throw new Error(`服务返回了无法解析的响应（HTTP ${response.status}），请查看服务日志；保存操作请重新读取配置确认结果。`); }
    if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "输入格式有误");
    return result;
  }
  function message(text, failed = false) {
    $("configuration-message").textContent = text;
    $("configuration-message").className = failed ? "configuration-error" : "configuration-message";
  }
  function inlineMessage(id, text, failed = false) {
    const region = $(id);
    region.textContent = text;
    region.hidden = !text;
    region.className = `configuration-inline-message${failed ? " is-error" : text ? " is-success" : ""}`;
  }
  function requireKeywords(control) {
    if (split(control.value).length) {
      control.removeAttribute("aria-invalid");
      if (control === form.elements.title_keywords) inlineMessage("title-keywords-error", "");
      return true;
    }
    control.setAttribute("aria-invalid", "true");
    if (control === form.elements.title_keywords) {
      inlineMessage("title-keywords-error", "请至少填写一个岗位标题关键词。", true);
    } else {
      inlineMessage("resume-operation-message", "请至少保留一个岗位筛选关键词后再应用。", true);
    }
    control.scrollIntoView({behavior: "smooth", block: "center"});
    control.focus();
    return false;
  }
  for (const control of [form.elements.title_keywords]) {
    control.addEventListener("input", () => {
      control.removeAttribute("aria-invalid");
      if (control === form.elements.title_keywords) inlineMessage("title-keywords-error", "");
    });
  }
  function mailboxConfigured() {
    return ["mail_imap_host", "mail_imap_username"].every((key) => form.elements.namedItem(key).value.trim())
      && Boolean(form.elements.mail_imap_password.value.trim() || original?.secrets?.mail_imap_password);
  }
  function syncCapabilityDependencies() {
    if (!original) return;
    const active = modelConnections.find(connection => connection.id === activeModelConnectionId);
    $("vision-model-link").hidden = Boolean(active?.key_configured);
    const missing = original.onboarding?.missing || [];
    const firstSetup = original.first_configuration && original.onboarding;
    const ready = active?.key_configured &&
      (workingProfile?.skills?.length || workingProfile?.matching?.project_evidence?.length || !missing.includes("resume")) &&
      split(form.elements.title_keywords.value).length && $("configuration-industry-groups").querySelector("input:checked");
    $("configuration-complete").hidden = !firstSetup || !ready;
    $("configuration-save").classList.toggle("button--primary", $("configuration-complete").hidden);
    $("configuration-complete").classList.toggle("button--primary", !$("configuration-complete").hidden);
    $("configuration-restart-policy").hidden = $("configuration-complete").hidden;
  }
  const readinessFields = {
    model: ["模型连接", () => $("model-connection-list").querySelector("input")],
    resume: ["简历资料", () => $("autumn-version")],
    title_keywords: ["岗位标题关键词", () => form.elements.title_keywords],
    industry_groups: ["行业范围", () => $("configuration-industry-groups").querySelector("input")],
  };
  function renderReadiness(payload) {
    const onboarding = payload?.onboarding;
    const list = $("configuration-missing");
    list.replaceChildren();
    const missing = new Set(onboarding?.missing || []);
    for (const [key, [label, destination]] of Object.entries(readinessFields)) {
      if (!onboarding) break;
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "button button--secondary configuration-readiness-card";
      button.textContent = label;
      button.disabled = !missing.has(key);
      if (button.disabled) button.setAttribute("aria-label", label + "，已完成");
      button.addEventListener("click", () => {
        const target = destination();
        target?.scrollIntoView({block: "center"});
        target?.focus({preventScroll: true});
      });
      item.append(button);
      list.append(item);
    }
    list.parentElement.hidden = !missing.size;
    $("onboarding-notice").hidden = onboarding?.ready === true;
    $("onboarding-notice-text").textContent = onboarding
      ? "首次配置待完成：模型连接、简历事实、岗位关键词与行业范围。"
      : "配置状态不可用，智能功能可能尚未就绪。";
    const complete = payload?.first_configuration === true;
    $("configuration-complete").hidden = !complete || onboarding.missing.length > 0;
    $("configuration-save").classList.toggle("button--primary", $("configuration-complete").hidden);
    $("configuration-restart-policy").hidden = $("configuration-complete").hidden;
  }
  function input(label, field, type = "text", help = "") {
    const wrapper = document.createElement("label"), caption = document.createElement("span");
    caption.textContent = label;
    const control = document.createElement("input");
    control.type = type; control.dataset.modelField = field;
    if (type === "password") control.autocomplete = "new-password";
    wrapper.append(caption, control);
    if (help) {
      const hint = document.createElement("small"); hint.textContent = help; wrapper.append(hint);
    }
    return {wrapper, control};
  }
  function collectModelConnections() {
    return [...$("model-connection-list").querySelectorAll(".model-connection")].map((row) => ({
      id: row.dataset.connectionId,
      name: row.querySelector('[data-model-field="name"]').value.trim(),
      provider: row.querySelector('[data-model-field="provider"]').value,
      api_style: MODEL_PRESETS[row.querySelector('[data-model-field="provider"]').value].api_style,
      base_url: row.querySelector('[data-model-field="base_url"]').value.trim(),
      model: row.querySelector('[data-model-field="model"]').value.trim(),
      api_key: row.querySelector('[data-model-field="api_key"]').value.trim(),
    }));
  }
  function renderModelConnections() {
    const region = $("model-connection-list"); region.replaceChildren();
    for (const connection of modelConnections) {
      const row = document.createElement("section");
      row.className = "model-connection"; row.dataset.connectionId = connection.id;
      const heading = document.createElement("div"); heading.className = "model-connection-heading";
      const primaryLabel = document.createElement("label"); primaryLabel.className = "model-primary-choice";
      const primary = document.createElement("input"); primary.type = "radio"; primary.name = "active-model-connection";
      primary.checked = connection.id === activeModelConnectionId;
      primary.addEventListener("change", () => { activeModelConnectionId = connection.id; });
      primaryLabel.append(primary, document.createTextNode("主连接"));
      const state = document.createElement("span"); state.className = "model-connection-state";
      state.textContent = connection.key_configured ? "密钥已保存" : "待配置";
      heading.append(primaryLabel, state);
      const grid = document.createElement("div"); grid.className = "model-connection-grid";
      const name = input("连接名称", "name", "text", "仅用于区分主连接与备用连接。"); name.control.value = connection.name || "";
      const providerLabel = document.createElement("label"), providerCaption = document.createElement("span");
      providerCaption.textContent = "接口类型";
      const provider = document.createElement("select"); provider.dataset.modelField = "provider";
      for (const [value, preset] of Object.entries(MODEL_PRESETS)) {
        const option = document.createElement("option"); option.value = value; option.textContent = preset.label;
        provider.append(option);
      }
      provider.value = "deepseek"; provider.disabled = true;
      const providerHint = document.createElement("small"); providerHint.textContent = "仅支持 DeepSeek 官方服务，助理、解析与评分统一使用。";
      providerLabel.append(providerCaption, provider, providerHint);
      const base = input("API 服务地址", "base_url", "url", "固定使用 DeepSeek 官方地址。"); base.control.value = MODEL_PRESETS.deepseek.base_url; base.control.readOnly = true;
      const model = {wrapper: document.createElement("label"), control: document.createElement("select")};
      model.wrapper.append(document.createTextNode("模型名称"));
      model.control.dataset.modelField = "model";
      for (const value of ["deepseek-flash", "deepseek-v4-pro"]) {
        const option = document.createElement("option"); option.value = value; option.textContent = value;
        model.control.append(option);
      }
      model.control.value = connection.model || MODEL_PRESETS.deepseek.model;
      model.wrapper.append(model.control);
      const key = input("API 密钥", "api_key", "password", "已保存时留空表示不修改。");
      key.control.value = connection.api_key || "";
      key.control.placeholder = connection.key_configured ? "已保存，留空不修改" : "请输入 API 密钥";
      provider.addEventListener("change", () => {
        const preset = MODEL_PRESETS[provider.value];
        if (provider.value === "deepseek") {
          base.control.value = preset.base_url; model.control.value = preset.model;
        }
      });
      const actions = document.createElement("div"); actions.className = "model-connection-actions";
      const test = document.createElement("button"); test.type = "button"; test.className = "button button--secondary"; test.textContent = "测试连接";
      const remove = document.createElement("button"); remove.type = "button"; remove.className = "button button--ghost"; remove.textContent = "删除";
      const result = document.createElement("span"); result.className = "model-test-result"; result.setAttribute("role", "status");
      test.addEventListener("click", async () => {
        test.disabled = true; result.textContent = "正在测试…";
        try {
          const payload = collectModelConnections().find((item) => item.id === connection.id);
          const response = await post("model/test", {
            id: payload.id,
            provider: payload.provider,
            api_style: payload.api_style,
            base_url: payload.base_url,
            model: payload.model,
            api_key: payload.api_key,
          });
          result.textContent = dirty ? "连接可用，待保存" : `连接成功 · ${response.model}`;
          result.className = "model-test-result is-success";
        } catch (error) { result.textContent = error.message; result.className = "model-test-result is-error"; }
        finally { test.disabled = false; }
      });
      remove.addEventListener("click", () => {
        if (modelConnections.length === 1) return inlineMessage("model-connection-message", "至少保留一个模型连接。", true);
        modelConnections = collectModelConnections()
          .filter((item) => item.id !== connection.id)
          .map((item) => ({...item, key_configured: modelConnections.find((saved) => saved.id === item.id)?.key_configured || false}));
        if (activeModelConnectionId === connection.id) activeModelConnectionId = modelConnections[0].id;
        renderModelConnections();
      });
      actions.append(test, remove, result);
      grid.append(name.wrapper, providerLabel, base.wrapper, model.wrapper, key.wrapper);
      row.append(heading, grid, actions); region.append(row);
    }
  }
  function renderIndustryGroups(options, selected) {
    const region = $("configuration-industry-groups"); region.replaceChildren();
    const chosen = new Set(selected || []);
    for (const option of options || []) {
      const label = document.createElement("label");
      const checkbox = document.createElement("input"); checkbox.type = "checkbox";
      checkbox.value = option.code; checkbox.checked = chosen.has(option.code);
      checkbox.addEventListener("change", () => inlineMessage("industry-groups-error", ""));
      label.append(checkbox, document.createTextNode(option.label)); region.append(label);
    }
  }
  function renderMailProviders(options, settings) {
    const select = $("mail-provider"); select.replaceChildren();
    for (const provider of options || []) {
      const option = document.createElement("option"); option.value = provider.id; option.textContent = provider.label;
      option.dataset.host = provider.host; option.dataset.port = String(provider.port); select.append(option);
    }
    const match = [...select.options].find((option) => option.dataset.host === settings.mail_imap_host);
    select.value = match ? match.value : "custom";
  }
  async function load(preserveIntern = false) {
    if (reading || parsingResume) return;

    reading = true;
    try {
      const payload = await post("read");
      if (!Array.isArray(payload.model_connections) || !payload.options?.industry_groups || !payload.options?.mail_providers) {
        original = null;
        throw new Error("配置 API 尚未支持多模型连接、行业和邮箱选项，请先更新后端。未修改现有配置。");
      }
      original = payload;
      renderReadiness(payload);
      workingProfile = structuredClone(payload.profile);
      modelConnections = payload.model_connections.map((item) => ({...item}));
      inlineMessage("model-connection-message", payload.model_migration_required ? "旧连接不是受支持的 DeepSeek 官方连接，已停止使用。请重新填写官方密钥；岗位和简历数据不受影响。" : "", Boolean(payload.model_migration_required));
      activeModelConnectionId = payload.active_model_connection_id;
      renderModelConnections();
      for (const [key, value] of Object.entries(payload.settings)) {
        const control = form.elements.namedItem(key);
        if (!control) continue;
        if (control.type === "checkbox") control.checked = payload.configured_capabilities?.[key] ?? value; else control.value = value ?? "";
      }
      for (const key of CAPABILITY_FIELDS) {
        const control = form.elements.namedItem(key);
        if (control) control.checked = (payload.configured_capabilities?.[key] ?? payload.settings[key]) === true;
      }
      $("configuration-assistant-mode").value = payload.module_readiness?.assistant?.status === "disabled" ? "disabled" : "auto";
      assistantModeEdited = false;
      const profile = payload.profile;
      form.elements.degree.value = degreeOption(profile.degree);
      form.elements.title_keywords.value = (profile.matching.title_keywords || []).join("\n");
      renderIndustryGroups(payload.options.industry_groups, (profile.scope || {}).industry_groups);
      renderMailProviders(payload.options.mail_providers, payload.settings);
      syncMailServerFields();
      form.elements.mail_imap_password.value = "";
      syncCapabilityDependencies();
      $("mail-secret-state").textContent = payload.secrets.mail_imap_password ? "已配置，留空保留" : "未配置";
      const active = modelConnections.find((item) => item.id === activeModelConnectionId);
      const diagnostic = payload.module_readiness?.assistant || {status: !active?.key_configured ? "missing_model" : "unknown"};
      document.dispatchEvent(new CustomEvent("recruitops:assistant-configuration", {detail: {status: diagnostic.status}}));
      const scoringReady = payload.module_readiness?.job_scoring?.ready === true;
      const scoringNotice = $("autumn-scoring-readiness");
      if (scoringNotice) {
        scoringNotice.hidden = scoringReady;
        scoringNotice.textContent = Object.keys(payload.onboarding?.messages || {}).length
          ? `岗位评分待配置：${payload.onboarding.missing.map(key => readinessFields[key]?.[0]).filter(Boolean).join("、")}`
          : "岗位评分尚未就绪";
      }
      $("configuration-mail-status").textContent = mailboxConfigured() ? "已配置" : "未配置";
      $("vision-model-link").hidden = Boolean(active?.key_configured);
      dirty = false;
      if (!preserveIntern || !scopeReady) await loadScopes(payload);
      savedAutumn = autumnSnapshot();
      updateAutumnSave();
      message("");
    } catch (error) {
      original = null;
      renderReadiness(null);
      document.dispatchEvent(new CustomEvent("recruitops:assistant-configuration", {detail: {status: "unknown"}}));
      message(`读取失败：${error.message}`, true);
    }
    finally { reading = false; }
  }
  document.querySelector('[data-view="configuration"]').addEventListener("click", () => { if (!original) load(); });
  $("onboarding-open").addEventListener("click", () => document.querySelector('[data-view="configuration"]').click());
  let dirty = false;
  form.addEventListener("input", () => { dirty = true; });
  form.addEventListener("change", () => { dirty = true; });
  function reload() {
    if (dirty && !window.confirm("还有未保存的改动，确认重新读取？")) return;
    load();
  }
  $("configuration-reload").addEventListener("click", reload);
  document.addEventListener("recruitops:configuration-reload", reload);
  form.addEventListener("input", syncCapabilityDependencies);
  form.addEventListener("change", syncCapabilityDependencies);
  $("configuration-assistant-mode").addEventListener("change", () => { assistantModeEdited = true; });
  function assistantOverrides() {
    if (!assistantModeEdited) return {};
    const enabled = $("configuration-assistant-mode").value !== "disabled";
    return enabled ? {llm_enabled: true, codex_runtime_enabled: true} : {codex_runtime_enabled: false};
  }
  async function savedConfigurationMessage(result) {
    if (!result.restart_required || !window.recruitopsDesktop?.applySavedConfiguration) return result.message;
    try {
      const applied = await window.recruitopsDesktop.applySavedConfiguration();
      if (applied.scheduled) return "配置已保存，正在自动应用；本地服务会短暂重启，工作台随后恢复。";
      if (applied.reason === "active_tasks") return "配置已保存。后台任务正在运行，为避免中断任务，暂不自动应用；任务结束后请重新保存配置。";
      return "配置已保存，但暂时无法自动应用；请退出并重新打开软件。";
    } catch { return "配置已保存，但自动应用失败；请退出并重新打开软件。"; }
  }
  $("model-connection-save").addEventListener("click", async () => {
    if (!original || reading || parsingResume) return inlineMessage("model-connection-message", "请先成功读取配置并等待当前操作完成。", true);
    const button = $("model-connection-save"); button.disabled = true;
    inlineMessage("model-connection-message", "正在保存…");
    try {
      const connections = collectModelConnections();
      const active = connections.find((item) => item.id === activeModelConnectionId);
      if (!active?.base_url || !active?.model || !(active.api_key || modelConnections.find((item) => item.id === activeModelConnectionId)?.key_configured)) {
        return inlineMessage("model-connection-message", "请填写主模型的服务地址、模型名称和 API 密钥。", true);
      }
      const result = await post("save", {settings: assistantOverrides(), model_connections: connections,
        active_model_connection_id: activeModelConnectionId});
      await load(true); inlineMessage("model-connection-message", result.message);
    } catch (error) { inlineMessage("model-connection-message", `保存失败：${error.message}`, true); }
    finally { button.disabled = false; }
  });

  $("model-connection-add").addEventListener("click", () => {
    if (!original) return inlineMessage("model-connection-message", "请先成功读取配置。", true);
    if (modelConnections.length >= 8) return inlineMessage("model-connection-message", "最多保留 8 个模型连接。", true);
    modelConnections = collectModelConnections().map((item) => ({
      ...item,
      key_configured: modelConnections.find((saved) => saved.id === item.id)?.key_configured || false,
    }));
    const id = `model-${crypto.randomUUID().replaceAll("-", "").slice(0, 16)}`;
    modelConnections.push({id, name: "备用 DeepSeek 连接", provider: "deepseek", ...MODEL_PRESETS.deepseek, key_configured: false});
    renderModelConnections();
    inlineMessage("model-connection-message", "已添加备用连接，请填写后保存。", false);
  });
  function autumnProfile() {
    const profile = structuredClone(workingProfile);
    profile.degree = form.elements.degree.value || null;
    profile.job_type = "校招";
    profile.matching.title_keywords = split(form.elements.title_keywords.value);
    const industryGroups = [...$("configuration-industry-groups").querySelectorAll('input[type="checkbox"]:checked')].map((item) => item.value);
    if (!industryGroups.length) {
      inlineMessage("industry-groups-error", "请至少选择一个行业方向。", true);
      $("configuration-industry-groups").scrollIntoView({behavior: "smooth", block: "center"});
      return null;
    }
    profile.scope = {...(profile.scope || {}), recruit_types: ["秋招"], industry_groups: industryGroups};
    profile.exclusions = {...(profile.exclusions || {}), internships: "exclude", social: true};
    return profile;
  }
  function autumnSnapshot() {
    return JSON.stringify([autumnId, form.elements.degree.value, form.elements.title_keywords.value,
      [...$("configuration-industry-groups").querySelectorAll("input:checked")].map(el => el.value),
      workingProfile?.matching, workingProfile?.skills]);
  }
  let savedAutumn = "";
  let savingAutumn = false;
  function updateAutumnSave() {
    $("autumn-scope-save").disabled = !original || parsingResume || savingAutumn || autumnSnapshot() === savedAutumn;
  }
  $("autumn-scope").addEventListener("input", updateAutumnSave);
  $("autumn-scope").addEventListener("change", updateAutumnSave);
  $("autumn-scope-save").onclick = async () => {
    if (savingAutumn || parsingResume || !original || !requireKeywords(form.elements.title_keywords)) return;
    const profile = autumnProfile();
    if (!profile) return;
    const snapshot = autumnSnapshot();
    savingAutumn = true;
    updateAutumnSave();
    try {
      const payload = {profile};
      if (scopeReady) payload.autumn_selection = {id: autumnId, suggested: suggestedAutumn};
      await post("save", payload);
      savedAutumn = snapshot;
      inlineMessage("autumn-save-status", "秋招配置已保存");
    } catch (e) { inlineMessage("autumn-save-status", e.message, true); }
    finally { savingAutumn = false; updateAutumnSave(); }
  };
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    inlineMessage("configuration-save-result", "");
    if (parsingResume) return inlineMessage("resume-operation-message", "请先确认或取消简历解析结果。", true);
    if (!original) return inlineMessage("configuration-save-result", "请先重新读取配置。", true);
    if (!requireKeywords(form.elements.title_keywords)) return;
    const button = $("configuration-save"); button.disabled = true;
    const completeButton = $("configuration-complete"); completeButton.disabled = true;
    try {
      syncCapabilityDependencies();
      const settings = assistantOverrides();
      for (const key of [...CAPABILITY_FIELDS, "mail_imap_host", "mail_imap_port", "mail_imap_username", "mail_imap_password", "mail_imap_mailbox"]) {
        const control = form.elements.namedItem(key);
        if (!control) continue;
        settings[key] = control.type === "checkbox" ? control.checked : control.type === "number" ? Number(control.value) : control.value.trim();
        if (key === "mail_imap_mailbox" && !settings[key]) settings[key] = "INBOX";
      }
      const mailboxRequested = Boolean(settings.mail_imap_username || settings.mail_imap_password);
      if (mailboxRequested && !mailboxConfigured()) {
        inlineMessage("mail-test-result", "邮箱配置不完整，请填写账号、IMAP 服务器和授权码；不使用邮箱时请清空邮箱账号。", true);
        form.elements.mail_imap_username.focus();
        return;
      }
      const profile = autumnProfile();
      if (!profile) return;
      const connections = collectModelConnections();
      if (!connections.some((item) => item.id === activeModelConnectionId)) return inlineMessage("model-connection-message", "请选择主模型连接。", true);
      const active = connections.find((item) => item.id === activeModelConnectionId);
      if (settings.vision_enabled && (!active.base_url || !active.model || !(active.api_key || modelConnections.find((item) => item.id === active.id)?.key_configured))) {
        return inlineMessage("configuration-save-result", "启用浏览器截图识别前，请完成主模型连接配置。", true);
      }
      const payload = {settings, profile, model_connections: connections, active_model_connection_id: activeModelConnectionId};
      if (event.submitter === completeButton) payload.complete_onboarding = true;
      if (scopeReady) payload.autumn_selection = {id: autumnId, suggested: suggestedAutumn};
      const result = await post("save", payload);
      await load(true); inlineMessage("configuration-save-result", payload.complete_onboarding
        ? await savedConfigurationMessage(result) : result.message);
    } catch (error) { inlineMessage("configuration-save-result", `保存失败：${error.message}`, true); }
    finally { button.disabled = false; completeButton.disabled = false; }
  });
  async function upload(file) {
    if (!file || file.size > 10000000) throw new Error("请选择不超过 10 MB 的文件");
    const content = await new Promise((resolve, reject) => {
      const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(",")[1]);
      reader.onerror = () => reject(new Error("文件读取失败")); reader.readAsDataURL(file);
    });
    return {filename: file.name, content_base64: content};
  }

  let profiles = {};
  let editorId = "";
  let editorBusy = false;
  let scopeReady = false;
  async function resumeApi(path, data = {}) {
    const response = await fetch("/api/local-ui/resumes/" + path, {
      method: "POST", headers: {"Content-Type": "application/json", "X-RecruitOps-Local-UI": "1"},
      body: JSON.stringify(data)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "读取简历配置失败");
    return result;
  }
  const editor = $("intern-config-version");
  function industryChecks() { return [...$("intern-industries").querySelectorAll("input")]; }
  function unique(words) { return [...new Set(words)]; }
  function editorValues() {
    return {keywords: unique(split($("intern-scope-words").value)),
      industries: industryChecks().filter(el => el.checked).map(el => el.value)};
  }
  function editorChanged() {
    const saved = profiles[editorId];
    const values = editorValues();
    return JSON.stringify(values.keywords) !== JSON.stringify(saved?.keywords || []) ||
      JSON.stringify([...values.industries].sort()) !== JSON.stringify([...(saved?.industries || [])].sort());
  }
  function editorButtons() {
    const enabled = scopeReady && !!editorId && !editorBusy;
    const values = editorValues();
    editor.disabled = !scopeReady || editorBusy;
    $("intern-analyze").disabled = !enabled;
    $("intern-scope-delete").disabled = !enabled || !profiles[editorId];
    $("intern-scope-save").disabled = !enabled || !editorChanged() || !values.keywords.length;
    $("intern-scope-words").disabled = !enabled;
    industryChecks().forEach(el => { el.disabled = !enabled; });
  }
  function showProfile(id) {
    editor.value = id;
    editorId = editor.value;
    const profile = profiles[editorId];
    $("intern-scope-words").value = (profile?.keywords || []).join("\n");
    industryChecks().forEach(el => { el.checked = !!profile?.industries.includes(el.value); });
    inlineMessage("intern-scope-status", "");
    editorButtons();
  }
  function switchProfile(id) {
    if (editorBusy || (editorChanged() && !confirm("切换简历将放弃未保存的配置，继续？"))) {
      editor.value = editorId;
      return false;
    }
    showProfile(id);
    return true;
  }
  editor.onchange = () => switchProfile(editor.value);
  $("intern-industries").onchange = editorButtons;
  $("intern-scope-words").oninput = editorButtons;
  async function editorAction(action) {
    if (editorBusy || !editorId) return;
    editorBusy = true;
    editorButtons();
    try { await action(); }
    catch (e) { inlineMessage("intern-scope-status", e.message, true); }
    finally { editorBusy = false; editorButtons(); }
  }
  $("intern-analyze").onclick = () => editorAction(async () => {
    inlineMessage("intern-scope-status", "正在提取关键词和行业…");
    const result = await resumeApi("scope/suggest", {resumeId:editorId});
    const values = editorValues();
    $("intern-scope-words").value = unique([...values.keywords, ...result.keywords]).join("\n");
    industryChecks().forEach(el => { el.checked ||= result.industries.includes(el.value); });
    inlineMessage("intern-scope-status", editorChanged() ? "提取完成，可调整后保存" : "提取完成，配置一致");
  });
  async function selectVersion(select, previous, id, scope) {
    if (scope === "intern") {
      if (switchProfile(id)) {
        localStorage.setItem("recruitops.internship.resumeId", id);
        document.dispatchEvent(new CustomEvent("recruitops:intern-scope", {detail:id}));
      }
      return;
    }
    if (parsingResume || !scopeReady) { select.value = previous; return; }
    if (previous && previous !== id && !confirm("确认替换当前简历？")) { select.value = previous; return; }
    select.value = id;
    parsingResume = true;
    const status = scope === "intern" ? "intern-scope-status" : "resume-operation-message";
    inlineMessage(status, "正在更新简历建议…");
    try {
      if (scope === "autumn") {
        const record = await resumeApi("read", {resumeId: id});
        const {draft, text} = await post("resume/parse", {text: record.extractedText});
        const manual = split(form.elements.title_keywords.value).filter(w => !suggestedAutumn.includes(w));
        suggestedAutumn = profiles[id]?.keywords || draft.title_keywords.map(f => f.value);
        if (profiles[id]?.industries.length) {
          const codes = original.options.industry_groups.filter(g => profiles[id].industries.includes(g.label)).map(g => g.code);
          renderIndustryGroups(original.options.industry_groups, codes);
        }
        form.elements.title_keywords.value = unique([...manual, ...suggestedAutumn]).join("\n");
        workingProfile.skills = draft.skills.map(f => f.value);
        const directions = draft.directions.map(d => ({name: d.name, keywords:d.keywords, exclude_keywords:[]}));
        Object.assign(workingProfile.matching, {supporting_skills: draft.supporting_skills.map(f => f.value),
          project_evidence:[text], directions, primary_directions:directions.map(d => d.name),
          secondary_directions:[], learning_targets:[], unverified_skills:[]});
        workingProfile.direction = directions[0]?.name || null;
        if (draft.degree && (!form.elements.degree.value || form.elements.degree.value === degreeOption(draft.degree.value) || confirm("采用新简历解析出的学历？"))) form.elements.degree.value = degreeOption(draft.degree.value);
        autumnId = id;
      }
      select.dataset.previous = id;
      dirty = true;
      syncCapabilityDependencies();
      inlineMessage(status, scope === "intern" && id ? "已匹配行业和关键词，补充后可保存" : "待保存");
    } catch (e) { select.value = previous; inlineMessage(status, e.message, true); }
    finally { parsingResume = false; updateAutumnSave(); }
  }
  function fillVersionSelect(select, rows, value, scope) {
    select.replaceChildren(new Option("选择已解析的简历", ""));
    select.options[0].disabled = scope === "autumn";
    for (const v of rows) select.add(new Option(v.folder + " · " + v.filename, v.resumeId));
    select.value = value || "";
    select.dataset.previous = select.value;
    select.onchange = () => selectVersion(select, select.dataset.previous, select.value, scope);
  }
  async function loadScopes(payload) {
    scopeReady = false;
    try {
      const [rows, saved] = await Promise.all([resumeApi("versions/list"), resumeApi("scope/read")]);

      profiles = saved.profiles || {};
      autumnId = payload.autumn_selection?.id || "";
      suggestedAutumn = payload.autumn_selection?.suggested || [];
      fillVersionSelect($("autumn-version"), rows, autumnId, "autumn");
      editor.replaceChildren(new Option("选择简历版本", ""));
      for (const v of rows) {
        const opt = new Option(v.folder + " · " + v.filename, v.resumeId);
        opt.dataset.folder = v.folder;
        editor.add(opt);
      }
      const groups = $("intern-industries"); groups.replaceChildren();
      for (const option of payload.options.industry_groups) {
        const label = document.createElement("label"), input = document.createElement("input");
        input.type = "checkbox"; input.value = option.label; 
        label.append(input, option.label); groups.append(label);
      }
      scopeReady = true;
      showProfile(editorId || localStorage.getItem("recruitops.internship.resumeId") || Object.keys(profiles)[0] || "");
    } catch (e) { inlineMessage("intern-scope-status", e.message, true); }
  }
  $("intern-scope-save").onclick = () => editorAction(async () => {
    const profile = {...editorValues(), versions:[{resumeId:editorId, folder:editor.selectedOptions[0].dataset.folder}]};
    await resumeApi("scope/save", profile);
    profiles[editorId] = profile;
    document.dispatchEvent(new CustomEvent("recruitops:scope-updated"));
    inlineMessage("intern-scope-status", "实习配置已保存");
  });
  $("intern-scope-delete").onclick = () => {
    if (!profiles[editorId] || !confirm("永久删除这份简历的分析配置？简历版本会保留。")) return;
    editorAction(async () => {
      await resumeApi("scope/delete", {resumeId:editorId});
      delete profiles[editorId];
      showProfile(editorId);
      document.dispatchEvent(new CustomEvent("recruitops:scope-updated"));
      inlineMessage("intern-scope-status", "分析配置已删除");
    });
  };
  async function applyVersion(data) {
    document.querySelector('[data-view="configuration"]').click();
    const rows = await resumeApi("versions/list");
    if (!rows.some(v => v.resumeId === data.id && v.folder === data.folder)) return;
    const select = data.scope === "autumn" ? $("autumn-version") :
      editor;
    if (!select || ![...select.options].some(o => o.value === data.id)) {
      if (dirty && !confirm("刷新简历列表将重新读取配置，是否继续？")) return;
      await load();
      if (!scopeReady) return;
      const refreshed = data.scope === "autumn" ? $("autumn-version") :
        editor;
      if (!refreshed || ![...refreshed.options].some(o => o.value === data.id)) throw new Error("该版本已变化，请重新选择");
      refreshed.scrollIntoView({block:"center"});
      return selectVersion(refreshed, refreshed.dataset.previous, data.id, data.scope);
    }
    select.scrollIntoView({block:"center"});
    await selectVersion(select, select.dataset.previous, data.id, data.scope);
  }
  window.addEventListener("message", event => {
    if (event.origin === location.origin && event.source === $("resume-studio-frame").contentWindow &&
        event.data?.type === "recruitops:apply-version") applyVersion(event.data).catch(e => message(e.message, true));
  });
  function syncMailServerFields() {
    const custom = $("mail-provider").value === "custom";
    for (const field of form.querySelectorAll("[data-custom-mail]")) field.hidden = !custom;
    $("mail-server-settings").open = custom;
  }
  $("mail-provider").addEventListener("change", () => {
    syncMailServerFields();
    const option = $("mail-provider").selectedOptions[0];
    if (!option || option.value === "custom") return;
    form.elements.mail_imap_host.value = option.dataset.host;
    form.elements.mail_imap_port.value = option.dataset.port;
  });
  $("mail-connection-test").addEventListener("click", async () => {
    const button = $("mail-connection-test"), result = $("mail-test-result"); button.disabled = true;
    result.textContent = "正在测试…";
    try {
      const response = await post("mail/test", {
        host: form.elements.mail_imap_host.value.trim(), port: Number(form.elements.mail_imap_port.value),
        username: form.elements.mail_imap_username.value.trim(), password: form.elements.mail_imap_password.value,
        mailbox: form.elements.mail_imap_mailbox.value.trim() || "INBOX",
      });
      result.textContent = `连接成功 · 只读访问 · ${response.latency_ms} ms`; result.className = "is-success";
    } catch (error) { result.textContent = error.message; result.className = "is-error"; }
    finally { button.disabled = false; }
  });
  $("application-import-template").addEventListener("click", () => {
    const blob = new Blob(["\ufeff公司,岗位,阶段,投递进度网址\r\n示例公司,软件工程师,已投递,https://example.com/my/applications\r\n"], {type: "text/csv;charset=utf-8"});
    const url = URL.createObjectURL(blob), link = document.createElement("a");
    link.href = url; link.download = "投递记录模板.csv"; link.click(); URL.revokeObjectURL(url);
  });
  $("application-import-submit").addEventListener("click", async () => {
    const button = $("application-import-submit"); button.disabled = true;
    try {
      const result = await post("applications/import", await upload($("application-import-file").files[0]));
      $("application-import-result").textContent = `导入 ${result.inserted} 条，跳过已有记录 ${result.skipped} 条。已有阶段未修改。`;
    } catch (error) { $("application-import-result").textContent = error.message; }
    finally { button.disabled = false; }
  });
  const labels = {
    companies_seen: "来源公司", new_companies: "新发现公司", new_entries: "新增入口", excluded_entries: "排除入口（微信 / 表单等）",
    company_total: "本轮目标公司", complete_companies: "抓取完整", partial_companies: "部分抓取成功", failed_companies: "抓取失败",
    skipped_companies: "跳过公司", list_jobs: "列表岗位", filtered_jobs: "标题排除", new_jobs: "新增入库岗位",
    reused_jobs: "复用已有岗位", detail_success: "详情抓取成功", detail_failed: "详情抓取失败",
    scored_jobs: "评分成功", scoring_failed: "评分失败", unscored_jobs: "未评分",
  };
  async function latest() {
    try {
      const {report} = await post("latest-crawl");
      if (!report) return;
      const region = $("latest-crawl-report"); region.hidden = false; region.replaceChildren();
      const heading = document.createElement("h3");
      const status = {succeeded: "执行完成", partial: "执行完成，存在未完成项", failed: "执行失败"}[report.status] || "未知";
      heading.textContent = `最近一次抓取 · ${status}`; region.append(heading);
      const date = document.createElement("p"); date.textContent = report.finished_at ? new Date(report.finished_at).toLocaleString() : ""; region.append(date);
      const grid = document.createElement("dl"); grid.className = "crawl-report-grid";
      for (const [key, label] of Object.entries(labels)) {
        const item = document.createElement("div"), term = document.createElement("dt"), value = document.createElement("dd");
        term.textContent = label; value.textContent = report[key] ?? "未记录";
        item.append(term, value); grid.append(item);
      }
      region.append(grid);
      const reasonLabels = {article: "微信公众号 / 文章", form: "问卷 / 表单", login_page: "登录入口",
        third_party_listing: "第三方聚合页", application_record: "个人投递页", success_page: "投递成功页", missing_entry: "缺少入口"};
      if (Object.keys(report.excluded_reasons || {}).length) {
        const reasons = document.createElement("p");
        reasons.textContent = "入口排除：" + Object.entries(report.excluded_reasons)
          .map(([key, count]) => `${reasonLabels[key] || "其他不可用入口"} ${count}`).join("；");
        region.append(reasons);
      }
      if (report.error) { const error = document.createElement("p"); error.textContent = report.error; region.append(error); }
      const key = "latest-crawl-notification";
      if (localStorage.getItem(key) !== report.execution_id) {
        const notice = document.createElement("div"); notice.className = "toast";
        notice.textContent = `定时抓取${status}，新增 ${report.new_jobs ?? "未记录"} 个岗位。详情见定时任务。`;
        $("toast-region").append(notice); setTimeout(() => notice.remove(), 15000);
        localStorage.setItem(key, report.execution_id);
      }
    } catch (_) { /* Keep the last visible report during a temporary disconnect. */ }
  }
  $("automations-refresh-button").addEventListener("click", latest);
  latest(); setInterval(latest, 30000);
  async function notifyOtherTasks() {
    try {
      const response = await fetch("/api/automations", {signal: AbortSignal.timeout(10000)});
      if (!response.ok) return;
      for (const task of (await response.json()).items || []) {
        if (task.task_id === "daily_recruitment_intelligence") continue;
        const execution = task.latest_execution;
        if (!execution || execution.status !== "succeeded") continue;
        const key = `automation-notification:${task.id}`;
        if (!localStorage.getItem(key)) { localStorage.setItem(key, execution.id); continue; }
        if (localStorage.getItem(key) === execution.id) continue;
        localStorage.setItem(key, execution.id);
        const notice = document.createElement("div"); notice.className = "toast";
        notice.textContent = `定时任务已完成：${task.task_label}`;
        $("toast-region").append(notice); setTimeout(() => notice.remove(), 10000);
      }
    } catch (_) { /* Retry on the next poll. */ }
  }
  notifyOtherTasks(); setInterval(notifyOtherTasks, 30000);
  void load().then(() => {
    const pending = sessionStorage.getItem("recruitops.pendingVersion");
    if (pending) { sessionStorage.removeItem("recruitops.pendingVersion"); return applyVersion(JSON.parse(pending)); }
  }).catch(e => message(e.message, true));
})();
