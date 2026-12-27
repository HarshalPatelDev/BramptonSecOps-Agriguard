"use client";

import {
  Background,
  Controls,
  Handle,
  MiniMap,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import { FormEvent, KeyboardEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  type Asset,
  type AssetCreate,
  type Connection,
  type ConnectionCreate,
  type Finding,
  type OperationalBatch,
  type OperationalIssue,
  type OperationsSummary,
  type Organization,
  createAsset,
  createConnection,
  getAssets,
  getConnections,
  getFindings,
  getOperationalBatches,
  getOperationalIssues,
  getOperationsSummary,
  getOrganizations,
} from "@/src/lib/api";

const priorities: Finding["priority"][] = [
  "Act now",
  "Next up",
  "Plan a fix",
  "Keep an eye on it",
  "Good to know",
];
const sections = ["Inventory", "Risk findings", "Topology map", "Operations"] as const;
type Section = (typeof sections)[number];
type AssetNodeData = { label: string; zone: string; severity: string; onSelect: () => void };
type AssetFlowNode = Node<AssetNodeData, "assetCard">;

function AssetMapNode({ data }: NodeProps<AssetFlowNode>) {
  return (
    <button className={`map-node ${data.severity}`} onClick={data.onSelect} type="button">
      <Handle type="target" position={Position.Left} />
      <span className="map-node-title">{data.label}</span>
      <span className="map-node-zone">{data.zone}</span>
      <Handle type="source" position={Position.Right} />
    </button>
  );
}

const nodeTypes = { assetCard: AssetMapNode };

function BrandMark({ asset }: { asset: Asset }) {
  const [failed, setFailed] = useState(false);
  const initials = asset.name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
  const source = asset.logo_url || (asset.brand_slug
    ? `https://cdn.simpleicons.org/${encodeURIComponent(asset.brand_slug)}`
    : null);

  if (!source || failed) return <span className="brand-fallback" aria-hidden="true">{initials || "?"}</span>;
  return (
    <img
      className="brand-logo"
      src={source}
      alt=""
      onError={() => setFailed(true)}
      referrerPolicy="no-referrer"
    />
  );
}

function Dialog({ title, children, onClose }: { title: string; children: React.ReactNode; onClose: () => void }) {
  const dialogRef = useRef<HTMLElement | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const dialog = dialogRef.current;
    const initialFocus = dialog?.querySelector<HTMLElement>(
      "button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex='-1'])",
    );
    (initialFocus ?? dialog)?.focus();
    return () => previousFocus?.focus();
  }, []);

  function handleKeyDown(event: KeyboardEvent<HTMLElement>) {
    const dialog = dialogRef.current;
    if (event.key === "Escape") {
      event.preventDefault();
      onCloseRef.current();
      return;
    }
    if (event.key !== "Tab" || !dialog) return;

    const focusable = Array.from(dialog.querySelectorAll<HTMLElement>(
      "button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex='-1'])",
    ));
    if (focusable.length === 0) {
      event.preventDefault();
      dialog.focus();
      return;
    }

    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    const focusIsOutside = !dialog.contains(document.activeElement);
    if (event.shiftKey && (document.activeElement === first || focusIsOutside)) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && (document.activeElement === last || focusIsOutside)) {
      event.preventDefault();
      first.focus();
    }
  }

  return (
    <div className="dialog-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose();
    }}>
      <section
        className="dialog"
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="dialog-title"
        tabIndex={-1}
        onKeyDown={handleKeyDown}
      >
        <div className="dialog-heading">
          <h2 id="dialog-title">{title}</h2>
          <button className="icon-button" type="button" onClick={onClose} aria-label="Close dialog">×</button>
        </div>
        {children}
      </section>
    </div>
  );
}

function money(amount: string | null, currency: string): string {
  if (amount === null) return "Not recorded";
  const value = Number(amount);
  return new Intl.NumberFormat(undefined, { style: "currency", currency }).format(value);
}

