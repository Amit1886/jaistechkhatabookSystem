import React, { useState, useEffect, useCallback, useRef } from "react";
import { crmApi } from "../../services/enterpriseApi";

const LEAD_STATUSES = ["new","hot","warm","qualified","won","lost"];
const STATUS_COLOR = { new:"#3b82f6",hot:"#ef4444",warm:"#f59e0b",qualified:"#8b5cf6",won:"#10b981",lost:"#6b7280" };
const SOURCES = ["manual","facebook","google","instagram","whatsapp","web_form","referral","other"];

function Badge({ val }) {
  const c = STATUS_COLOR[val] || "#6b7280";
  return <span style={{ background:c+"22",color:c,borderRadius:20,padding:"2px 10px",fontSize:11,fontWeight:700,textTransform:"uppercase",letterSpacing:".04em" }}>{val}</span>;
}

export default function CRMLeadsPage() {
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [selected, setSelected] = useState(null);
  const [editMode, setEditMode] = useState(false);
  const [saving, setSaving] = useState(false);
  const timer = useRef(null);

  const fetchLeads = useCallback(async (q, status, source) => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ ordering: "-created_at" });
      if (q) params.set("q", q);
      if (status) params.set("status", status);
      if (source) params.set("source", source);
      const data = await crmApi.leads(params.toString());
      setLeads(data?.results || data || []);
    } catch (err) {
      setError("Failed to load leads: " + (err.message || ""));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => fetchLeads(search, statusFilter, sourceFilter), 350);
    return () => clearTimeout(timer.current);
  }, [search, statusFilter, sourceFilter, fetchLeads]);

  const handleStatusChange = async (lead, newStatus) => {
    try {
      await crmApi.updateLead(lead.id, { status: newStatus });
      setLeads((prev) => prev.map((l) => l.id === lead.id ? { ...l, status: newStatus } : l));
      if (selected?.id === lead.id) setSelected((prev) => ({ ...prev, status: newStatus }));
    } catch (err) {
      alert("Failed to update status: " + err.message);
    }
  };

  const handleArchive = async (lead) => {
    if (!confirm(`Archive lead "${lead.name}"?`)) return;
    try {
      await crmApi.archiveLead(lead.id);
      setLeads((prev) => prev.filter((l) => l.id !== lead.id));
      if (selected?.id === lead.id) setSelected(null);
    } catch (err) {
      alert("Failed to archive: " + err.message);
    }
  };

  const handleSaveEdit = async () => {
    if (!selected) return;
    setSaving(true);
    try {
      const updated = await crmApi.updateLead(selected.id, {
        name: selected.name,
        mobile: selected.mobile,
        email: selected.email,
        status: selected.status,
        priority: selected.priority,
        score: selected.score,
      });
      setLeads((prev) => prev.map((l) => l.id === selected.id ? { ...l, ...updated } : l));
      setEditMode(false);
    } catch (err) {
      alert("Failed to save: " + err.message);
    } finally {
      setSaving(false);
    }
  };

  const [createOpen, setCreateOpen] = useState(false);
  const [newLead, setNewLead] = useState({ name: "", mobile: "", email: "", status: "new", source: "manual", priority: "normal", score: 50 });
  const [converting, setConverting] = useState(false);

  const handleCreateLead = async (e) => {
    e.preventDefault();
    if (!newLead.name) return alert("Lead name is required");
    setSaving(true);
    try {
      const created = await crmApi.createLead(newLead);
      setLeads((prev) => [created, ...prev]);
      setSelected(created);
      setCreateOpen(false);
      setNewLead({ name: "", mobile: "", email: "", status: "new", source: "manual", priority: "normal", score: 50 });
    } catch (err) {
      alert("Failed to create lead: " + err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleConvert = async (lead) => {
    if (!confirm(`Convert lead "${lead.name}" to Customer & CRM Profile?`)) return;
    setConverting(true);
    try {
      await crmApi.convertLead(lead.id);
      alert(`Lead "${lead.name}" converted successfully! Check Customers tab.`);
      fetchLeads(search, statusFilter, sourceFilter);
    } catch (err) {
      alert("Conversion result: " + (err.message || "Done"));
      fetchLeads(search, statusFilter, sourceFilter);
    } finally {
      setConverting(false);
    }
  };

  return (
    <div style={{ display:"flex",gap:0,height:"calc(100vh - 120px)",fontFamily:"Inter,system-ui,sans-serif" }}>
      <style>{`
        .leads-list{flex:1;overflow-y:auto;border-right:1px solid #e8ecf3}
        .lead-item{display:flex;align-items:center;gap:10px;padding:12px 16px;border-bottom:1px solid #f0f2f7;cursor:pointer;transition:background .12s}
        .lead-item:hover,.lead-item.active{background:#f8f7ff}
        .lead-item.active{border-right:3px solid #8b5cf6}
        .lead-detail{width:380px;overflow-y:auto;padding:20px 22px;background:#fafbfc}
        .detail-row{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #f0f2f7;font-size:13px}
        .detail-row:last-child{border-bottom:none}
        .crm-btn{border:none;border-radius:8px;padding:8px 16px;font-weight:600;font-size:13px;cursor:pointer;transition:all .15s}
        .crm-btn-primary{background:#8b5cf6;color:#fff}
        .crm-btn-primary:hover{background:#7c3aed}
        .crm-btn-outline{background:none;border:1.5px solid #8b5cf6;color:#8b5cf6}
        .crm-btn-outline:hover{background:#8b5cf6;color:#fff}
        .crm-btn-danger{background:none;border:1.5px solid #ef4444;color:#ef4444}
        .crm-btn-danger:hover{background:#ef4444;color:#fff}
        .crm-input{width:100%;border:1.5px solid #e0e4ea;border-radius:8px;padding:7px 12px;font-size:13px;outline:none;transition:border-color .18s}
        .crm-input:focus{border-color:#8b5cf6;box-shadow:0 0 0 3px rgba(139,92,246,.12)}
        .crm-select{width:100%;border:1.5px solid #e0e4ea;border-radius:8px;padding:7px 12px;font-size:13px;outline:none;background:#fff;cursor:pointer}
        .crm-select:focus{border-color:#8b5cf6}
        .modal-overlay{position:fixed;top:0;left:0;right:0;bottom:0;background:rgba(0,0,0,0.45);z-index:9999;display:flex;align-items:center;justify-content:center}
        .modal-card{background:#fff;border-radius:14px;padding:24px;width:420px;max-width:92%;box-shadow:0 20px 40px rgba(0,0,0,0.18)}
      `}</style>

      {createOpen && (
        <div className="modal-overlay" onClick={() => setCreateOpen(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <h3 style={{ margin:"0 0 16px",fontSize:18,fontWeight:800 }}>➕ Add New Lead</h3>
            <form onSubmit={handleCreateLead} style={{ display:"flex",flexDirection:"column",gap:12 }}>
              <div>
                <label style={{ fontSize:11,fontWeight:600,color:"#6b7280",display:"block",marginBottom:4 }}>Full Name *</label>
                <input required className="crm-input" placeholder="e.g. Amit Kumar" value={newLead.name} onChange={(e) => setNewLead({ ...newLead, name: e.target.value })} />
              </div>
              <div style={{ display:"flex",gap:10 }}>
                <div style={{ flex:1 }}>
                  <label style={{ fontSize:11,fontWeight:600,color:"#6b7280",display:"block",marginBottom:4 }}>Mobile</label>
                  <input className="crm-input" placeholder="9876543210" value={newLead.mobile} onChange={(e) => setNewLead({ ...newLead, mobile: e.target.value })} />
                </div>
                <div style={{ flex:1 }}>
                  <label style={{ fontSize:11,fontWeight:600,color:"#6b7280",display:"block",marginBottom:4 }}>Email</label>
                  <input type="email" className="crm-input" placeholder="lead@example.com" value={newLead.email} onChange={(e) => setNewLead({ ...newLead, email: e.target.value })} />
                </div>
              </div>
              <div style={{ display:"flex",gap:10 }}>
                <div style={{ flex:1 }}>
                  <label style={{ fontSize:11,fontWeight:600,color:"#6b7280",display:"block",marginBottom:4 }}>Source</label>
                  <select className="crm-select" value={newLead.source} onChange={(e) => setNewLead({ ...newLead, source: e.target.value })}>
                    {SOURCES.map((s) => <option key={s} value={s}>{s}</option>)}
                  </select>
                </div>
                <div style={{ flex:1 }}>
                  <label style={{ fontSize:11,fontWeight:600,color:"#6b7280",display:"block",marginBottom:4 }}>Status</label>
                  <select className="crm-select" value={newLead.status} onChange={(e) => setNewLead({ ...newLead, status: e.target.value })}>
                    {LEAD_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                  </select>
                </div>
              </div>
              <div style={{ display:"flex",justifyContent:"flex-end",gap:8,marginTop:12 }}>
                <button type="button" className="crm-btn crm-btn-outline" onClick={() => setCreateOpen(false)}>Cancel</button>
                <button type="submit" className="crm-btn crm-btn-primary" disabled={saving}>{saving ? "Saving…" : "Save Lead"}</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Left: lead list */}
      <div className="leads-list">
        {/* Filters & Header */}
        <div style={{ padding:"14px 16px",borderBottom:"2px solid #e8ecf3",background:"#fff",position:"sticky",top:0,zIndex:10 }}>
          <div style={{ display:"flex",justifyContent:"space-between",alignItems:"center",marginBottom:10 }}>
            <span style={{ fontSize:14,fontWeight:800,color:"#1e1b3d" }}>🎯 Leads Directory</span>
            <button className="crm-btn crm-btn-primary" style={{ padding:"6px 14px",fontSize:12 }} onClick={() => setCreateOpen(true)}>
              + Add Lead
            </button>
          </div>
          <div style={{ display:"flex",gap:8,flexWrap:"wrap" }}>
            <input className="crm-input" style={{ flex:1,minWidth:140 }} placeholder="Search name, mobile, email…" value={search} onChange={(e) => setSearch(e.target.value)} />
            <select className="crm-select" style={{ width:120 }} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Status</option>
              {LEAD_STATUSES.map((s) => <option key={s} value={s}>{s.charAt(0).toUpperCase()+s.slice(1)}</option>)}
            </select>
            <select className="crm-select" style={{ width:120 }} value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value)}>
              <option value="">All Sources</option>
              {SOURCES.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div style={{ marginTop:8,fontSize:12,color:"#6b7280" }}>
            {loading ? "Loading…" : `${leads.length} lead${leads.length !== 1 ? "s" : ""} found`}
          </div>
        </div>

        {error && <div style={{ padding:12,background:"#fef2f2",color:"#dc2626",fontSize:13 }}>{error}</div>}

        {leads.map((lead) => {
          const c = STATUS_COLOR[lead.status] || "#6b7280";
          const initials = (lead.name || "?").split(" ").map((w) => w[0]).join("").slice(0, 2).toUpperCase();
          return (
            <div key={lead.id} className={`lead-item${selected?.id === lead.id ? " active" : ""}`} onClick={() => { setSelected(lead); setEditMode(false); }}>
              <div style={{ width:36,height:36,borderRadius:"50%",background:c+"22",color:c,display:"flex",alignItems:"center",justifyContent:"center",fontWeight:700,fontSize:14,flexShrink:0 }}>{initials}</div>
              <div style={{ flex:1,minWidth:0 }}>
                <div style={{ fontWeight:600,fontSize:13,whiteSpace:"nowrap",overflow:"hidden",textOverflow:"ellipsis" }}>{lead.name || "—"}</div>
                <div style={{ fontSize:11,color:"#9ca3af" }}>{lead.mobile || lead.email || "—"}</div>
              </div>
              <div style={{ display:"flex",flexDirection:"column",alignItems:"flex-end",gap:3 }}>
                <Badge val={lead.status} />
                <span style={{ fontSize:11,color:"#8b5cf6",fontWeight:700 }}>{lead.score || 0}/100</span>
              </div>
            </div>
          );
        })}
        {!loading && !leads.length && <div style={{ textAlign:"center",padding:40,color:"#9ca3af" }}>No leads found.</div>}
      </div>

      {/* Right: lead detail */}
      {selected ? (
        <div className="lead-detail">
          <div style={{ display:"flex",justifyContent:"space-between",alignItems:"center",marginBottom:16 }}>
            <h3 style={{ margin:0,fontSize:17,fontWeight:800,color:"#1e1b3d" }}>{selected.name || "Lead Detail"}</h3>
            <div style={{ display:"flex",gap:8 }}>
              <button className="crm-btn crm-btn-outline" style={{ padding:"6px 12px",fontSize:12 }} onClick={() => setEditMode(!editMode)}>
                {editMode ? "Cancel" : "✏️ Edit"}
              </button>
              <button className="crm-btn crm-btn-danger" style={{ padding:"6px 12px",fontSize:12 }} onClick={() => handleArchive(selected)}>🗑 Archive</button>
            </div>
          </div>

          {editMode ? (
            <div style={{ display:"flex",flexDirection:"column",gap:12 }}>
              {[
                { label:"Name", key:"name" }, { label:"Mobile", key:"mobile" }, { label:"Email", key:"email" },
              ].map(({ label, key }) => (
                <div key={key}>
                  <label style={{ fontSize:11,color:"#6b7280",fontWeight:600,marginBottom:4,display:"block" }}>{label}</label>
                  <input className="crm-input" value={selected[key] || ""} onChange={(e) => setSelected((prev) => ({ ...prev, [key]: e.target.value }))} />
                </div>
              ))}
              <div>
                <label style={{ fontSize:11,color:"#6b7280",fontWeight:600,marginBottom:4,display:"block" }}>Status</label>
                <select className="crm-select" value={selected.status || ""} onChange={(e) => setSelected((prev) => ({ ...prev, status: e.target.value }))}>
                  {LEAD_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
              <div>
                <label style={{ fontSize:11,color:"#6b7280",fontWeight:600,marginBottom:4,display:"block" }}>Score (0-100)</label>
                <input className="crm-input" type="number" min="0" max="100" value={selected.score || 0} onChange={(e) => setSelected((prev) => ({ ...prev, score: e.target.value }))} />
              </div>
              <button className="crm-btn crm-btn-primary" onClick={handleSaveEdit} disabled={saving}>
                {saving ? "Saving…" : "💾 Save Changes"}
              </button>
            </div>
          ) : (
            <>
              <div style={{ marginBottom:16 }}>
                <Badge val={selected.status} />
                <span style={{ marginLeft:8,fontSize:12,color:"#8b5cf6",fontWeight:700 }}>Score: {selected.score || 0}/100</span>
              </div>
              {[
                ["Mobile", selected.mobile],
                ["Email", selected.email],
                ["Source", selected.source],
                ["Campaign", selected.campaign_name || selected.campaign],
                ["Priority", selected.priority],
                ["City", selected.city],
                ["State", selected.state],
                ["Company", selected.company_name],
                ["Assigned to", selected.assigned_to_name || selected.assigned_to],
                ["Created", selected.created_at ? new Date(selected.created_at).toLocaleString("en-IN") : "—"],
              ].map(([label, val]) => val ? (
                <div key={label} className="detail-row">
                  <span style={{ color:"#6b7280" }}>{label}</span>
                  <strong>{val}</strong>
                </div>
              ) : null)}

              {/* Quick status change */}
              <div style={{ marginTop:16 }}>
                <div style={{ fontSize:12,color:"#6b7280",fontWeight:600,marginBottom:8 }}>Quick status update:</div>
                <div style={{ display:"flex",flexWrap:"wrap",gap:6 }}>
                  {LEAD_STATUSES.filter((s) => s !== selected.status).map((s) => {
                    const c = STATUS_COLOR[s];
                    return (
                      <button key={s} onClick={() => handleStatusChange(selected, s)}
                        style={{ background:c+"22",color:c,border:"1px solid "+c+"44",borderRadius:16,padding:"4px 12px",fontSize:12,fontWeight:600,cursor:"pointer" }}>
                        → {s.charAt(0).toUpperCase()+s.slice(1)}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Action Buttons: Convert & 360 */}
              <div style={{ marginTop:20,display:"flex",flexDirection:"column",gap:8,paddingTop:14,borderTop:"1px solid #e8ecf3" }}>
                <button
                  className="crm-btn crm-btn-primary"
                  style={{ width:"100%",background:"#10b981",display:"flex",alignItems:"center",justifyContent:"center",gap:6 }}
                  onClick={() => handleConvert(selected)}
                  disabled={converting}
                >
                  {converting ? "Converting…" : "⭐ Convert to Customer"}
                </button>
              </div>
            </>
          )}
        </div>
      ) : (
        <div style={{ width:360,display:"flex",alignItems:"center",justifyContent:"center",color:"#9ca3af",fontSize:14,flexDirection:"column",gap:8,background:"#fafbfc" }}>
          <div style={{ fontSize:36 }}>🎯</div>
          <div style={{ fontWeight:600 }}>Select a lead to view details</div>
          <div style={{ fontSize:12 }}>Click any lead from the list</div>
        </div>
      )}
    </div>
  );
}
