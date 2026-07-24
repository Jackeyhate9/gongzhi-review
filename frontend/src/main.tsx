import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

type Drawing = {
  drawing_id: string;
  discipline: string;
  title: string | null;
  sheet_number: string | null;
  file_type: string;
  ai_classification?: { discipline?: string; confidence?: number; reason?: string } | null;
  title_block?: { sheet_number?: string | null; scale?: string | null; version?: string | null; confidence?: number } | null;
};

type Evidence = {
  bbox: number[];
  note: string;
  file: string;
  region_file?: string | null;
  ai_verification?: {
    verdict?: string;
    confidence?: number;
    recommendation?: string;
    observations?: string[];
    metadata?: { provider?: string; fallback_used?: boolean; modality?: string };
  };
};

type Issue = {
  issue_id: string;
  rule_id: string;
  category?: string;
  generated_by?: string;
  confidence?: number;
  severity: string;
  title: string;
  description: string;
  drawing_refs: string[];
  location: { bbox: number[] };
  detected_values: Record<string, unknown>;
  required_values: Record<string, unknown>;
  evidence: Evidence[];
  ai_explanation?: {
    summary?: string;
    recommendation?: string;
    metadata?: { provider?: string; fallback_used?: boolean };
  } | null;
  review_status: string;
};

type EngineeringObject = {
  drawing_id: string;
  label?: string | null;
  source?: { parser?: string; confidence?: number };
  properties?: { text?: string; ocr_source?: string; adapter_status?: string };
};

type ProjectState = {
  project_id: string;
  name: string;
  drawings: Drawing[];
  objects: EngineeringObject[];
  issues: Issue[];
  report_path: string | null;
};

type ProjectSummary = {
  project_id: string;
  name: string;
  created_at: string;
  drawing_count: number;
  issue_count: number;
  review_status: string;
  report_path: string | null;
};

type ProviderStatus = {
  provider: string;
  configured_provider: string;
  text_provider?: string;
  vision_provider?: string;
  fallback_used: boolean;
  fallback_reason: string | null;
};

type ProviderTestResult = {
  ok: boolean;
  text_provider: string;
  text_fallback_used: boolean;
  vision_provider: string;
  vision_fallback_used: boolean;
  vision_verdict: string;
  vision_image_sent?: boolean;
};

type ProviderSettings = {
  text_provider: string;
  vision_provider: string;
  openai_base_url: string;
  openai_api_key_configured: boolean;
  openai_text_model: string;
  openai_vision_model: string;
  ollama_base_url: string;
  ollama_text_model: string;
  ollama_vision_model: string;
};

type ProviderLog = {
  ts?: string;
  provider?: string;
  capability?: string;
  modality?: string;
  ok?: boolean;
  mock?: boolean;
};

type OCRProvider = {
  provider: string;
  available: boolean;
  reason?: string | null;
  supports_bbox: boolean;
  supports_confidence: boolean;
  selected: boolean;
};

type OCRStatus = {
  provider: string;
  providers: OCRProvider[];
};

type UnlimitedOCRStatus = {
  available: boolean;
  report_exists: boolean;
  ollama_model_present?: boolean;
  ollama_compatible?: boolean;
  local_files_complete?: boolean;
  service_configured?: boolean;
  service_compatible?: boolean;
  auto_downloaded?: boolean;
  reason?: string | null;
};

type VisionInventoryStatus = {
  report_exists: boolean;
  ok?: boolean;
  model_count?: number;
  vision_capable_count: number;
  vision_models?: string[];
  checked_at?: string;
  reason?: string | null;
};

type AcceptanceStatus = {
  report_exists: boolean;
  complete: boolean;
  passed_count: number;
  failed_count: number;
  passed: { name?: string; path?: string }[];
  failed: { name?: string; path?: string; reason?: string | null }[];
  reason?: string | null;
  error?: string | null;
};

type RealSampleResult = {
  project_id: string;
  drawings: number;
  objects: number;
  issues: number;
  file_types: string[];
  parsers: string[];
};

type SelfCheckStatus = "available" | "unavailable" | "degraded" | "checking";

type SelfCheckItem = {
  key: string;
  label: string;
  status: SelfCheckStatus;
  message: string;
  suggestion: string;
  elapsed_ms: number;
  details?: Record<string, unknown>;
};

type SelfCheckReport = {
  mode: string;
  overall: SelfCheckStatus;
  checks: SelfCheckItem[];
  degradation_order: string[];
};

type CompetitionDemoResult = {
  ok: boolean;
  artifact_dir: string;
  issues: number;
  report: string;
  comparison: string;
  timings: Record<string, number>;
};

const disciplineLabel: Record<string, string> = {
  architecture: "建筑",
  structure: "结构",
  electrical: "电气",
  unknown: "待判定"
};

const severityLabel: Record<string, string> = {
  critical: "严重",
  high: "高",
  medium: "中",
  low: "低",
  info: "提示"
};

const statusLabel: Record<string, string> = {
  pending: "待复核",
  confirmed: "已确认",
  rejected: "已驳回",
  false_positive: "误报",
  reviewed: "已复核"
};