export default function Home() {
  const [activeSection, setActiveSection] = useState<Section>("Inventory");
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [organizationId, setOrganizationId] = useState("");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [connections, setConnections] = useState<Connection[]>([]);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [summary, setSummary] = useState<OperationsSummary | null>(null);
  const [batches, setBatches] = useState<OperationalBatch[]>([]);
  const [issues, setIssues] = useState<OperationalIssue[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [zoneFilter, setZoneFilter] = useState("All zones");
  const [riskZone, setRiskZone] = useState("All zones");
  const [showAddForm, setShowAddForm] = useState(false);
  const [showConnectionForm, setShowConnectionForm] = useState(false);
  const [selectedFinding, setSelectedFinding] = useState<Finding | null>(null);
  const [selectedAsset, setSelectedAsset] = useState<Asset | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const loadRequestId = useRef(0);

  const loadData = useCallback(async (requestedOrganizationId?: string) => {
    const requestId = ++loadRequestId.current;
    setLoading(true);
    setError("");
    try {
      const availableOrganizations = await getOrganizations();
      if (requestId !== loadRequestId.current) return;
      const activeId = requestedOrganizationId || availableOrganizations[0]?.id || "";
      setOrganizations(availableOrganizations);
      setOrganizationId(activeId);
      const [assetRows, connectionRows, findingRows, summaryRow, batchRows, issueRows] = await Promise.all([
        getAssets(activeId || undefined),
        getConnections(activeId || undefined),
        getFindings(activeId || undefined),
        getOperationsSummary(activeId || undefined),
        getOperationalBatches(activeId || undefined),
        getOperationalIssues(activeId || undefined),
      ]);
      if (requestId !== loadRequestId.current) return;
      setAssets(assetRows);
      setConnections(connectionRows);
      setFindings(findingRows);
      setSummary(summaryRow);
      setBatches(batchRows);
      setIssues(issueRows);
    } catch (cause) {
      if (requestId === loadRequestId.current) {
        setError(cause instanceof Error ? cause.message : "Could not load the dashboard.");
      }
    } finally {
      if (requestId === loadRequestId.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const assetById = useMemo(() => new Map(assets.map((asset) => [asset.id, asset])), [assets]);
  const openFindingCount = findings.filter((finding) => finding.status === "open").length;
  const zones = useMemo(() => ["All zones", ...Array.from(new Set(assets.map((asset) => asset.zone))).sort()], [assets]);
  const visibleAssets = assets.filter((asset) => {
    const term = search.trim().toLowerCase();
    return (zoneFilter === "All zones" || asset.zone === zoneFilter)
      && (!term || [asset.name, asset.category, asset.owner, asset.purpose, asset.zone].some((value) => value?.toLowerCase().includes(term)));
  });
  const visibleMapAssets = assets.filter((asset) => riskZone === "All zones" || asset.zone === riskZone);

  const riskGroups = useMemo(() => priorities.map((priority) => ({
    priority,
    items: findings.filter((finding) => finding.status === "open" && finding.priority === priority
      && (riskZone === "All zones" || assetById.get(finding.asset_id ?? "")?.zone === riskZone)),
  })), [assetById, findings, riskZone]);

  const worstPriorityByAsset = useMemo(() => {
    const rank = new Map(priorities.map((priority, index) => [priority, index]));
    const result = new Map<string, string>();
    for (const finding of findings) {
      if (!finding.asset_id || finding.status !== "open") continue;
      const current = result.get(finding.asset_id);
      if (!current || (rank.get(finding.priority) ?? 99) < (rank.get(current as Finding["priority"]) ?? 99)) {
        result.set(finding.asset_id, finding.priority);
      }
    }
    return result;
  }, [findings]);

  const mapNodes: AssetFlowNode[] = visibleMapAssets.map((asset, index) => ({
    id: asset.id,
    type: "assetCard",
    position: { x: (index % 4) * 250, y: Math.floor(index / 4) * 140 },
    data: {
      label: asset.name,
      zone: asset.zone,
      severity: (worstPriorityByAsset.get(asset.id) ?? "Good to know").toLowerCase().replaceAll(" ", "-"),
      onSelect: () => setSelectedAsset(asset),
    },
  }));
  const visibleMapIds = new Set(visibleMapAssets.map((asset) => asset.id));
  const mapEdges: Edge[] = connections
    .filter((connection) => visibleMapIds.has(connection.source_asset_id) && visibleMapIds.has(connection.target_asset_id))
    .map((connection) => ({
      id: connection.id,
      source: connection.source_asset_id,
      target: connection.target_asset_id,
      label: connection.relationship_type.replaceAll("_", " "),
      animated: connection.remote_access,
      style: { stroke: connection.remote_access ? "#d27a34" : "#97a7b3", strokeWidth: 1.5 },
    }));

  async function submitAsset(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    const form = new FormData(event.currentTarget);
    const name = String(form.get("name") ?? "").trim();
    const slug = String(form.get("slug") ?? "").trim()
      || name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "")
      || `resource-${crypto.randomUUID()}`;
    const logoUrl = String(form.get("logo_url") ?? "").trim();
    const payload: AssetCreate = {
      organization_id: organizationId,
      slug,
      name,
      category: String(form.get("category") ?? "Other").trim() || "Other",
      brand_slug: String(form.get("brand_slug") ?? "").trim() || null,
      logo_url: logoUrl || null,
      purpose: String(form.get("purpose") ?? "").trim(),
      owner: String(form.get("owner") ?? "").trim() || null,
      business_consequence: String(form.get("business_consequence") ?? "").trim(),
      zone: String(form.get("zone") ?? "").trim(),
      criticality: Number(form.get("criticality")),
      internet_exposed: form.get("internet_exposed") === "on",
      remote_vendor_access: form.get("remote_vendor_access") === "on",
    };
    if (!organizationId) {
      setFormError("No organization is available. Seed or create an organization before adding resources.");
      return;
    }
    setSubmitting(true);
    try {
      await createAsset(payload);
      setShowAddForm(false);
      await loadData(organizationId);
    } catch (cause) {
      setFormError(cause instanceof Error ? cause.message : "Could not add this resource.");
    } finally {
      setSubmitting(false);
    }
  }

  async function submitConnection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    const form = new FormData(event.currentTarget);
    const sourceAssetId = String(form.get("source_asset_id") ?? "");
    const targetAssetId = String(form.get("target_asset_id") ?? "");
    if (sourceAssetId === targetAssetId) {
      setFormError("Choose two different resources for this connection.");
      return;
    }
    const optionalBoolean = (name: string): boolean | null => {
      const value = String(form.get(name) ?? "");
      return value === "" ? null : value === "true";
    };
    const payload: ConnectionCreate = {
      source_asset_id: sourceAssetId,
      target_asset_id: targetAssetId,
      relationship_type: String(form.get("relationship_type") ?? "").trim(),
      remote_access: form.get("remote_access") === "on",
      always_on: form.get("always_on") === "on",
      approved: optionalBoolean("approved"),
      mfa_enabled: optionalBoolean("mfa_enabled"),
      encrypted: optionalBoolean("encrypted"),
      notes: String(form.get("notes") ?? "").trim(),
    };
    setSubmitting(true);
    try {
      await createConnection(payload);
      setShowConnectionForm(false);
      await loadData(organizationId);
    } catch (cause) {
      setFormError(cause instanceof Error ? cause.message : "Could not add this connection.");
    } finally {
      setSubmitting(false);
    }
  }

  const titleCopy: Record<Section, { eyebrow: string; title: string; description: string }> = {
    Inventory: { eyebrow: "Business technology", title: "Resource inventory", description: "Know what keeps work moving, who owns it, and what an interruption could mean." },
    "Risk findings": { eyebrow: "Deterministic assessment", title: "Prioritized risk findings", description: "Practical actions ranked from the business facts and declared setup." },
    "Topology map": { eyebrow: "Declared dependencies", title: "How resources connect", description: "Explore declared integrations and support links. This is not live network discovery." },
    Operations: { eyebrow: "Business continuity", title: "Operations & financial impact", description: "Review workflow batches, logged issues, and estimated costs grouped by currency." },
  };
  const activeTitle = titleCopy[activeSection];
  const selectedAssetFindings = selectedAsset
    ? findings.filter((finding) => finding.asset_id === selectedAsset.id && finding.status === "open")
    : [];
  const selectedFindingAsset = selectedFinding?.asset_id ? assetById.get(selectedFinding.asset_id) : undefined;

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <a className="brand-lockup" href="#" onClick={(event) => event.preventDefault()}>
          <span className="brand-symbol">A</span>
          <span><strong>agriguard</strong><small>RISK PLANNER</small></span>
        </a>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="primary-nav" aria-label="Main navigation">
          {sections.map((section, index) => (
            <button
              className={`nav-item ${activeSection === section ? "selected" : ""}`}
              key={section}
              onClick={() => setActiveSection(section)}
              type="button"
            >
              <span className="nav-index">0{index + 1}</span>{section}
              {section === "Risk findings" && openFindingCount > 0 && <span className="nav-count">{openFindingCount}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-note">
          <span className="status-dot" />
          <div><strong>Planning aid</strong><p>Not a live scanner or control system.</p></div>
        </div>
        <div className="sidebar-footer">AGRI · BUSINESS RESILIENCE</div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="breadcrumb">Workspace <span>/</span> <b>{activeSection}</b></div>
          <div className="topbar-actions">
            {organizations.length > 1 && (
              <select aria-label="Organization" className="organization-picker" value={organizationId} onChange={(event) => void loadData(event.target.value)}>
                {organizations.map((organization) => <option value={organization.id} key={organization.id}>{organization.name}</option>)}
              </select>
            )}
            <span className="environment-tag"><span className="status-dot" /> LOCAL DEMO</span>
            <span className="avatar">AG</span>
          </div>
        </header>
        <div className="page-content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">{activeTitle.eyebrow}</div>
              <h1>{activeTitle.title}</h1>
              <p>{activeTitle.description}</p>
            </div>
            {activeSection === "Inventory" && (
              <button className="button button-dark" type="button" onClick={() => { setFormError(""); setShowAddForm(true); }}>
                <span aria-hidden="true">+</span> Add resource
              </button>
            )}
            {activeSection === "Risk findings" && (
              <button className="button button-light" type="button" onClick={() => void loadData(organizationId)}>Refresh assessment</button>
            )}
            {activeSection === "Topology map" && (
              <button
                className="button button-dark"
                type="button"
                disabled={assets.length < 2}
                title={assets.length < 2 ? "Add at least two resources first." : undefined}
                onClick={() => { setFormError(""); setShowConnectionForm(true); }}
              >
                <span aria-hidden="true">+</span> Add connection
              </button>
            )}
          </div>

          {error && <div className="alert" role="alert"><strong>Could not load dashboard</strong><span>{error}. Check that FastAPI is running and CORS_ORIGINS allows this frontend.</span><button type="button" onClick={() => void loadData(organizationId)}>Retry</button></div>}
          {loading && <div className="loading-state"><span className="spinner" /> Loading workspace data…</div>}

          {!loading && !error && (
            <>
              <section className="metric-strip" aria-label="Workspace summary">
                <div className="metric-cell"><span>RESOURCES</span><strong>{assets.length.toString().padStart(2, "0")}</strong><small>Declared assets</small></div>
                <div className="metric-cell"><span>OPEN FINDINGS</span><strong className={openFindingCount ? "metric-warm" : ""}>{openFindingCount.toString().padStart(2, "0")}</strong><small>Across {assets.length} resources</small></div>
                <div className="metric-cell"><span>CONNECTIONS</span><strong>{connections.length.toString().padStart(2, "0")}</strong><small>Declared dependencies</small></div>
                <div className="metric-cell"><span>OPEN ISSUES</span><strong>{(summary?.open_issue_count ?? 0).toString().padStart(2, "0")}</strong><small>Operational records</small></div>
              </section>

              {activeSection === "Inventory" && (
                <section className="section-panel">
                  <div className="toolbar">
                    <div className="search-wrap"><span aria-hidden="true">⌕</span><input aria-label="Search resources" placeholder="Search resources..." value={search} onChange={(event) => setSearch(event.target.value)} /></div>
                    <label className="filter-label">ZONE <select value={zoneFilter} onChange={(event) => setZoneFilter(event.target.value)}>{zones.map((zone) => <option key={zone}>{zone}</option>)}</select></label>
                    <span className="result-count">{visibleAssets.length} RESOURCES</span>
                  </div>
                  {visibleAssets.length === 0 ? <EmptyState title="No resources match" detail={assets.length ? "Try another search or zone." : "Add a resource to start building your inventory."} /> : (
                    <div className="asset-grid">
                      {visibleAssets.map((asset) => {
                        const risk = worstPriorityByAsset.get(asset.id);
                        return (
                          <article className="asset-card" key={asset.id}>
                            <div className="asset-card-top">
                              <BrandMark asset={asset} />
                              <span className={`criticality-badge criticality-${asset.criticality}`}>IMPORTANCE {asset.criticality}/5</span>
                            </div>
                            <div className="asset-title-row"><h2>{asset.name}</h2><button className="text-icon-button" aria-label={`View ${asset.name}`} onClick={() => setSelectedAsset(asset)} type="button">↗</button></div>
                            <p className="asset-category">{asset.category}</p>
                            <div className="asset-tags"><span className="zone-tag">{asset.zone}</span>{asset.internet_exposed && <span className="exposure-tag">Internet-facing</span>}{asset.remote_vendor_access && <span className="vendor-tag">Vendor access</span>}</div>
                            <div className="asset-meta">
                              <div><span>OWNER</span><strong>{asset.owner || "Unassigned"}</strong></div>
                              <div><span>BUSINESS PURPOSE</span><strong>{asset.purpose || "Not recorded"}</strong></div>
                            </div>
                            <div className="consequence"><span>IF UNAVAILABLE</span><p>{asset.business_consequence || "Business consequence not recorded."}</p></div>
                            <div className="asset-card-bottom">
                              {risk ? <span className={`priority-pill ${risk.toLowerCase().replaceAll(" ", "-")}`}><i />{risk}</span> : <span className="good-state"><i /> No open findings</span>}
                              <span className="small-muted">{findings.filter((finding) => finding.asset_id === asset.id && finding.status === "open").length} findings</span>
                            </div>
                          </article>
                        );
                      })}
                    </div>
                  )}
                  <div className="section-footnote">Assets and relationships are user-declared. No network discovery or live scanning is performed.</div>
                </section>
              )}

              {activeSection === "Risk findings" && (
                <section className="section-panel risk-panel">
                  <div className="risk-toolbar">
                    <p><strong>{openFindingCount} open findings</strong><span> · Grouped by recommended urgency</span></p>
                    <label className="filter-label">RESOURCE ZONE <select value={riskZone} onChange={(event) => setRiskZone(event.target.value)}>{zones.map((zone) => <option key={zone}>{zone}</option>)}</select></label>
                  </div>
                  <div className="risk-groups">
                    {riskGroups.map(({ priority, items }, index) => (
                      <section className="risk-group" key={priority}>
                        <div className="risk-group-heading">
                          <span className={`group-marker marker-${index}`} />
                          <h2>{priority}</h2><span className="group-count">{items.length.toString().padStart(2, "0")}</span>
                          <p>{["Address promptly to reduce immediate business exposure.", "Prioritize these actions in the near term.", "Schedule a practical improvement.", "Confirm the current setup and assign an owner.", "Useful context; no immediate action is indicated."][index]}</p>
                        </div>
                        {items.length > 0 && <div className="finding-list">
                          {items.map((finding) => {
                            const asset = finding.asset_id ? assetById.get(finding.asset_id) : undefined;
                            return (
                              <button className="finding-card" type="button" key={finding.id} onClick={() => setSelectedFinding(finding)}>
                                <span className={`finding-score score-${index}`}>{finding.score}<small>/100</small></span>
                                <span className="finding-copy"><strong>{finding.title}</strong><span>{finding.rationale}</span><small>{asset?.name ?? "Organization-wide"}{asset ? ` · ${asset.zone}` : ""}</small></span>
                                <span className="finding-arrow" aria-hidden="true">↗</span>
                              </button>
                            );
                          })}
                        </div>}
                        {items.length === 0 && <p className="empty-group">Nothing in this priority group.</p>}
                      </section>
                    ))}
                  </div>
                  <div className="section-footnote">Priorities come from deterministic planning rules. Framework references are intentionally not shown on findings.</div>
                </section>
              )}

              {activeSection === "Topology map" && (
                <section className="section-panel topology-panel">
                  <div className="map-toolbar">
                    <div><strong>{visibleMapAssets.length} resources</strong><span> · {mapEdges.length} declared connections</span></div>
                    <label className="filter-label">ZONE <select value={riskZone} onChange={(event) => setRiskZone(event.target.value)}>{zones.map((zone) => <option key={zone}>{zone}</option>)}</select></label>
                  </div>
                  <div className="map-legend"><span><i className="legend-dot urgent" /> Act now / Next up</span><span><i className="legend-dot medium" /> Plan a fix</span><span><i className="legend-dot calm" /> Other / no open finding</span><span><i className="legend-line" /> Declared connection</span></div>
                  <div className="flow-canvas">
                    {visibleMapAssets.length === 0 ? <EmptyState title="No resources to map" detail="Add assets and declared connections to explore this topology." /> : (
                      <ReactFlow nodes={mapNodes} edges={mapEdges} nodeTypes={nodeTypes} fitView fitViewOptions={{ padding: 0.18 }} minZoom={0.25} maxZoom={1.5}>
                        <Background color="#e7e9e5" gap={22} />
                        <Controls />
                        <MiniMap nodeColor={(node) => node.data.severity === "act-now" || node.data.severity === "next-up" ? "#d27a61" : "#9eac9d"} />
                      </ReactFlow>
                    )}
                  </div>
                  <div className="section-footnote">Nodes are business resources; edges are declared dependencies, not observed traffic. Select a node for details.</div>
                </section>
              )}

              {activeSection === "Operations" && (
                <section className="operations-layout">
                  <div className="operations-main">
                    <div className="panel-heading"><div><div className="eyebrow">Cost overview</div><h2>Estimated financial impact</h2></div><span className="estimate-label">USER-ENTERED ESTIMATES</span></div>
                    {summary?.by_currency.length ? <div className="impact-grid">
                      {summary.by_currency.map((impact) => (
                        <article className="impact-card" key={impact.currency_code}>
                          <div className="impact-card-head"><span>{impact.currency_code}</span><small>{impact.issue_count} logged issues</small></div>
                          <div className="impact-total">{money(impact.estimated_total_impact_amount, impact.currency_code)}</div>
                          <p>estimated total impact</p>
                          <dl>
                            <div><dt>Gross loss</dt><dd>{money(impact.gross_loss_amount, impact.currency_code)}</dd></div>
                            <div><dt>Recovered / salvage</dt><dd className="recovered-value">− {money(impact.recovered_value_amount, impact.currency_code)}</dd></div>
                            <div><dt>Extra costs</dt><dd>{money(impact.extra_costs_amount, impact.currency_code)}</dd></div>
                          </dl>
                        </article>
                      ))}
                    </div> : <EmptyState title="No impact records yet" detail="Logged operational issues will appear here, with totals kept separate by currency." />}
                    <div className="panel-heading subsection-heading"><div><div className="eyebrow">Business workflows</div><h2>Active batches</h2></div><span className="inline-count">{batches.length}</span></div>
                    <div className="batch-list">
                      {batches.length ? batches.map((batch) => (
                        <article className="batch-row" key={batch.id}>
                          <span className={`batch-status ${batch.status}`}>{batch.status.replaceAll("_", " ")}</span>
                          <div className="batch-details"><strong>{batch.name}</strong><span>{batch.reference} · {batch.business_unit || "Business workflow"}</span><small>{batch.description || batch.workflow_stage}</small></div>
                          <div className="batch-value"><span>{batch.workflow_stage}</span><strong>{money(batch.estimated_value, batch.currency_code)}</strong></div>
                        </article>
                      )) : <p className="empty-inline">No workflow batches recorded.</p>}
                    </div>
                  </div>
                  <aside className="operations-aside">
                    <div className="aside-heading"><div className="eyebrow">Operations log</div><h2>Reported issues <span>{issues.length}</span></h2></div>
                    <div className="issue-list">
                      {issues.length ? issues.map((issue) => {
                        const asset = issue.asset_id ? assetById.get(issue.asset_id) : undefined;
                        return <article className="issue-item" key={issue.id}>
                          <div className="issue-title"><span className={`issue-state ${issue.status}`}>{issue.status}</span><time>{issue.occurred_at ? new Date(issue.occurred_at).toLocaleDateString() : "Date not recorded"}</time></div>
                          <h3>{issue.title}</h3>
                          <p>{issue.description || issue.issue_type}</p>
                          <div className="issue-link">{asset ? <><span>LINKED RESOURCE</span><strong>{asset.name}</strong></> : <span>No linked resource</span>}</div>
                          <div className="issue-costs"><span>Loss {money(issue.direct_loss_amount, issue.currency_code)}</span><span>Extra {money(issue.extra_costs_amount, issue.currency_code)}</span></div>
                        </article>;
                      }) : <p className="empty-inline">No operational issues logged.</p>}
                    </div>
                    <div className="aside-note">Loss, recovery, and extra-cost amounts are illustrative user-entered records, not accounting data.</div>
                  </aside>
                </section>
              )}
            </>
          )}
          <footer className="page-footer"><span>AgriGuard · Business resilience planning</span><span>NOT A LIVE SCANNER · LOCAL DEMO</span></footer>
        </div>
      </div>

      {showAddForm && <Dialog title="Add a business resource" onClose={() => setShowAddForm(false)}>
        <form className="resource-form" onSubmit={submitAsset}>
          <p className="form-intro">Describe the technology or service and the work that depends on it. Risk findings update when you save.</p>
          {formError && <p className="form-error" role="alert">{formError}</p>}
          <div className="form-grid">
            <label>Resource name<input required name="name" maxLength={180} placeholder="e.g. Customer portal" /></label>
            <label>Category<input name="category" maxLength={100} placeholder="e.g. Cloud application" /></label>
            <label>Owner<input name="owner" maxLength={160} placeholder="Person or team" /></label>
            <label>Business zone<input required name="zone" maxLength={80} placeholder="e.g. Cloud & SaaS" /></label>
            <label>Brand slug <span className="label-hint">Simple Icons name, optional</span><input name="brand_slug" maxLength={100} placeholder="e.g. microsoft" /></label>
            <label>Custom logo URL <span className="label-hint">HTTPS only</span><input name="logo_url" type="url" pattern="https://.*" placeholder="https://example.com/logo.svg" /></label>
            <label className="full-field">Purpose<textarea name="purpose" maxLength={3000} rows={2} placeholder="What work does this resource support?" /></label>
            <label className="full-field">Business consequence<textarea name="business_consequence" maxLength={3000} rows={2} placeholder="What happens if this is unavailable or altered?" /></label>
            <label>Business criticality<select name="criticality" defaultValue="3">{[1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value} / 5{value === 5 ? " · Essential" : value === 1 ? " · Low" : ""}</option>)}</select></label>
            <div className="checkbox-field"><label><input name="internet_exposed" type="checkbox" /> Reachable from the internet</label><label><input name="remote_vendor_access" type="checkbox" /> Vendor remote access</label></div>
          </div>
          <div className="form-actions"><button className="button button-light" type="button" onClick={() => setShowAddForm(false)}>Cancel</button><button className="button button-dark" type="submit" disabled={submitting}>{submitting ? "Saving…" : "Save resource"}</button></div>
        </form>
      </Dialog>}

      {showConnectionForm && <Dialog title="Add a declared connection" onClose={() => setShowConnectionForm(false)}>
        <form className="resource-form" onSubmit={submitConnection}>
          <p className="form-intro">Describe how two resources depend on or connect to each other. Findings update when you save.</p>
          {formError && <p className="form-error" role="alert">{formError}</p>}
          <div className="form-grid">
            <label>Source resource<select required name="source_asset_id" defaultValue=""><option value="" disabled>Select a resource</option>{assets.map((asset) => <option value={asset.id} key={asset.id}>{asset.name}</option>)}</select></label>
            <label>Target resource<select required name="target_asset_id" defaultValue=""><option value="" disabled>Select a resource</option>{assets.map((asset) => <option value={asset.id} key={asset.id}>{asset.name}</option>)}</select></label>
            <label>Relationship type<input required name="relationship_type" maxLength={80} defaultValue="depends_on" placeholder="e.g. application_data" /></label>
            <div className="checkbox-field">
              <label><input name="remote_access" type="checkbox" /> Allows remote access</label>
              <label><input name="always_on" type="checkbox" /> Connection is always on</label>
            </div>
            <label>Approved<select name="approved" defaultValue=""><option value="">Not recorded</option><option value="true">Yes</option><option value="false">No</option></select></label>
            <label>Multi-factor authentication<select name="mfa_enabled" defaultValue=""><option value="">Not recorded</option><option value="true">Yes</option><option value="false">No</option></select></label>
            <label>Encrypted<select name="encrypted" defaultValue=""><option value="">Not recorded</option><option value="true">Yes</option><option value="false">No</option></select></label>
            <label className="full-field">Notes<textarea name="notes" maxLength={3000} rows={2} placeholder="Optional context about this connection" /></label>
          </div>
          <div className="form-actions"><button className="button button-light" type="button" onClick={() => setShowConnectionForm(false)}>Cancel</button><button className="button button-dark" type="submit" disabled={submitting}>{submitting ? "Saving…" : "Save connection"}</button></div>
        </form>
      </Dialog>}

      {selectedFinding && <Dialog title="Finding details" onClose={() => setSelectedFinding(null)}>
        <div className="finding-detail">
          <span className={`priority-pill ${selectedFinding.priority.toLowerCase().replaceAll(" ", "-")}`}><i />{selectedFinding.priority}</span>
          <h3>{selectedFinding.title}</h3>
          <div className="detail-score"><span>PRIORITY SCORE</span><strong>{selectedFinding.score}<small>/100</small></strong></div>
          {selectedFindingAsset && <div className="detail-context"><span>RELATED RESOURCE</span><strong>{selectedFindingAsset.name}</strong><p>{selectedFindingAsset.category} · {selectedFindingAsset.zone} · Criticality {selectedFindingAsset.criticality}/5</p><p><b>Owner:</b> {selectedFindingAsset.owner || "Not assigned"}</p><p><b>Business consequence:</b> {selectedFindingAsset.business_consequence || "Not recorded."}</p></div>}
          <div className="detail-block"><span>WHY THIS MATTERS</span><p>{selectedFinding.rationale}</p></div>
          <div className="detail-block recommendation"><span>RECOMMENDED NEXT STEP</span><p>{selectedFinding.recommendation}</p></div>
          <div className="learn-panel"><div className="eyebrow">LEARN & IMPROVE · COMING NEXT</div><h4>Build confidence in this recommendation</h4><p>Step 4 will add grounded learning resources and tailored guidance here. For now, validate steps against your product setup and business process.</p></div>
        </div>
      </Dialog>}

      {selectedAsset && <Dialog title="Resource details" onClose={() => setSelectedAsset(null)}>
        <div className="selected-asset-detail"><div className="selected-asset-heading"><BrandMark asset={selectedAsset} /><div><h3>{selectedAsset.name}</h3><span>{selectedAsset.category} · {selectedAsset.zone}</span></div></div>
          <p>{selectedAsset.purpose || "Purpose not recorded."}</p><div className="detail-context"><span>BUSINESS CONSEQUENCE</span><p>{selectedAsset.business_consequence || "Not recorded."}</p><p><b>Owner:</b> {selectedAsset.owner || "Not assigned"} · <b>Criticality:</b> {selectedAsset.criticality}/5</p></div>
          <div className="detail-block"><span>OPEN FINDINGS · {selectedAssetFindings.length}</span>{selectedAssetFindings.length ? selectedAssetFindings.map((finding) => <button className="related-finding" key={finding.id} type="button" onClick={() => { setSelectedAsset(null); setSelectedFinding(finding); }}>{finding.priority} · {finding.title}</button>) : <p>No open findings for this resource.</p>}</div>
        </div>
      </Dialog>}
    </main>
  );
}

function EmptyState({ title, detail }: { title: string; detail: string }) {
  return <div className="empty-state"><span className="empty-icon">—</span><strong>{title}</strong><p>{detail}</p></div>;
}
