import React, { useState, useEffect, useCallback } from "react";
import { crmApi } from "../../services/enterpriseApi";

const money = (v) => `Rs ${Number(v || 0).toLocaleString("en-IN")}`;

function StageColumn({ stage, deals, onMove }) {
  const total = deals.reduce((s, d) => s + Number(d.value || 0), 0);
  return (
    <div style={{ minWidth:240,background:"#f8f9fc",borderRadius:12,border:"1px solid #e8ecf3",overflow:"hidden" }}>
      <div style={{ padding:"12px 14px",borderBottom:"2px solid "+stage.color,display:"flex",justifyContent:"space-between",alignItems:"center" }}>
        <div>
          <span style={{ display:"inline-block",width:10,height:10,borderRadius:"50%",background:stage.color,marginRight:6 }} />
          <strong style={{ fontSize:13 }}>{stage.name}</strong>
        </div>
        <div style={{ textAlign:"right" }}>
          <div style={{ fontSize:11,color:"#6b7280" }}>{deals.length} deals</div>
          <div style={{ fontSize:12,fontWeight:700,color:stage.color }}>{money(total)}</div>
        </div>
      </div>
      <div style={{ padding:10,display:"flex",flexDirection:"column",gap:8,minHeight:200 }}>
        {deals.map((deal) => (
          <div key={deal.id} style={{ background:"#fff",borderRadius:10,padding:"12px 14px",borderLeft:"4px solid "+stage.color,boxShadow:"0 1px 4px rgba(0,0,0,.06)",transition:"box-shadow .15s" }}>
            <div style={{ fontSize:13,fontWeight:700,marginBottom:4 }}>{deal.title}</div>
            <div style={{ fontSize:12,color:"#6b7280",marginBottom:6 }}>{deal.customer_name || "—"}</div>
            <div style={{ display:"flex",justifyContent:"space-between",alignItems:"center" }}>
              <span style={{ fontSize:14,fontWeight:800,color:"#059669" }}>{money(deal.value)}</span>
              {deal.expected_close_date && <span style={{ fontSize:11,color:"#9ca3af" }}>{new Date(deal.expected_close_date).toLocaleDateString("en-IN")}</span>}
            </div>
            {deal.is_won && <div style={{ marginTop:6,fontSize:11,fontWeight:700,color:"#10b981",background:"#d1fae5",borderRadius:8,padding:"2px 8px",display:"inline-block" }}>✅ WON</div>}
            {deal.is_lost && <div style={{ marginTop:6,fontSize:11,fontWeight:700,color:"#ef4444",background:"#fee2e2",borderRadius:8,padding:"2px 8px",display:"inline-block" }}>❌ LOST</div>}
          </div>
        ))}
        {!deals.length && <div style={{ textAlign:"center",padding:20,color:"#c4c9d4",fontSize:12 }}>No deals in this stage</div>}
      </div>
    </div>
  );
}

