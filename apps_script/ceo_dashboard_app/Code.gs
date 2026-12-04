/**
 * Private PlayStation Mania CEO dashboard.
 * Bind this project to the private dashboard Sheet. Never add credentials here.
 */
const PM_CONFIG = {
  sheetProperty: "PLAYMANIA_DASHBOARD_SHEET_ID",
  instructionHeaders: [
    "Instruction ID", "Created At (IST)", "Instruction", "Target", "Status",
    "Acknowledged At (IST)", "Completed At (IST)", "Result", "Assigned Agent", "Progress"
  ],
  agentHeaders: ["Agent", "Status", "Current Task", "KPI", "Score", "Lesson"],
  activityHeaders: ["Time (IST)", "Module", "Action", "Status", "Reference", "Details"],
  pipelineHeaders: ["Asset ID", "Game", "Source Stream", "Stage", "Clip Score", "Output File", "Post URL", "Updated At (IST)"],
  scheduleHeaders: ["Time (IST)", "Platform", "Content", "Status", "Post URL", "Notes"],
  agents: [
    ["Director", "READY", "Waiting for CEO instructions", "Routes CEO tasks and reports progress", "", ""],
    ["Stream Scout", "READY", "Waiting for assigned task", "Source intake and stream research plans", "", ""],
    ["Shorts Producer", "READY", "Waiting for assigned task", "Short-form scripts, hooks, and captions", "", ""],
    ["Long-form Editor", "READY", "Waiting for assigned task", "Long-form outlines and editing plans", "", ""],
    ["Creative & Voice Producer", "READY", "Waiting for assigned task", "Thumbnail concepts and voice-over scripts", "", ""],
    ["Content Strategist & SEO Lead", "READY", "Waiting for assigned task", "Gaming strategy, titles, and descriptions", "", ""],
    ["Publishing & Community Manager", "READY", "Waiting for assigned task", "Publishing copy and reply suggestions", "", ""],
    ["Analytics & Quality Lead", "READY", "Waiting for assigned task", "Supplied metrics and quality checklists", "", ""]
  ]
};

function doGet() {
  return HtmlService.createHtmlOutputFromFile("CEO_Dashboard")
    .setTitle("PlayStation Mania | CEO Command Center")
    .addMetaTag("viewport", "width=device-width, initial-scale=1");
}

/**
 * Run once from the bound Apps Script editor. It stores only the Sheet ID in
 * this private script's properties and seeds the eight visible role rows.
 */
function installDashboard() {
  const active = SpreadsheetApp.getActiveSpreadsheet();
  if (!active) throw new Error("Open this script from the Playmania Dashboard Sheet.");
  PropertiesService.getScriptProperties().setProperty(PM_CONFIG.sheetProperty, active.getId());
  const ss = SpreadsheetApp.openById(active.getId());
  ensureSheet_(ss, "Instructions", PM_CONFIG.instructionHeaders);
  ensureSheet_(ss, "Agent Status", PM_CONFIG.agentHeaders);
  ensureSheet_(ss, "Activity Log", PM_CONFIG.activityHeaders);
  ensureSheet_(ss, "Pipeline", PM_CONFIG.pipelineHeaders);
  ensureSheet_(ss, "Today Schedule", PM_CONFIG.scheduleHeaders);

  const roster = ss.getSheetByName("Agent Status");
  roster.getRange(1, 1, 1, PM_CONFIG.agentHeaders.length).setValues([PM_CONFIG.agentHeaders]);
  roster.getRange(2, 1, PM_CONFIG.agents.length, PM_CONFIG.agentHeaders.length).setValues(PM_CONFIG.agents);
  const oldLastRow = roster.getLastRow();
  if (oldLastRow > PM_CONFIG.agents.length + 1) {
    roster.getRange(PM_CONFIG.agents.length + 2, 1, oldLastRow - PM_CONFIG.agents.length - 1, PM_CONFIG.agentHeaders.length).clearContent();
  }
  SpreadsheetApp.flush();
  return "Dashboard connected. The Agent Status tab now contains the Director and seven specialist roles.";
}

