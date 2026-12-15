import { useCallback, useEffect, useMemo, useState } from "react";
import { ASSISTANTS, api, type FileInfo } from "./api";

type Theme = "light" | "dark";

function preferTheme(): Theme {
  if (typeof window === "undefined") return "light";
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function isPreviewableImage(info: FileInfo | null) {
  return Boolean(info?.mime_hint?.startsWith("image/"));
}

function isPreviewableVideo(info: FileInfo | null) {
  return Boolean(info?.mime_hint?.startsWith("video/"));
}

export default function App() {
  const [theme, setTheme] = useState<Theme>(() => {
    return (localStorage.getItem("paramedit-theme") as Theme) || preferTheme();
  });
  const [assistant, setAssistant] = useState("chatgpt");
  const [instruction, setInstruction] = useState("");
  const [filePath, setFilePath] = useState<string | null>(null);
  const [fileInfo, setFileInfo] = useState<FileInfo | null>(null);
  const [outputPath, setOutputPath] = useState<string | null>(null);
  const [outputInfo, setOutputInfo] = useState<FileInfo | null>(null);
  const [pepText, setPepText] = useState("");
  const [pepDocument, setPepDocument] = useState<Record<string, unknown> | null>(null);
  const [status, setStatus] = useState("Ready — files stay on this device.");
  const [statusKind, setStatusKind] = useState<"ok" | "err" | "warn" | "">("");
  const [busy, setBusy] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [timeline, setTimeline] = useState<unknown[]>([]);
  const [errors, setErrors] = useState<unknown[]>([]);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [settings, setSettings] = useState<Record<string, unknown>>({});
  const [apiKey, setApiKey] = useState("");
  const [doctor, setDoctor] = useState<Record<string, unknown> | null>(null);
  const [version, setVersion] = useState("");

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("paramedit-theme", theme);
  }, [theme]);

  const refreshSession = useCallback(async () => {
    try {
      const s = await api.session();
      setTimeline(s.timeline || []);
      setErrors(s.errors || []);
    } catch {
      /* API may be offline during frontend-only preview */
    }
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const h = await api.health();
        setVersion(h.version);
        setStatus(`${h.tagline} · v${h.version}`);
        setStatusKind("ok");
        const s = await api.settings();
        setSettings(s.settings);
        if (typeof s.settings.assistant === "string") setAssistant(s.settings.assistant);
        const d = await api.doctor();
        setDoctor(d);
        await refreshSession();
      } catch (err) {
        setStatus(err instanceof Error ? err.message : "Backend offline");
        setStatusKind("err");
      }
    })();
  }, [refreshSession]);

  const onFile = async (file: File) => {
    setBusy(true);
    setStatus("Uploading to local workspace…");
    setStatusKind("");
    try {
      const res = await api.upload(file);
      setFilePath(res.path);
      setFileInfo(res.info);
      setOutputPath(null);
      setOutputInfo(null);
      setStatus(`Selected ${res.info.path}`);
      setStatusKind("ok");
      await refreshSession();
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Upload failed");
      setStatusKind("err");
    } finally {
      setBusy(false);
    }
  };

  const copyPrompt = async () => {
    if (!instruction.trim()) {
      setStatus("Describe the edit first.");
      setStatusKind("warn");
      return;
    }
    setBusy(true);
    try {
      const res = await api.bridgePrompt({
        instruction,
        path: filePath || undefined,
        assistant,
        include_full_instructions: true,
      });
      await navigator.clipboard.writeText(res.prompt);
      setStatus(`Prompt copied for ${res.assistant}. Paste into the free chatbot, then import the JSON reply.`);
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Copy failed");
      setStatusKind("err");
    } finally {
      setBusy(false);
    }
  };

  const importPep = async () => {
    if (!pepText.trim()) {
      setStatus("Paste AI JSON first.");
      setStatusKind("warn");
      return;
    }
    setBusy(true);
    try {
      const res = await api.validatePep(pepText, filePath || undefined);
      if (!res.ok || !res.document) {
        setStatus(res.errors.join("; ") || "Invalid PEP JSON");
        setStatusKind("err");
        setPepDocument(null);
        return;
      }
      setPepDocument(res.document);
      setStatus(
        res.requires_confirmation
          ? "Valid PEP — confirmation required before execute."
          : "Valid PEP — ready to dry-run or execute.",
      );
      setStatusKind(res.requires_confirmation ? "warn" : "ok");
      if (res.warnings.length) {
        setStatus((s) => `${s} ${res.warnings[0]}`);
      }
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Import failed");
      setStatusKind("err");
    } finally {
      setBusy(false);
    }
  };

  const runDry = async () => {
    if (!pepDocument) {
      setStatus("Import valid PEP JSON first.");
      setStatusKind("warn");
      return;
    }
    setBusy(true);
    setStatus("Dry-run…");
    try {
      const out = await api.dryRunPep(pepDocument, filePath || undefined);
      setStatus(out.success ? "Dry-run OK — review timeline, then execute." : String(out.errors));
      setStatusKind(out.success ? "ok" : "err");
      await refreshSession();
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Dry-run failed");
      setStatusKind("err");
    } finally {
      setBusy(false);
    }
  };

  const runExecute = async (allowDestructive: boolean) => {
    if (!pepDocument) return;
    setBusy(true);
    setStatus("Executing locally…");
    setConfirmOpen(false);
    try {
      const out = await api.executePep(pepDocument, filePath || undefined, allowDestructive);
      if (out.success) {
        const finalOut = typeof out.final_output === "string" ? out.final_output : null;
        setOutputPath(finalOut);
        if (finalOut) {
          try {
            setOutputInfo(await api.inspect(finalOut));
          } catch {
            setOutputInfo(null);
          }
        }
        setStatus(`Done → ${finalOut || "see results"}`);
        setStatusKind("ok");
      } else if (out.requires_confirmation || out.phase === "confirmation") {
        setConfirmOpen(true);
        setStatus("Confirmation required for destructive/overwrite operations.");
        setStatusKind("warn");
      } else {
        setStatus(Array.isArray(out.errors) ? out.errors.join("; ") : "Execute failed");
        setStatusKind("err");
      }
      await refreshSession();
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Execute failed");
      setStatusKind("err");
    } finally {
      setBusy(false);
    }
  };

  const tryLocalAi = async () => {
    if (!instruction.trim()) return;
    setBusy(true);
    try {
      const out = await api.generateAi(instruction, filePath || undefined, assistant);
      if (out.document) {
        setPepDocument(out.document as Record<string, unknown>);
        setPepText(JSON.stringify(out.document, null, 2));
      }
      setStatus(out.success ? "Local/API AI produced valid PEP." : String(out.error || "AI failed"));
      setStatusKind(out.success ? "ok" : "err");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "AI generate failed");
      setStatusKind("err");
    } finally {
      setBusy(false);
    }
  };

  const saveSettings = async () => {
    setBusy(true);
    try {
      const next = {
        ...settings,
        assistant,
        theme,
      };
      await api.saveSettings(next, apiKey || null);
      setSettings(next);
      setSettingsOpen(false);
      setStatus("Settings saved locally. Telemetry remains off.");
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Save failed");
      setStatusKind("err");
    } finally {
      setBusy(false);
    }
  };

  const beforeUrl = useMemo(
    () => (filePath ? api.fileUrl(filePath) : null),
    [filePath],
  );
  const afterUrl = useMemo(
    () => (outputPath ? api.fileUrl(outputPath) : null),
    [outputPath],
  );

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <h1>ParamEdit</h1>
          <p>One Skill. Unlimited Editing. · Param Web Solutions{version ? ` · v${version}` : ""}</p>
        </div>
        <div className="top-actions">
          <button className="btn btn-ghost" type="button" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
            {theme === "dark" ? "Light" : "Dark"}
          </button>
          <button className="btn" type="button" onClick={() => setSettingsOpen(true)}>
            Settings
          </button>
          <button
            className="btn"
            type="button"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              try {
                await api.undo();
                setStatus("Undo requested");
                setStatusKind("ok");
                await refreshSession();
              } catch (err) {
                setStatus(err instanceof Error ? err.message : "Undo failed");
                setStatusKind("err");
              } finally {
                setBusy(false);
              }
            }}
          >
            Undo
          </button>
        </div>
      </header>

      <div className="layout">
        <section className="panel stack">
          <h2>Workspace</h2>
          <div
            className={`dropzone ${dragOver ? "dragover" : ""}`}
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragOver(false);
              const f = e.dataTransfer.files?.[0];
              if (f) void onFile(f);
            }}
          >
            <div>
              <strong>Drop a file here</strong>
              <span>Images, video, audio, PDF, Office, or source — processed locally</span>
              <div className="row" style={{ marginTop: "0.85rem", justifyContent: "center" }}>
                <label className="btn btn-primary" style={{ display: "inline-block" }}>
                  Choose file
                  <input
                    type="file"
                    hidden
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) void onFile(f);
                    }}
                  />
                </label>
              </div>
            </div>
          </div>

          <div className="preview">
            {beforeUrl && isPreviewableImage(fileInfo) ? (
              <img src={beforeUrl} alt="Selected file preview" />
            ) : beforeUrl && isPreviewableVideo(fileInfo) ? (
              <video src={beforeUrl} controls />
            ) : fileInfo ? (
              <div className="meta">{JSON.stringify(fileInfo, null, 2)}</div>
            ) : (
              <div className="meta">No file selected</div>
            )}
          </div>

          {(beforeUrl || afterUrl) && (
            <div className="compare">
              <figure>
                {beforeUrl && isPreviewableImage(fileInfo) ? (
                  <img src={beforeUrl} alt="Before" />
                ) : (
                  <div className="meta">Before</div>
                )}
                <figcaption>Before</figcaption>
              </figure>
              <figure>
                {afterUrl && isPreviewableImage(outputInfo || fileInfo) ? (
                  <img src={afterUrl} alt="After" />
                ) : (
                  <div className="meta">{outputPath ? outputPath : "After (run execute)"}</div>
                )}
                <figcaption>After</figcaption>
              </figure>
            </div>
          )}

          <h2>Editing timeline</h2>
          <ul className="timeline">
            {timeline.length === 0 && <li><span>No events yet</span></li>}
            {[...timeline].reverse().slice(0, 20).map((item, i) => (
              <li key={i}>
                <span>{JSON.stringify(item)}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="panel stack">
          <h2>AI assistant</h2>
          <div className="chips">
            {ASSISTANTS.map((a) => (
              <button
                key={a.id}
                type="button"
                className={`chip ${assistant === a.id ? "active" : ""}`}
                onClick={() => setAssistant(a.id)}
              >
                {a.label}
              </button>
            ))}
          </div>

          <label>
            Natural-language edit
            <textarea
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              placeholder="e.g. Resize to 1080×1080 and add a ParamEdit watermark"
            />
          </label>

          <div className="row">
            <button className="btn btn-primary" type="button" disabled={busy} onClick={() => void copyPrompt()}>
              Copy AI prompt
            </button>
            <button className="btn" type="button" disabled={busy} onClick={() => void tryLocalAi()}>
              Generate via Local/API AI
            </button>
          </div>
          <p className="status">
            Free chatbot mode needs no API key. Copy the prompt → paste into {assistant} → paste JSON below.
          </p>

          <label>
            Import AI-generated PEP JSON
            <textarea
              className="mono"
              value={pepText}
              onChange={(e) => setPepText(e.target.value)}
              placeholder='{"version":"1.0","operations":[...]}'
            />
          </label>

          <div className="row">
            <button className="btn" type="button" disabled={busy} onClick={() => void importPep()}>
              Validate import
            </button>
            <button className="btn" type="button" disabled={busy || !pepDocument} onClick={() => void runDry()}>
              Dry-run
            </button>
            <button
              className="btn btn-primary"
              type="button"
              disabled={busy || !pepDocument}
              onClick={() => void runExecute(false)}
            >
              Execute
            </button>
            {outputPath && (
              <a className="btn" href={api.exportUrl(outputPath)} download>
                Export
              </a>
            )}
          </div>

          {busy && (
            <div className="progress" aria-hidden>
              <span />
            </div>
          )}

          <p className={`status ${statusKind}`}>{status}</p>

          <h2>Error log</h2>
          <div className="errors">
            {errors.length === 0
              ? "No errors"
              : errors
                  .slice(-10)
                  .map((e) => JSON.stringify(e))
                  .join("\n")}
          </div>

          {pepDocument && (
            <>
              <h2>Validated protocol</h2>
              <pre className="mono preview" style={{ margin: 0, maxHeight: 220, overflow: "auto" }}>
                {JSON.stringify(pepDocument, null, 2)}
              </pre>
            </>
          )}
        </section>
      </div>

      <p className="footer-note">
        Local-only by default · Telemetry off · No unpaid-subscription bypass · MIT ·{" "}
        {doctor ? `Doctor: ${JSON.stringify((doctor as { dependencies?: { ok?: boolean } }).dependencies?.ok)}` : "…"}
      </p>

      {settingsOpen && (
        <div className="modal-backdrop" role="presentation" onClick={() => setSettingsOpen(false)}>
          <div
            className="modal stack"
            role="dialog"
            aria-label="Settings"
            onClick={(e) => e.stopPropagation()}
          >
            <h3>Settings & dependencies</h3>
            <label>
              AI mode
              <select
                value={String(settings.ai_mode || "bridge")}
                onChange={(e) => setSettings({ ...settings, ai_mode: e.target.value })}
              >
                <option value="bridge">Free chatbot (Prompt Bridge)</option>
                <option value="local">Local AI (Ollama / LM Studio)</option>
                <option value="api">API (optional credentials)</option>
              </select>
            </label>
            <label>
              Local AI base URL
              <input
                type="text"
                value={String((settings.local_ai as { base_url?: string } | undefined)?.base_url || "")}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    local_ai: {
                      ...((settings.local_ai as object) || {}),
                      base_url: e.target.value,
                    },
                  })
                }
              />
            </label>
            <label>
              Local / API model
              <input
                type="text"
                value={
                  String(
                    settings.ai_mode === "api"
                      ? (settings.api as { model?: string } | undefined)?.model || ""
                      : (settings.local_ai as { model?: string } | undefined)?.model || "",
                  )
                }
                onChange={(e) => {
                  if (settings.ai_mode === "api") {
                    setSettings({
                      ...settings,
                      api: { ...((settings.api as object) || {}), model: e.target.value },
                    });
                  } else {
                    setSettings({
                      ...settings,
                      local_ai: { ...((settings.local_ai as object) || {}), model: e.target.value },
                    });
                  }
                }}
              />
            </label>
            <label>
              API base URL (optional)
              <input
                type="text"
                value={String((settings.api as { base_url?: string } | undefined)?.base_url || "")}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    api: { ...((settings.api as object) || {}), base_url: e.target.value },
                  })
                }
              />
            </label>
            <label>
              API key (stored in ~/.paramedit/secrets.json, chmod 600)
              <input
                type="password"
                value={apiKey}
                placeholder="Leave blank to keep existing"
                onChange={(e) => setApiKey(e.target.value)}
                autoComplete="off"
              />
            </label>
            <p className="status">Telemetry is disabled by default and forced off on save.</p>
            {doctor && (
              <pre className="mono" style={{ maxHeight: 160, overflow: "auto", margin: 0 }}>
                {JSON.stringify(doctor, null, 2)}
              </pre>
            )}
            <div className="row">
              <button className="btn btn-primary" type="button" onClick={() => void saveSettings()}>
                Save
              </button>
              <button className="btn" type="button" onClick={() => setSettingsOpen(false)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {confirmOpen && (
        <div className="modal-backdrop" role="presentation">
          <div className="modal stack" role="dialog" aria-label="Confirm destructive edit">
            <h3>Confirm destructive changes</h3>
            <p className="status warn">
              This PEP requests overwrite or a destructive action. Originals are backed up when backup is enabled.
            </p>
            <div className="row">
              <button className="btn btn-primary" type="button" onClick={() => void runExecute(true)}>
                Approve & execute
              </button>
              <button className="btn" type="button" onClick={() => setConfirmOpen(false)}>
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