const fieldLabel: Record<string, string> = {
  sheet_number: "图号",
  discipline: "专业",
  title: "标题",
  drawing_id: "图纸编号",
  bbox: "定位框",
  required: "规则要求",
  value: "检测值"
};

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(await response.text());
  return response.json() as Promise<T>;
}

function labelOf(map: Record<string, string>, value: string | null | undefined) {
  if (!value) return "未填写";
  return map[value] ?? value;
}

function percent(value: number | undefined) {
  return typeof value === "number" ? `${Math.round(value * 100)}%` : "未评分";
}

function providerText(provider: ProviderStatus) {
  const text = provider.text_provider ?? provider.provider;
  const vision = provider.vision_provider ?? provider.configured_provider;
  return provider.fallback_used
    ? `模型降级：${provider.provider.toUpperCase()}`
    : `文本 ${text.toUpperCase()} / 视觉 ${vision.toUpperCase()}`;
}

function providerTestText(result: ProviderTestResult) {
  const textFallback = result.text_fallback_used ? "降级" : "正常";
  const visionFallback = result.vision_fallback_used ? "降级" : "正常";
  const imageState = result.vision_image_sent ? "已发送图片" : "未发送图片";
  return `连接测试完成：文本 ${result.text_provider.toUpperCase()} ${textFallback}，视觉 ${result.vision_provider.toUpperCase()} ${visionFallback}，${imageState}`;
}

function reportUrl(project: ProjectState, format: "html" | "pdf" | "docx") {
  return format === "html"
    ? `/api/projects/${project.project_id}/report`
    : `/api/projects/${project.project_id}/report.${format}`;
}

function evidenceUrl(file: string | undefined): string | null {
  if (!file) return null;
  const normalized = file.replaceAll("\\", "/");
  if (normalized.startsWith("artifacts/")) return `/${normalized}`;
  if (normalized.startsWith("/artifacts/")) return normalized;
  const artifactIndex = normalized.indexOf("/artifacts/");
  if (artifactIndex >= 0) return normalized.slice(artifactIndex);
  return null;
}

function formatRecord(value: Record<string, unknown>) {
  const entries = Object.entries(value);
  if (!entries.length) return "无";
  return entries.map(([key, item]) => `${fieldLabel[key] ?? key}: ${formatRecordValue(item)}`).join("；");
}

function formatRecordValue(value: unknown) {
  if (value === null || value === undefined) return "未填写";
  if (value === "required") return "必填";
  if (typeof value === "boolean") return value ? "是" : "否";
  return String(value);
}

function verificationLabel(value: string | undefined) {
  const labels: Record<string, string> = {
    supports_issue: "支持该问题",
    contradicts_issue: "与问题不一致",
    uncertain: "需要人工复核"
  };
  return value ? labels[value] ?? value : "未核验";
}

function acceptanceText(status: AcceptanceStatus | null) {
  if (!status) return "验收状态读取中";
  if (!status.report_exists) return status.reason ?? "尚未生成验收审计";
  if (status.complete) return `全部通过：${status.passed_count} 项证据已归档`;
  const failedNames = status.failed.map((item) => item.name).filter(Boolean).slice(0, 3).join(" / ");
  return `未完成：${status.passed_count} 项通过，${status.failed_count} 项待处理${failedNames ? `（${failedNames}）` : ""}`;
}

function selfCheckText(report: SelfCheckReport | null) {
  if (!report) return "系统自检尚未运行";
  const total = report.checks.length;
  const available = report.checks.filter((item) => item.status === "available").length;
  const degraded = report.checks.filter((item) => item.status === "degraded").length;
  const unavailable = report.checks.filter((item) => item.status === "unavailable").length;
  return `自检 ${available}/${total} 可用，${degraded} 项降级，${unavailable} 项不可用`;
}

function statusText(value: SelfCheckStatus | string | undefined) {
  const labels: Record<string, string> = {
    available: "可用",
    unavailable: "不可用",
    degraded: "降级",
    checking: "检查中"
  };
  return value ? labels[value] ?? value : "未检查";
}

function engineLabel(value: string | undefined) {
  const labels: Record<string, string> = {
    rule_engine: "规则引擎",
    geometry_engine: "几何引擎",
    llm_assistant: "LLM 辅助"
  };
  return value ? labels[value] ?? value : "未记录";
}

function projectSourceLabel(projectId: string | undefined) {
  if (!projectId) return "未载入";
  if (projectId === "demo-industrial-workshop") return "Demo";
  if (projectId.startsWith("upload-")) return "用户上传";
  if (projectId.includes("real-format")) return "合成盲测";
  return "项目台账";
}

function dataLocationLabel(provider: ProviderStatus, ocr: OCRStatus | null) {
  const providers = [provider.text_provider, provider.vision_provider, ocr?.provider].filter(Boolean);
  if (providers.some((item) => item === "openai")) return "混合";
  if (providers.some((item) => item === "mock")) return "本地 / Mock";
  return "本地";
}

function sourceSummary(objects: EngineeringObject[]) {
  const sources = new Set<string>();
  for (const object of objects) {
    const ocrSource = object.properties?.ocr_source;
    const parser = object.source?.parser;
    if (ocrSource) sources.add(ocrSource);
    else if (parser) sources.add(parser);
  }
  return sources.size ? Array.from(sources).slice(0, 4).join(" / ") : "无 OCR 对象";
}