function getDashboardData() {
  const ss = getDashboardSpreadsheet_();
  const tasks = readObjects_(ss, "Instructions", PM_CONFIG.instructionHeaders.length);
  const agents = readObjects_(ss, "Agent Status", PM_CONFIG.agentHeaders.length);
  const activities = readObjects_(ss, "Activity Log", PM_CONFIG.activityHeaders.length);
  const pipeline = readObjects_(ss, "Pipeline", PM_CONFIG.pipelineHeaders.length);
  const schedule = readObjects_(ss, "Today Schedule", PM_CONFIG.scheduleHeaders.length);
  const dashboard = readMetricRows_(ss);
  const statuses = tasks.map(task => String(task.Status || "").toUpperCase());
  const activeCount = agents.filter(agent => ["WORKING", "ACTIVE", "RUNNING"].includes(String(agent.Status || "").toUpperCase())).length;

  return {
    updatedAt: Utilities.formatDate(new Date(), "Asia/Kolkata", "dd MMM yyyy, hh:mm:ss a"),
    agents: agents,
    tasks: tasks.slice(-250).reverse(),
    activities: activities.slice(-60).reverse(),
    pipeline: pipeline.slice(-100).reverse(),
    schedule: schedule,
    metrics: {
      roleCount: agents.length,
      activeCount: activeCount,
      openCount: statuses.filter(status => ["NEW", "ACKNOWLEDGED", "IN_PROGRESS"].includes(status)).length,
      doneCount: statuses.filter(status => status === "DONE").length,
      blockedCount: statuses.filter(status => status === "BLOCKED").length,
      pipelineCount: pipeline.filter(item => item["Asset ID"] || item["Source Stream"]).length,
      channel: {
        captured: dashboard["Captured at (IST)"] || "No sync yet",
        name: dashboard["Channel"] || "Not connected",
        subscribers: dashboard["Subscribers (API rounded)"] || "—",
        views: dashboard["Lifetime views"] || "—",
        videos: dashboard["Public video count"] || "—",
        watchHours: dashboard["Estimated watch hours (all content)"] || "—"
      }
    }
  };
}

function submitTask(payload) {
  const instruction = String(payload && payload.instruction || "").trim();
  const requestedTarget = String(payload && payload.target || "DIRECTOR").trim();
  if (!instruction) throw new Error("Write an instruction first.");
  if (instruction.length > 2000) throw new Error("Keep each instruction under 2,000 characters.");
  if (containsSensitiveText_(instruction)) {
    throw new Error("Remove contact details or credential-like text before submitting.");
  }

  const allowedTargets = ["DIRECTOR", "AUTO"].concat(PM_CONFIG.agents.slice(1).map(agent => agent[0].toUpperCase()));
  const target = requestedTarget.toUpperCase();
  if (!allowedTargets.includes(target)) throw new Error("Choose Director or one of the seven listed specialists.");

  const ss = getDashboardSpreadsheet_();
  const sheet = ensureSheet_(ss, "Instructions", PM_CONFIG.instructionHeaders);
  const taskId = "PMI-" + Utilities.getUuid().replace(/-/g, "").slice(0, 12).toUpperCase();
  const createdAt = Utilities.formatDate(new Date(), "Asia/Kolkata", "yyyy-MM-dd HH:mm:ss 'IST'");
  const row = [
    taskId, createdAt, escapeFormula_(instruction), target, "NEW",
    "", "", "", "", "Queued from CEO desktop app; waiting for scheduler."
  ];
  sheet.getRange(sheet.getLastRow() + 1, 1, 1, PM_CONFIG.instructionHeaders.length).setValues([row]);
  SpreadsheetApp.flush();
  return { taskId: taskId, message: "Task queued. The scheduler will assign it on a successful run." };
}

function getDashboardSpreadsheet_() {
  const id = PropertiesService.getScriptProperties().getProperty(PM_CONFIG.sheetProperty);
  if (!id) throw new Error("Run installDashboard once from the bound Apps Script editor.");
  return SpreadsheetApp.openById(id);
}

function ensureSheet_(ss, name, headers) {
  let sheet = ss.getSheetByName(name);
  if (!sheet) sheet = ss.insertSheet(name);
  const current = sheet.getRange(1, 1, 1, headers.length).getDisplayValues()[0];
  if (current.every(value => !value)) {
    sheet.getRange(1, 1, 1, headers.length).setValues([headers]);
  } else if (name === "Instructions") {
    // Header migration preserves all existing task rows.
    sheet.getRange(1, 1, 1, headers.length).setValues([headers]);
  }
  return sheet;
}

function readObjects_(ss, name, width) {
  const sheet = ss.getSheetByName(name);
  if (!sheet || sheet.getLastRow() < 2) return [];
  const headers = sheet.getRange(1, 1, 1, width).getDisplayValues()[0];
  const rows = sheet.getRange(2, 1, sheet.getLastRow() - 1, width).getDisplayValues();
  return rows.filter(row => row.some(value => value !== "")).map(row => {
    const item = {};
    headers.forEach((header, index) => { if (header) item[header] = row[index] || ""; });
    return item;
  });
}

function readMetricRows_(ss) {
  const sheet = ss.getSheetByName("Dashboard");
  if (!sheet || sheet.getLastRow() < 2) return {};
  const rows = sheet.getRange(2, 1, sheet.getLastRow() - 1, 2).getDisplayValues();
  const result = {};
  rows.forEach(row => { if (row[0]) result[row[0]] = row[1]; });
  return result;
}

function containsSensitiveText_(text) {
  const patterns = [
    /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/i,
    /\b(?:api[_ -]?key|access[_ -]?token|refresh[_ -]?token|password|secret|bearer)\b/i,
    /\b(?:\+?\d[\d ()-]{8,}\d)\b/
  ];
  return patterns.some(pattern => pattern.test(text));
}

function escapeFormula_(value) {
  return /^\s*=/.test(value) ? "'" + value : value;
}