export default function CRMDealsPage() {
  const [deals, setDeals] = useState([]);
  const [stages, setStages] = useState([]);
  const [pipelines, setPipelines] = useState([]);
  const [activePipeline, setActivePipeline] = useState(null);
  const [view, setView] = useState("kanban");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [pipeData, stageData, dealData] = await Promise.allSettled([
        crmApi.pipelines(),
        crmApi.pipelineStages(),
        crmApi.deals("ordering=-created_at"),
      ]);
      const pipes = pipeData.status === "fulfilled" ? (pipeData.value?.results || pipeData.value || []) : [];
      const stgs = stageData.status === "fulfilled" ? (stageData.value?.results || stageData.value || []) : [];
      const dealsArr = dealData.status === "fulfilled" ? (dealData.value?.results || dealData.value || []) : [];
      setPipelines(pipes);
      setStages(stgs);
      setDeals(dealsArr);
      if (pipes.length && !activePipeline) setActivePipeline(pipes[0].id);
    } catch (err) {
      setError("Failed to load: " + (err.message || ""));
    } finally {
      setLoading(false);
    }
  }, [activePipeline]);

  useEffect(() => { loadAll(); }, []);

  const filteredStages = activePipeline ? stages.filter((s) => s.pipeline === activePipeline) : stages;
  const filteredDeals = activePipeline ? deals.filter((d) => d.pipeline === activePipeline) : deals;
  const totalValue = filteredDeals.reduce((s, d) => s + Number(d.value || 0), 0);
  const wonDeals = filteredDeals.filter((d) => d.is_won);
  const openDeals = filteredDeals.filter((d) => !d.is_won && !d.is_lost);

  if (loading) return <div style={{ display:"flex",alignItems:"center",justifyContent:"center",minHeight:300,gap:10,color:"#8b5cf6",fontWeight:600 }}>Loading deals…</div>;

  return (
    <div style={{ fontFamily:"Inter,system-ui,sans-serif" }}>
      <style>{`
        .deals-toolbar{display:flex;gap:10px;align-items:center;padding:16px 0;flexWrap:wrap}
        .deals-view-btn{border:1.5px solid #e0e4ea;background:#fff;borderRadius:8px;padding:7px 14px;fontSize:13px;cursor:pointer;transition:all .15s;fontWeight:500}
        .deals-view-btn.active,.deals-view-btn:hover{border-color:#8b5cf6;background:#8b5cf6;color:#fff}
        .deals-pipe-tab{border:none;background:none;padding:8px 14px;fontSize:13px;cursor:pointer;fontWeight:600;color:#6b7280;borderRadius:8px;transition:all .15s}
        .deals-pipe-tab.active{background:rgba(139,92,246,.1);color:#8b5cf6}
      `}</style>

      {/* Toolbar */}
      <div className="deals-toolbar">
        <div style={{ flex:1 }}>
          <h3 style={{ margin:0,fontSize:18,fontWeight:800,color:"#1e1b3d" }}>💼 Deals & Pipeline</h3>
          <div style={{ fontSize:12,color:"#6b7280",marginTop:2 }}>{filteredDeals.length} deals · {money(totalValue)} total · {wonDeals.length} won</div>
        </div>
        <div style={{ display:"flex",gap:6 }}>
          {["kanban","list"].map((v) => (
            <button key={v} className={`deals-view-btn${view===v?" active":""}`} onClick={() => setView(v)}>
              {v === "kanban" ? "🗂 Kanban" : "📋 List"}
            </button>
          ))}
        </div>
      </div>

      {error && <div style={{ background:"#fef2f2",border:"1px solid #fca5a5",borderRadius:10,padding:"10px 14px",color:"#dc2626",marginBottom:14,fontSize:13 }}>{error}</div>}

      {/* Pipeline tabs */}
      {pipelines.length > 1 && (
        <div style={{ display:"flex",gap:4,marginBottom:16,borderBottom:"2px solid #e8ecf3",paddingBottom:8 }}>
          {pipelines.map((p) => (
            <button key={p.id} className={`deals-pipe-tab${activePipeline===p.id?" active":""}`} onClick={() => setActivePipeline(p.id)}>{p.name}</button>
          ))}
        </div>
      )}

      {/* Summary stat pills */}
      <div style={{ display:"flex",gap:12,marginBottom:18,flexWrap:"wrap" }}>
        {[
          { label:"Open", val:openDeals.length, color:"#3b82f6" },
          { label:"Won", val:wonDeals.length, color:"#10b981" },
          { label:"Lost", val:filteredDeals.filter((d) => d.is_lost).length, color:"#6b7280" },
          { label:"Pipeline Value", val:money(openDeals.reduce((s,d)=>s+Number(d.value||0),0)), color:"#8b5cf6" },
          { label:"Won Value", val:money(wonDeals.reduce((s,d)=>s+Number(d.value||0),0)), color:"#10b981" },
        ].map((m) => (
          <div key={m.label} style={{ background:m.color+"11",border:"1px solid "+m.color+"33",borderRadius:10,padding:"8px 16px",textAlign:"center" }}>
            <div style={{ fontSize:16,fontWeight:800,color:m.color }}>{m.val}</div>
            <div style={{ fontSize:11,color:m.color,opacity:.75 }}>{m.label}</div>
          </div>
        ))}
      </div>

      {view === "kanban" ? (
        <div style={{ display:"flex",gap:14,overflowX:"auto",paddingBottom:16 }}>
          {filteredStages.map((stage) => (
            <StageColumn key={stage.id} stage={stage} deals={filteredDeals.filter((d) => d.stage === stage.id)} />
          ))}
          {!filteredStages.length && <div style={{ color:"#9ca3af",padding:40,textAlign:"center",width:"100%" }}>No pipeline stages configured. Create stages first.</div>}
        </div>
      ) : (
        <div style={{ background:"#fff",borderRadius:14,border:"1px solid #e8ecf3",overflow:"hidden" }}>
          <table style={{ width:"100%",borderCollapse:"collapse",fontSize:13 }}>
            <thead>
              <tr style={{ background:"#f8f9fc",borderBottom:"2px solid #e8ecf3" }}>
                {["Deal","Customer","Pipeline","Stage","Value","Close Date","Status"].map((h) => (
                  <th key={h} style={{ padding:"10px 14px",textAlign:"left",fontWeight:700,fontSize:11,color:"#6b7280",textTransform:"uppercase",letterSpacing:".04em" }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filteredDeals.map((deal) => (
                <tr key={deal.id} style={{ borderBottom:"1px solid #f0f2f7" }}>
                  <td style={{ padding:"11px 14px",fontWeight:600 }}>{deal.title}</td>
                  <td style={{ padding:"11px 14px",color:"#6b7280" }}>{deal.customer_name || "—"}</td>
                  <td style={{ padding:"11px 14px",color:"#6b7280" }}>{deal.pipeline_name || "—"}</td>
                  <td style={{ padding:"11px 14px" }}>
                    <span style={{ background:(deal.stage_color||"#8b5cf6")+"22",color:deal.stage_color||"#8b5cf6",borderRadius:16,padding:"3px 10px",fontSize:11,fontWeight:700 }}>
                      {deal.stage_name||"—"}
                    </span>
                  </td>
                  <td style={{ padding:"11px 14px",fontWeight:800,color:"#059669" }}>{money(deal.value)}</td>
                  <td style={{ padding:"11px 14px",color:"#9ca3af",fontSize:11 }}>{deal.expected_close_date||"—"}</td>
                  <td style={{ padding:"11px 14px" }}>
                    {deal.is_won && <span style={{ color:"#10b981",fontWeight:700,fontSize:11 }}>✅ Won</span>}
                    {deal.is_lost && <span style={{ color:"#ef4444",fontWeight:700,fontSize:11 }}>❌ Lost</span>}
                    {!deal.is_won && !deal.is_lost && <span style={{ color:"#3b82f6",fontWeight:700,fontSize:11 }}>🔵 Open</span>}
                  </td>
                </tr>
              ))}
              {!filteredDeals.length && <tr><td colSpan={7} style={{ textAlign:"center",padding:32,color:"#9ca3af" }}>No deals found in this pipeline.</td></tr>}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