function evidenceSummary(issue: Issue | undefined) {
  if (!issue?.evidence.length) return "未生成证据切片";
  const first = issue.evidence[0];
  const verification = first.ai_verification?.metadata?.provider
    ? ` / VLM ${first.ai_verification.metadata.provider}`
    : "";
  return `${first.note || "证据切片"}${verification}`;
}

function issueOverlay(issue: Issue | undefined) {
  const bbox = issue?.location.bbox;
  if (!bbox || bbox.length < 4) return null;
  const [x1, y1, x2, y2] = bbox;
  return { x: Math.min(x1, x2), y: Math.min(y1, y2), width: Math.abs(x2 - x1), height: Math.abs(y2 - y1) };
}

function App() {
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [project, setProject] = useState<ProjectState | null>(null);
  const [selectedDrawing, setSelectedDrawing] = useState("");
  const [selectedIssue, setSelectedIssue] = useState("");
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [discipline, setDiscipline] = useState("");
  const [projectName, setProjectName] = useState("上传审图项目");
  const [files, setFiles] = useState<FileList | null>(null);
  const [message, setMessage] = useState("");
  const [provider, setProvider] = useState<ProviderStatus>({
    provider: "mock",
    configured_provider: "mock",
    fallback_used: false,
    fallback_reason: null
  });
  const [providerSettings, setProviderSettings] = useState<ProviderSettings | null>(null);
  const [providerLogs, setProviderLogs] = useState<ProviderLog[]>([]);
  const [ocrStatus, setOcrStatus] = useState<OCRStatus | null>(null);
  const [unlimitedStatus, setUnlimitedStatus] = useState<UnlimitedOCRStatus | null>(null);
  const [visionInventory, setVisionInventory] = useState<VisionInventoryStatus | null>(null);
  const [acceptanceStatus, setAcceptanceStatus] = useState<AcceptanceStatus | null>(null);
  const [openaiApiKey, setOpenaiApiKey] = useState("");
  const [selfCheck, setSelfCheck] = useState<SelfCheckReport | null>(null);
  const [showSelfCheck, setShowSelfCheck] = useState(false);
  const [competitionDemo, setCompetitionDemo] = useState<CompetitionDemoResult | null>(null);
  const [showCompetitionDemo, setShowCompetitionDemo] = useState(false);

  async function refreshProjects(activeProjectId?: string) {
    const list = await getJson<ProjectSummary[]>("/api/projects");
    setProjects(list);
    const targetId = activeProjectId ?? project?.project_id ?? list[0]?.project_id;
    if (!targetId) return;
    const next = await getJson<ProjectState>(`/api/projects/${targetId}`);
    setProject(next);
    setSelectedDrawing(next.drawings[0]?.drawing_id ?? "");
    if (!next.issues.some((issue) => issue.issue_id === selectedIssue)) setSelectedIssue("");
  }

  async function refreshRuntime() {
    const [nextProvider, nextSettings, nextLogs, nextOcr, nextUnlimited, nextVisionInventory, nextAcceptance] = await Promise.all([
      getJson<ProviderStatus>("/api/provider"),
      getJson<ProviderSettings>("/api/provider/settings"),
      getJson<{ logs: ProviderLog[] }>("/api/provider/logs?limit=8"),
      getJson<OCRStatus>("/api/ocr/status"),
      getJson<UnlimitedOCRStatus>("/api/ocr/unlimited/status"),
      getJson<VisionInventoryStatus>("/api/provider/vision/status"),
      getJson<AcceptanceStatus>("/api/acceptance/status")
    ]);
    setProvider(nextProvider);
    setProviderSettings(nextSettings);
    setProviderLogs(nextLogs.logs);
    setOcrStatus(nextOcr);
    setUnlimitedStatus(nextUnlimited);
    setVisionInventory(nextVisionInventory);
    setAcceptanceStatus(nextAcceptance);
  }

  async function loadDemo() {
    setMessage("正在载入内置演示项目...");
    const payload = await fetch("/api/demo/load", { method: "POST" }).then((response) => response.json());
    await refreshProjects(payload.project_id);
    setMessage(`演示审查完成，发现 ${payload.issues} 项问题。`);
  }

  async function loadRealSample() {
    setMessage("正在生成并审查真实 PDF/PNG/DXF 样例...");
    const response = await fetch("/api/samples/real/load", { method: "POST" });
    if (!response.ok) {
      setMessage(`真实样例加载失败：${await response.text()}`);
      return;
    }
    const payload = (await response.json()) as RealSampleResult;
    await refreshProjects(payload.project_id);
    setMessage(`真实样例完成：${payload.file_types.join("/")}，${payload.parsers.length} 个解析器，${payload.issues} 项问题。`);
  }

  async function runSelfCheck() {
    setShowSelfCheck(true);
    setMessage("正在执行系统自检...");
    const payload = await getJson<SelfCheckReport>("/api/system/self-check");
    setSelfCheck(payload);
    setMessage(selfCheckText(payload));
  }

  async function enterCompetitionDemo() {
    setShowCompetitionDemo(true);
    setMessage("正在进入比赛演示，离线重放真实图纸流程...");
    const response = await fetch("/api/competition/demo/run", { method: "POST" });
    if (!response.ok) {
      setMessage(`比赛演示启动失败：${await response.text()}`);
      return;
    }
    const payload = (await response.json()) as CompetitionDemoResult;
    setCompetitionDemo(payload);
    await refreshProjects("competition-demo");
    await refreshRuntime();
    setMessage(`比赛演示已就绪：${payload.issues} 项规则问题，报告与对比页已生成`);
  }

  async function resetCompetitionDemo() {
    if (!window.confirm("确认重置本次比赛演示状态？不会删除模型，也不会删除历史报告。")) return;
    setMessage("正在重置比赛演示状态...");
    const response = await fetch("/api/competition/demo/reset", { method: "POST" });
    if (!response.ok) {
      setMessage(`演示重置失败：${await response.text()}`);
      return;
    }
    setCompetitionDemo(null);
    await refreshProjects();
    setMessage("比赛演示已重置，可重新进入演示。");
  }

  async function createProject() {
    const response = await fetch("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: projectName || "新建审图项目" })
    });
    const payload = await response.json();
    await refreshProjects(payload.project_id);
    setMessage("项目已创建，请上传图纸后启动审查。");
  }

  async function uploadProject() {
    if (!files?.length) {
      setMessage("请至少选择一个图纸文件。");
      return;
    }
    const form = new FormData();
    form.append("name", projectName || "上传审图项目");
    form.append("discipline", discipline);
    Array.from(files).forEach((file) => form.append("files", file));
    setMessage("正在上传并执行审查...");
    const response = await fetch("/api/projects/upload", { method: "POST", body: form });
    if (!response.ok) {
      setMessage(await response.text());
      return;
    }
    const payload = await response.json();
    await refreshProjects(payload.project_id);
    await refreshRuntime();
    setMessage(`上传审查完成：${payload.drawings} 张图纸，${payload.issues} 项问题。`);
  }

  async function testProvider() {
    setMessage("正在测试文本/视觉模型连接...");
    const response = await fetch("/api/provider/test", { method: "POST" });
    if (!response.ok) {
      setMessage(`连接测试失败：${await response.text()}`);
      return;
    }
    const payload = (await response.json()) as ProviderTestResult;
    setMessage(providerTestText(payload));
    await refreshRuntime();
  }

  async function saveProviderSettings() {
    if (!providerSettings) return;
    setMessage("正在保存模型设置...");
    const response = await fetch("/api/provider/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...providerSettings, openai_api_key: openaiApiKey })
    });
    if (!response.ok) {
      setMessage(`模型设置保存失败：${await response.text()}`);
      return;
    }
    const payload = (await response.json()) as { settings: ProviderSettings; status: ProviderStatus };
    setProviderSettings(payload.settings);
    setProvider(payload.status);
    setOpenaiApiKey("");
    setMessage("模型设置已保存。");
  }

  async function saveOcrProvider(providerName: string) {
    setMessage("正在保存 OCR 设置...");
    const response = await fetch("/api/ocr/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider: providerName })
    });
    if (!response.ok) {
      setMessage(`OCR 设置保存失败：${await response.text()}`);
      return;
    }
    const payload = (await response.json()) as OCRStatus;
    setOcrStatus(payload);
    setMessage("OCR 设置已保存。");
  }

  async function updateReview(nextStatus: string) {
    if (!project || !selectedIssue) return;
    await fetch(`/api/projects/${project.project_id}/issues/${selectedIssue}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ review_status: nextStatus, review_note: "由审图工作台更新" })
    });
    const next = await getJson<ProjectState>(`/api/projects/${project.project_id}`);
    setProject(next);
    await refreshProjects(next.project_id);
    setMessage(`问题已标记为${labelOf(statusLabel, nextStatus)}。`);
  }

  useEffect(() => {
    void refreshProjects();
    void refreshRuntime().catch(() => undefined);
  }, []);

  const issues = useMemo(() => {
    return (project?.issues ?? []).filter((issue) => {
      return (!severity || issue.severity === severity) && (!status || issue.review_status === status);
    });
  }, [project, severity, status]);

  const activeIssue = project?.issues.find((issue) => issue.issue_id === selectedIssue);
  const activeDrawing = project?.drawings.find((drawing) => drawing.drawing_id === selectedDrawing);
  const overlay = issueOverlay(activeIssue);
  const canOverlay = Boolean(project && activeDrawing?.file_type === "svg");
  const activeEvidenceUrl = evidenceUrl(activeIssue?.evidence[0]?.file);
  const activeRegionUrl = evidenceUrl(activeIssue?.evidence[0]?.region_file ?? undefined);
  const issueSummary = project ? `${project.drawings.length} 张图纸 / ${project.objects.length} 个对象 / ${project.issues.length} 项问题` : "等待载入项目";
  const selectedDrawingObjects = project?.objects.filter((object) => object.drawing_id === selectedDrawing) ?? [];
  const selectedOcrSummary = sourceSummary(selectedDrawingObjects);
  const externalPassed = acceptanceStatus?.passed.some((item) => item.name === "external_public_drawing_blind_test");
  const selectedOcrProvider = ocrStatus?.providers.find((item) => item.selected);
  const opsCards = [
    { label: "定位 OCR", value: selectedOcrProvider?.provider ?? ocrStatus?.provider ?? "Windows OCR", detail: selectedOcrProvider?.supports_bbox ? "bbox 已返回" : "bbox 待确认" },
    { label: "文档理解", value: unlimitedStatus?.available ? "Unlimited-OCR / 本地" : "Windows OCR 降级", detail: unlimitedStatus?.available ? "unlimitedocrlocal:latest 真实可用" : unlimitedStatus?.reason ?? "等待自检" },
    { label: "视觉核验", value: providerSettings?.vision_provider === "ollama" ? "Moondream / 本地" : providerSettings?.vision_provider ?? "Mock", detail: provider.fallback_used ? "允许降级" : "局部证据核验" },
    { label: "文本解释", value: providerSettings?.text_provider === "ollama" ? "Qwen / 本地" : providerSettings?.text_provider ?? "Mock", detail: provider.fallback_used ? "模板解释降级" : "问题解释与建议" },
    { label: "规则引擎", value: project ? "已运行" : "待运行", detail: project ? `${project.issues.length} 项正式问题` : "正式问题来自规则/几何" },
    { label: "数据位置", value: dataLocationLabel(provider, ocrStatus), detail: externalPassed ? "真实图纸 Hash 已记录" : projectSourceLabel(project?.project_id) }
  ];

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <strong>工智审图</strong>
          <span>工业图纸 AI 辅助审查工作台</span>
        </div>
        <button className="primary" onClick={loadDemo}>载入演示</button>
        <button onClick={loadRealSample}>真实样例</button>
        <button onClick={runSelfCheck}>系统自检</button>
        <button className="primary" onClick={enterCompetitionDemo}>进入比赛演示</button>
        <button onClick={resetCompetitionDemo}>演示重置</button>
        <button disabled={!project} onClick={() => project && window.open(reportUrl(project, "html"), "_blank")}>HTML 报告</button>
        <button disabled={!project} onClick={() => project && window.open(reportUrl(project, "pdf"), "_blank")}>PDF</button>
        <button disabled={!project} onClick={() => project && window.open(reportUrl(project, "docx"), "_blank")}>DOCX</button>
        <button onClick={testProvider}>模型测试</button>
        <span className="badge" title={provider.fallback_reason ?? undefined}>{providerText(provider)}</span>
        <span className="systemState">{issueSummary}</span>
        <span className="message" aria-live="polite">{message}</span>
      </header>
      <section className="opsRibbon" aria-label="运行证据">
        {opsCards.map((card) => (
          <div className="opsCard" key={card.label}>
            <span>{card.label}</span>
            <strong>{card.value}</strong>
            <small>{card.detail}</small>
          </div>
        ))}
      </section>
      {showSelfCheck ? (
        <section className="selfCheckPanel" aria-label="系统自检">
          <div className="sectionHead">
            <div>
              <strong>系统自检</strong>
              <span>{selfCheckText(selfCheck)}，运行模式：{selfCheck?.mode ?? "competition-demo"}</span>
            </div>
            <button onClick={runSelfCheck}>重新检查</button>
          </div>
          <div className="fallbackLine">
            降级顺序：{selfCheck?.degradation_order.join(" → ") ?? "Unlimited-OCR → Windows OCR → 规则证据 → 模板解释 → Mock"}
          </div>
          <div className="selfCheckGrid">
            {(selfCheck?.checks ?? []).map((item) => (
              <div className={`selfCheckItem status-${item.status}`} key={item.key}>
                <div>
                  <strong>{item.label}</strong>
                  <span className={`statusPill status-${item.status}`}>{statusText(item.status)}</span>
                </div>
                <p>{item.message}</p>
                <small>修复建议：{item.suggestion}</small>
              </div>
            ))}
          </div>
        </section>
      ) : null}
      {showCompetitionDemo ? (
        <section className="competitionPanel" aria-label="比赛演示模式">
          <div className="sectionHead">
            <div>
              <strong>比赛演示模式</strong>
              <span>固定流程、离线重放、模型失败可降级，正式问题只来自规则或几何引擎。</span>
            </div>
            <div className="demoActions">
              <button onClick={enterCompetitionDemo}>重新进入</button>
              <button onClick={resetCompetitionDemo}>重置</button>
            </div>
          </div>
          <ol className="demoFlow">
            <li>显示图纸来源和 Hash</li>
            <li>导入图纸</li>
            <li>展示解析过程</li>
            <li>展示 Windows OCR</li>
            <li>展示 Unlimited-OCR</li>
            <li>展示融合标题栏</li>
            <li>执行规则</li>
            <li>展示问题证据</li>
            <li>调用 Moondream 核验一个问题</li>
            <li>调用 Qwen 解释一个问题</li>
            <li>人工确认</li>
            <li>导出报告</li>
          </ol>
          <div className="demoArtifacts">
            <span>产物目录：{competitionDemo?.artifact_dir ?? "等待生成"}</span>
            <button disabled={!competitionDemo?.comparison} onClick={() => competitionDemo && window.open("/artifacts/competition_demo/comparison.html", "_blank")}>打开 OCR 对比</button>
            <button disabled={!competitionDemo?.report} onClick={() => competitionDemo && window.open("/artifacts/competition_demo/final_report.html", "_blank")}>打开最终报告</button>
            <span>耗时：{competitionDemo ? `${Math.round((competitionDemo.timings.total_ms ?? 0) / 1000)} 秒` : "待运行"}</span>
          </div>
        </section>
      ) : null}
      <main className="layout">
        <aside className="panel">
          <h2>项目台账</h2>
          <div className="projectList">
            {projects.map((item) => (
              <button key={item.project_id} className={project?.project_id === item.project_id ? "selected" : ""} onClick={async () => {
                const next = await getJson<ProjectState>(`/api/projects/${item.project_id}`);
                setProject(next);
                setSelectedDrawing(next.drawings[0]?.drawing_id ?? "");
                setSelectedIssue("");
              }}>
                <strong>{item.name}</strong>
                <small>{item.drawing_count} 张图纸 / {item.issue_count} 项问题 / {labelOf(statusLabel, item.review_status)}</small>
              </button>
            ))}
          </div>

          <h2>新建与上传</h2>
          <label className="formLabel" htmlFor="project-name">项目名称</label>
          <input id="project-name" value={projectName} onChange={(event) => setProjectName(event.target.value)} />
          <button onClick={createProject}>新建空项目</button>
          <label className="formLabel" htmlFor="drawing-files">图纸文件</label>
          <input id="drawing-files" type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.svg,.dxf,.ifc,.dwg,.json,.txt" onChange={(event) => setFiles(event.target.files)} />
          <label className="formLabel" htmlFor="discipline-select">专业修正</label>
          <select id="discipline-select" value={discipline} onChange={(event) => setDiscipline(event.target.value)}>
            <option value="">自动识别专业</option>
            <option value="architecture">建筑</option>
            <option value="structure">结构</option>
            <option value="electrical">电气</option>
            <option value="unknown">待人工判定</option>
          </select>
          <button onClick={uploadProject}>上传并审查</button>
          <p className="hint">支持 PDF / PNG / JPG / SVG / DXF / IFC；DWG 进入转换提示。</p>

          <h2>模型设置</h2>
          {providerSettings ? (
            <div className="providerBox">
              <label className="formLabel" htmlFor="text-provider">文本模型</label>
              <select id="text-provider" value={providerSettings.text_provider} onChange={(event) => setProviderSettings({ ...providerSettings, text_provider: event.target.value })}>
                <option value="mock">Mock 降级</option>
                <option value="openai">OpenAI-Compatible</option>
                <option value="ollama">Ollama 本地</option>
              </select>
              <label className="formLabel" htmlFor="vision-provider">视觉模型</label>
              <select id="vision-provider" value={providerSettings.vision_provider} onChange={(event) => setProviderSettings({ ...providerSettings, vision_provider: event.target.value })}>
                <option value="mock">Mock 降级</option>
                <option value="openai">OpenAI-Compatible</option>
                <option value="ollama">Ollama 本地</option>
              </select>
              <label className="formLabel" htmlFor="openai-base">OpenAI Base URL</label>
              <input id="openai-base" value={providerSettings.openai_base_url} onChange={(event) => setProviderSettings({ ...providerSettings, openai_base_url: event.target.value })} placeholder="https://api.openai.com/v1" />
              <label className="formLabel" htmlFor="openai-key">OpenAI API Key</label>
              <input id="openai-key" type="password" value={openaiApiKey} onChange={(event) => setOpenaiApiKey(event.target.value)} placeholder={providerSettings.openai_api_key_configured ? "已配置，留空保留" : "未配置"} />
              <div className="providerGrid">
                <input value={providerSettings.openai_text_model} onChange={(event) => setProviderSettings({ ...providerSettings, openai_text_model: event.target.value })} aria-label="OpenAI 文本模型" />
                <input value={providerSettings.openai_vision_model} onChange={(event) => setProviderSettings({ ...providerSettings, openai_vision_model: event.target.value })} aria-label="OpenAI 视觉模型" />
                <input value={providerSettings.ollama_base_url} onChange={(event) => setProviderSettings({ ...providerSettings, ollama_base_url: event.target.value })} aria-label="Ollama 地址" />
                <input value={providerSettings.ollama_text_model} onChange={(event) => setProviderSettings({ ...providerSettings, ollama_text_model: event.target.value })} aria-label="Ollama 文本模型" />
              </div>
              <div className="providerActions">
                <button onClick={saveProviderSettings}>保存设置</button>
                <button onClick={testProvider}>连接测试</button>
              </div>
              <div className="providerLogs">
                {providerLogs.slice(-4).map((log, index) => (
                  <span key={`${log.ts}-${index}`}>{log.provider ?? "unknown"} / {log.capability ?? "-"} / {log.ok ? "成功" : "降级"}</span>
                ))}
              </div>
            </div>
          ) : <p className="hint">正在读取模型设置...</p>}

          <h2>OCR 状态</h2>
          <div className="providerBox">
            <label className="formLabel" htmlFor="ocr-provider">OCR Provider</label>
            <select id="ocr-provider" value={ocrStatus?.provider ?? "sidecar"} onChange={(event) => void saveOcrProvider(event.target.value)}>
              <option value="sidecar">Sidecar OCR</option>
              <option value="windows-ocr">Windows 本地 OCR</option>
              <option value="paddle">PaddleOCR</option>
              <option value="unlimited-ocr">Unlimited-OCR 实验</option>
              <option value="vision">视觉模型降级</option>
              <option value="auto">自动路由</option>
            </select>
            <p className="hint">切换后会影响后续上传解析。未安装或未配置的 Provider 会保留状态说明并自动降级。</p>
            <div className="providerLogs">
              {(ocrStatus?.providers ?? []).map((item) => (
                <span key={item.provider}>
                  {item.selected ? "● " : "○ "}
                  {item.provider} / {item.available ? "可用" : "未安装或未配置"} / bbox {item.supports_bbox ? "支持" : "不支持"}
                  {item.reason ? ` / ${item.reason}` : ""}
                </span>
              ))}
            </div>
            <p className="hint">
              Unlimited-OCR：{unlimitedStatus?.available ? "兼容可用" : "未通过兼容性验证"}
              {unlimitedStatus?.report_exists ? ` / Ollama模型 ${unlimitedStatus.ollama_model_present ? "存在" : "缺失"} / GGUF ${unlimitedStatus.local_files_complete ? "完整" : "缺失"} / 服务 ${unlimitedStatus.service_configured ? "已配置" : "未配置"}` : " / 尚未生成兼容性报告"}
              {unlimitedStatus?.reason ? ` / ${unlimitedStatus.reason}` : ""}
            </p>
            <p className="hint">
              Ollama 视觉能力：{visionInventory?.report_exists ? `${visionInventory.vision_capable_count} / ${visionInventory.model_count ?? 0} 个模型支持图片输入` : "尚未生成模型盘点报告"}
              {visionInventory?.vision_models?.length ? ` / ${visionInventory.vision_models.join(", ")}` : ""}
            </p>
            <p className={acceptanceStatus?.complete ? "acceptanceLine ok" : "acceptanceLine"}>
              本地验收：{acceptanceText(acceptanceStatus)}
            </p>
          </div>

          <h2>图纸清单</h2>
          <div className="drawingList">
            {project?.drawings.map((drawing) => (
              <button key={drawing.drawing_id} className={selectedDrawing === drawing.drawing_id ? "selected" : ""} onClick={() => setSelectedDrawing(drawing.drawing_id)}>
                <span>{labelOf(disciplineLabel, drawing.discipline)}</span>
                <strong>{drawing.title}</strong>
                <small>{drawing.sheet_number ?? "图号缺失"} / {drawing.file_type.toUpperCase()}</small>
                {drawing.ai_classification || drawing.title_block ? (
                  <small>AI 分类 {labelOf(disciplineLabel, drawing.ai_classification?.discipline)} {percent(drawing.ai_classification?.confidence)}{drawing.title_block?.scale ? ` / 比例 ${drawing.title_block.scale}` : ""}</small>
                ) : null}
              </button>
            ))}
          </div>
          <p className="notice">AI 识别只作为设计校核和人工审图辅助；正式结论仍需具备资质的专业人员确认。</p>
        </aside>

        <section className="viewer">
          <div className="viewerHead">
            <div>
              <span className="eyebrow">图纸视窗</span>
              <h1>{activeDrawing?.title ?? "等待选择图纸"}</h1>
            </div>
            <span>{project ? `${project.objects.length} 个对象 / ${project.issues.length} 项问题` : ""}</span>
          </div>
          {project && activeDrawing ? (
            <div className="drawingStage" data-has-overlay={overlay && canOverlay ? "true" : "false"}>
              {activeDrawing.file_type === "svg" ? (
                <object className="drawingObject" data={`/api/projects/${project.project_id}/drawings/${activeDrawing.drawing_id}/file`} type="image/svg+xml" aria-label={`${activeDrawing.title ?? activeDrawing.drawing_id} 图纸`} />
              ) : (
                <iframe title="图纸查看器" src={`/api/projects/${project.project_id}/drawings/${activeDrawing.drawing_id}/file`} />
              )}
              {overlay && canOverlay ? (
                <svg className="issueOverlay" viewBox="0 0 900 620" aria-label={`已选问题定位：${activeIssue?.title}`}>
                  <rect className="issueOverlayBox" x={overlay.x} y={overlay.y} width={overlay.width} height={overlay.height} />
                  <path className="issueOverlayGuide" d={`M ${overlay.x} ${overlay.y} h 42 M ${overlay.x} ${overlay.y} v 42 M ${overlay.x + overlay.width} ${overlay.y + overlay.height} h -42 M ${overlay.x + overlay.width} ${overlay.y + overlay.height} v -42`} />
                  <g transform={`translate(${Math.min(overlay.x, 610)} ${Math.max(24, overlay.y - 12)})`}>
                    <rect className="issueOverlayLabelBg" x="0" y="-22" width="282" height="22" rx="3" />
                    <text className="issueOverlayLabel" x="8" y="-7">{activeIssue ? labelOf(severityLabel, activeIssue.severity) : ""} | {activeIssue?.rule_id}</text>
                  </g>
                </svg>
              ) : null}
            </div>
          ) : <div className="empty">请选择项目，或载入内置演示。</div>}

          {activeEvidenceUrl ? (
            <a className="evidencePreview" href={activeEvidenceUrl} target="_blank" rel="noreferrer">
              <span>证据快照</span>
              <img src={activeEvidenceUrl} alt={`${activeIssue?.title} 的证据快照`} />
            </a>
          ) : null}
          {activeRegionUrl ? <a className="regionLink" href={activeRegionUrl} target="_blank" rel="noreferrer">打开局部核验切片</a> : null}

          <div className="issueDetail">
            {activeIssue ? (
              <>
                <div className="detailHeader">
                  <span className={`severity severity-${activeIssue.severity}`}>{labelOf(severityLabel, activeIssue.severity)}</span>
                  <strong>{activeIssue.title}</strong>
                </div>
                <dl>
                  <div><dt>规则编号</dt><dd>{activeIssue.rule_id}</dd></div>
                  <div><dt>生成来源</dt><dd>{engineLabel(activeIssue.generated_by)}</dd></div>
                  <div><dt>复核状态</dt><dd>{labelOf(statusLabel, activeIssue.review_status)}</dd></div>
                  <div><dt>规则置信度</dt><dd>{percent(activeIssue.confidence)}</dd></div>
                  <div><dt>涉及图纸</dt><dd>{activeIssue.drawing_refs.join("、") || "无"}</dd></div>
                  <div><dt>定位框</dt><dd>{activeIssue.location.bbox.join(", ") || "无"}</dd></div>
                  <div><dt>OCR 来源</dt><dd>{selectedOcrSummary}</dd></div>
                  <div><dt>证据说明</dt><dd>{evidenceSummary(activeIssue)}</dd></div>
                  <div><dt>检测值</dt><dd>{formatRecord(activeIssue.detected_values)}</dd></div>
                  <div><dt>规则要求</dt><dd>{formatRecord(activeIssue.required_values)}</dd></div>
                </dl>
                <p>{activeIssue.description}</p>
                <div className="boundaryBlock">
                  <strong>模型参与边界</strong>
                  <span>正式问题来自规则或几何证据；OCR/VLM 只提供识别与核验；LLM 只生成解释和整改建议；最终结论保留人工复核。</span>
                </div>
                {activeIssue.ai_explanation ? (
                  <div className="aiBlock">
                    <strong>文本模型解释</strong>
                    <p>{activeIssue.ai_explanation.summary}</p>
                    <small>{activeIssue.ai_explanation.recommendation}</small>
                  </div>
                ) : null}
                {activeIssue.evidence[0]?.ai_verification ? (
                  <div className="aiBlock">
                    <strong>视觉局部核验</strong>
                    <p>
                      {verificationLabel(activeIssue.evidence[0].ai_verification.verdict)}
                      {typeof activeIssue.evidence[0].ai_verification.confidence === "number" ? ` / 置信度 ${Math.round(activeIssue.evidence[0].ai_verification.confidence * 100)}%` : ""}
                    </p>
                    <small>{activeIssue.evidence[0].ai_verification.recommendation}</small>
                  </div>
                ) : null}
              </>
            ) : <span className="emptyDetail">选择右侧问题后显示复核依据。</span>}
          </div>
        </section>

        <aside className="panel right">
          <h2>问题清单</h2>
          <div className="filters">
            <select value={severity} onChange={(event) => setSeverity(event.target.value)}>
              <option value="">全部等级</option>
              <option value="critical">严重</option>
              <option value="high">高</option>
              <option value="medium">中</option>
              <option value="low">低</option>
              <option value="info">提示</option>
            </select>
            <select value={status} onChange={(event) => setStatus(event.target.value)}>
              <option value="">全部状态</option>
              <option value="pending">待复核</option>
              <option value="confirmed">已确认</option>
              <option value="rejected">已驳回</option>
              <option value="false_positive">误报</option>
            </select>
          </div>
          <div className="issueList">
            {issues.map((issue) => (
              <button key={issue.issue_id} className={selectedIssue === issue.issue_id ? "issue selected" : "issue"} onClick={() => {
                setSelectedIssue(issue.issue_id);
                if (issue.drawing_refs[0]) setSelectedDrawing(issue.drawing_refs[0]);
              }}>
                <strong>{issue.title}</strong>
                <span>{labelOf(severityLabel, issue.severity)} / {issue.rule_id}</span>
                <small>{labelOf(statusLabel, issue.review_status)}</small>
              </button>
            ))}
          </div>
          <div className="reviewActions">
            <button onClick={() => updateReview("confirmed")}>确认</button>
            <button onClick={() => updateReview("rejected")}>驳回</button>
            <button onClick={() => updateReview("false_positive")}>误报</button>
          </div>
        </aside>
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
