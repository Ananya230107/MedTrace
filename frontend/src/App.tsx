import { useEffect, useState, useRef } from 'react'
import { ReactFlow, Background, Controls, type Node, type Edge } from '@xyflow/react'
import { BrowserQRCodeReader } from '@zxing/browser'
import '@xyflow/react/dist/style.css'
import {
  Bell, Building2, ChevronRight, FileCheck2, LayoutDashboard, PackageSearch,
  Pill, Search, ShieldCheck, Users, X, ScanLine, Menu
} from 'lucide-react'

type Page = 'Overview' | 'Scan medicine' | 'Medicine passport' | 'Corporate explorer' | 'Cabinet' | 'Community' | 'Pharmacies' | 'Doctor portal' | 'Pharmacist portal'

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

function App() {
  const [page, setPage] = useState<Page>('Overview')
  const [stats, setStats] = useState<Record<string, number>>({})
  const [alerts, setAlerts] = useState<any[]>([])
  const [medicines, setMedicines] = useState<any[]>([])
  const [selectedMedicine, setSelectedMedicine] = useState<any>(null)
  const [companies, setCompanies] = useState<any[]>([])
  const [nodes, setNodes] = useState<Node[]>([])
  const [edges, setEdges] = useState<Edge[]>([])
  const [selectedCompany, setSelectedCompany] = useState<any>(null)
  const [scanOpen, setScanOpen] = useState(false)
  const [query, setQuery] = useState('')
  // Ref to keep track of the latest company request – prevents race conditions
  const companyRequestId = useRef(0)
  // Clears current company selection and invalidates any pending detail/graph request
  const clearCompany = () => {
    // Increment request id to cancel any in‑flight requests
    companyRequestId.current++
    setSelectedCompany(null)
    setNodes([])
    setEdges([])
  }

  useEffect(() => {
    Promise.all([
      fetch(`${API}/api/stats`).then(r => r.json()),
      fetch(`${API}/api/alerts`).then(r => r.json()),
      fetch(`${API}/api/medicines/search`).then(r => r.json()),
      fetch(`${API}/api/companies/search`).then(r => r.json()),
    ]).then(([nextStats, alertData, medicineData, companyData]) => {
      setStats(nextStats)
      setAlerts([...alertData.real, ...alertData.synthetic])
      setMedicines(medicineData)
      setCompanies(Array.isArray(companyData) ? companyData : [])
    }).catch(() => {})
  }, [])

  const openCompany = async (companyId = 'company-gsk') => {
    // Increment request id and capture current value
    const currentId = ++companyRequestId.current
    // Immediately clear previous state to avoid showing stale data
    setSelectedCompany(null)
    setNodes([])
    setEdges([])
    try {
      const [companyResp, graphResp] = await Promise.all([
        fetch(`${API}/api/companies/${companyId}`),
        fetch(`${API}/api/companies/${companyId}/graph`),
      ])
      if (!companyResp.ok) throw new Error('Failed to load company details')
      if (!graphResp.ok) throw new Error('Failed to load company graph')
      const company = await companyResp.json()
      const graph = await graphResp.json()
      // Verify graph shape
      if (!Array.isArray(graph.nodes) || !Array.isArray(graph.edges)) {
        throw new Error('Graph data is malformed')
      }
      // Only apply if this is the latest request
      if (currentId === companyRequestId.current) {
        setSelectedCompany(company)
        setNodes(graph.nodes)
        setEdges(graph.edges)
        setPage('Corporate explorer')
      }
    } catch (err) {
      // Show error on UI – we reuse the selectedCompany panel for messages
      if (currentId === companyRequestId.current) {
        setSelectedCompany({ name: 'Error', explanation: err instanceof Error ? err.message : String(err) })
        setNodes([])
        setEdges([])
        setPage('Corporate explorer')
      }
    }
  }

  const navItems: {label: Page, icon: typeof LayoutDashboard}[] = [
    { label: 'Overview', icon: LayoutDashboard },
    { label: 'Scan medicine', icon: ScanLine },
    { label: 'Medicine passport', icon: Pill },
    { label: 'Corporate explorer', icon: Building2 },
    { label: 'Cabinet', icon: ShieldCheck },
    { label: 'Community', icon: Users },
    { label: 'Pharmacies', icon: Building2 },
    { label: 'Doctor portal', icon: FileCheck2 },
    { label: 'Pharmacist portal', icon: PackageSearch },
  ]

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><ShieldCheck size={17}/></div> MedTrace</div>
        <nav className="nav">
          {navItems.map(item => (
            <button key={item.label} className={`nav-button ${page === item.label ? 'active' : ''}`} onClick={() => item.label === 'Corporate explorer' ? openCompany() : setPage(item.label)}>
              <item.icon size={16}/> {item.label}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          Pharmaceutical intelligence<br/>
          <strong>Beyond the Label.</strong>
        </div>
      </aside>
      <main className="main">
        <header className="topbar">
          <div className="topbar-actions"><button className="icon-button mobile-menu"><Menu size={17}/></button><div className="topbar-title">MedTrace / {page}</div></div>
          <div className="topbar-actions">
            <button className="icon-button" aria-label="Notifications"><Bell size={17}/></button>
            <button className="secondary-button" onClick={() => setScanOpen(true)}><span style={{display:'flex',alignItems:'center',gap:7}}><ScanLine size={15}/> Verify medicine</span></button>
          </div>
        </header>
        <div className="content">
          {page === 'Overview' && <Overview stats={stats} alerts={alerts} medicines={medicines} setPage={setPage} setScanOpen={setScanOpen} openCompany={openCompany} selectMedicine={(item: any) => { setSelectedMedicine(item); setPage('Medicine passport') }} />}
          {page === 'Scan medicine' && <MedicinePassport/>}
          {page === 'Medicine passport' && <MedicinePassport medicine={selectedMedicine}/>}
          {page === 'Corporate explorer' && <CorporateExplorer query={query} setQuery={setQuery} nodes={nodes} edges={edges} selectedCompany={selectedCompany} companies={companies} openCompany={openCompany} clearCompany={clearCompany}/>}
          {page === 'Community' && <Community/>}
          {page === 'Cabinet' && <Cabinet/>}
          {page === 'Pharmacies' && <Pharmacies/>}
          {page === 'Doctor portal' && <DoctorPortal/>}
          {page === 'Pharmacist portal' && <PharmacistPortal/>}
        </div>
      </main>
      {scanOpen && <ScanModal close={() => setScanOpen(false)} setPage={setPage}/>}
    </div>
  )
}

function Overview({stats, alerts, medicines, setPage, setScanOpen, openCompany, selectMedicine}: any) {
  return (
    <>
      <div className="page-heading"><div><h1>Good morning</h1><p>Track medicines, regulatory signals and corporate lineage.</p></div><span className="status-pill">Systems operational</span></div>
      <div className="grid-3" style={{marginBottom:18}}>
        <div className="card stat"><div className="stat-label">Medicine records</div><div className="stat-value">{stats.medicines || 0}</div></div>
        <div className="card stat"><div className="stat-label">Corporate entities</div><div className="stat-value">{stats.companies || 0}</div></div>
        <div className="card stat"><div className="stat-label">Graph nodes</div><div className="stat-value">{stats.graph_nodes || 0}</div></div>
      </div>
      <div className="grid-2">
        <section className="card">
          <div className="card-header"><h2>Medicine search</h2><Search size={15} color="#87918e"/></div>
          <div className="card-body">
            <div className="search-row"><input className="search-input" placeholder="Search medicine or formulation"/><button className="primary-button" onClick={() => setPage('Medicine passport')}>Search</button></div>
            <div style={{marginTop:14}}>
              {medicines.slice(0,4).map((item:any) => (
                <button key={item.id} onClick={() => selectMedicine(item)} style={{width:'100%',border:0,borderBottom:'1px solid #edf0ed',background:'white',padding:'11px 2px',display:'flex',justifyContent:'space-between',alignItems:'center',textAlign:'left'}}>
                  <span><strong style={{fontSize:13}}>{item.name}</strong><br/><small style={{color:'#87918e'}}>{item.formulation}</small></span><ChevronRight size={15} color="#9aa49f"/>
                </button>
              ))}
            </div>
          </div>
        </section>
        <section className="card">
          <div className="card-header"><h2>Verify a package</h2><PackageSearch size={15} color="#87918e"/></div>
          <div className="card-body">
            <div style={{padding:'18px 10px',textAlign:'center'}}>
              <div style={{width:48,height:48,borderRadius:'50%',background:'#edf3ef',color:'#174f4a',display:'grid',placeItems:'center',margin:'0 auto 10px'}}><ScanLine size={21}/></div>
              <strong style={{fontSize:14}}>Scan QR or enter batch manually</strong>
              <p style={{fontSize:12,color:'#7c8783',margin:'7px 0 14px'}}>A scan does not independently establish authenticity.</p>
              <button className="primary-button" onClick={() => setScanOpen(true)}>Open verifier</button>
            </div>
          </div>
        </section>
      </div>
      <div className="grid-2" style={{marginTop:18}}>
        <section className="card">
          <div className="card-header"><h2>Recent regulatory signals</h2><span className="status-pill">Mixed records</span></div>
          <div className="card-body">
            {alerts.slice(0,3).map((alert:any) => (
              <div className="alert-row" key={alert.id}><strong style={{fontSize:12}}>{alert.medicine}</strong><div style={{fontSize:12,color:'#7c8783',marginTop:3}}>{alert.finding}</div><div style={{fontSize:10,color:'#a08b65',marginTop:5}}>{alert.data_type === 'synthetic' ? 'Synthetic / Demo' : alert.data_type === 'source_metadata' ? 'Official source directory' : 'Record requiring review'} · {alert.date}</div></div>
            ))}
          </div>
        </section>
        <section className="card">
          <div className="card-header"><h2>Corporate intelligence</h2><Building2 size={15} color="#87918e"/></div>
          <div className="card-body">
            <p style={{fontSize:13,lineHeight:1.65,color:'#65706d'}}>Explore shared facilities, brand relationships and manufacturer lineage.</p>
            <div className="notice" style={{margin:'12px 0'}}>Corporate associations are investigative leads, not proof of wrongdoing.</div>
            <button className="primary-button" onClick={() => openCompany('company-gsk')}>Open corporate explorer</button>
          </div>
        </section>
      </div>
    </>
  )
}


function MedicinePassport({ medicine }: any) {
  const [batch, setBatch] = useState<any>(null)
  const [alerts, setAlerts] = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function loadPassport() {
      setBatch(null)
      setAlerts([])
      setError('')

      if (!medicine?.id) {
        setLoading(false)
        return
      }

      setLoading(true)

      try {
        const response = await fetch(
          `${API}/api/medicines/${encodeURIComponent(medicine.id)}/batches`
        )

        if (!response.ok) {
          throw new Error('Could not load batch records.')
        }

        const batches = await response.json()

        if (!Array.isArray(batches)) {
          throw new Error('Unexpected batch response.')
        }

        if (batches.length === 0) {
          if (!cancelled) setBatch(null)
          return
        }

        const detailResponse = await fetch(
          `${API}/api/batches/${encodeURIComponent(batches[0].id)}`
        )

        if (!detailResponse.ok) {
          throw new Error('Could not load batch details.')
        }

        const detail = await detailResponse.json()

        if (!cancelled) {
          setBatch(detail.batch)
          setAlerts(Array.isArray(detail.alerts) ? detail.alerts : [])
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Something went wrong.')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    loadPassport()

    return () => {
      cancelled = true
    }
  }, [medicine?.id])

  if (!medicine) {
    return (
      <section className="card">
        <div className="card-body">
          <h2>No medicine selected</h2>
          <p>Return to Overview and select a medicine to view its passport.</p>
        </div>
      </section>
    )
  }

  if (loading) {
    return <section className="card"><div className="card-body">Loading medicine records...</div></section>
  }

  if (error) {
    return <section className="card"><div className="card-body"><h2>Unable to load passport</h2><p>{error}</p></div></section>
  }

  if (!batch) {
    return (
      <>
        <div className="page-heading">
          <div>
            <h1>Medicine passport</h1>
            <p>{medicine.name}</p>
          </div>
          <span className="status-pill">No batch record linked</span>
        </div>
        <section className="card">
          <div className="card-body">
            <h2>{medicine.name}</h2>
            <p>{medicine.formulation}</p>
            <p>Manufacturer: {medicine.manufacturer}</p>
            <div className="notice" style={{ marginTop: 16 }}>
              MedTrace currently has no batch record linked to this medicine.
              This does not establish whether the medicine is safe or unsafe.
            </div>
          </div>
        </section>
      </>
    )
  }

  const badgeText =
    batch.source === 'synthetic'
      ? 'Demo / Synthetic'
      : 'Verification status unknown'

  return (
    <>
      <div className="page-heading">
        <div>
          <h1>Medicine passport</h1>
          <p>{batch.batch_number} · Batch-level regulatory view</p>
        </div>
        <span className="status-pill">{badgeText}</span>
      </div>

      <div className="passport-grid">
        <section className="card">
          <div className="card-header">
            <h2>{medicine.name}</h2>
            <span className="status-pill">{badgeText}</span>
          </div>
          <div className="card-body">
            <div className="grid-2" style={{ gridTemplateColumns: 'repeat(2,1fr)', gap: 18 }}>
              <div><div className="label">Formulation</div><div className="value">{medicine.formulation}</div></div>
              <div><div className="label">Batch number</div><div className="value">{batch.batch_number}</div></div>
              <div><div className="label">Manufacturer</div><div className="value">{batch.manufacturer}</div></div>
              <div><div className="label">Manufacturing location</div><div className="value">{batch.manufacturing_address || 'Not available'}</div></div>
              <div><div className="label">Manufacturing date</div><div className="value">{batch.mfg_date || 'Not available'}</div></div>
              <div><div className="label">Expiry</div><div className="value">{batch.expiry || 'Not available'}</div></div>
            </div>
            <div style={{ marginTop: 22 }}>
              <div className="label">Regulatory findings</div>
              <div className="notice">
                {batch.source === 'synthetic'
                  ? 'This is a synthetic demonstration record, not an official regulatory finding.'
                  : 'No independently verified regulatory finding is established by this record.'}
              </div>
            </div>
          </div>
        </section>

        <section className="card">
          <div className="card-header">
            <h2>Evidence</h2>
            <FileCheck2 size={15} color="#87918e" />
          </div>
          <div className="card-body">
            {alerts.length === 0 ? (
              <div className="notice">
                No linked alert records were found. Absence of an alert does not establish safety.
              </div>
            ) : (
              alerts.map((alert: any) => (
                <div className="alert-row" key={alert.id}>
                  <strong style={{ fontSize: 12 }}>
                    {alert.data_type === 'synthetic' ? 'Synthetic / Demo' : alert.data_type === 'source_metadata' ? 'Source index only' : 'Record requiring review'}
                  </strong>
                  <div style={{ fontSize: 12, color: '#7c8783', marginTop: 4 }}>
                    {alert.finding}
                  </div>
                  <div style={{ fontSize: 10, color: '#a08b65', marginTop: 5 }}>
                    {alert.data_type === 'synthetic' ? 'SIMULATED' : 'SOURCE RECORD'} · {alert.date}
                  </div>
                  {alert.source_url && (
                    <a href={alert.source_url} target="_blank" rel="noreferrer" style={{ fontSize: 12, color: '#174f4a' }}>
                      View source
                    </a>
                  )}
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </>
  )
}


function CorporateExplorer({query,setQuery,nodes,edges,selectedCompany,openCompany,clearCompany}: any) {
  const [searchMessage, setSearchMessage] = useState('')
  const [searchLoading, setSearchLoading] = useState(false)
  const searchRequestId = useRef(0)

  const search = async () => {
    const trimmed = query.trim()
    if (!trimmed) {
      setSearchMessage('Please enter a company name or CIN.')
      return
    }
    // Invalidate any previous search and clear UI
    const currentId = ++searchRequestId.current
    clearCompany()
    setSearchMessage('Searching...')
    setSearchLoading(true)
    try {
      const result = await fetch(`${API}/api/companies/search?q=${encodeURIComponent(trimmed)}`).then(r => {
        if (!r.ok) throw new Error('Search request failed')
        return r.json()
      })
      const exact = result.exact?.[0]
      const fuzzy = result.fuzzy?.[0]
      const id = (exact && exact.id) ? exact.id : (fuzzy && fuzzy.id) ? fuzzy.id : result.exact?.[0] || result.fuzzy?.[0]?.id
      if (id) {
        if (currentId !== searchRequestId.current) return
        setSearchMessage('')
        await openCompany(id)
      } else {
        if (currentId !== searchRequestId.current) return
        setSearchMessage('No company matched your search. Try the full company name.')
        // UI already cleared by clearCompany()
      }
    } catch (err) {
      if (currentId !== searchRequestId.current) return
      setSearchMessage(err instanceof Error ? err.message : String(err))
    } finally {
      if (currentId === searchRequestId.current) {
        setSearchLoading(false)
      }
    }
  }

  return (
    <>
      <div className="page-heading"><div><h1>Corporate explorer</h1><p>Investigate relationships and preserving evidence across lineage.</p></div><span className="status-pill">Synthetic associations</span></div>
      <section className="card">
        <div className="card-header"><div className="search-row" style={{width:'58%'}}>
          <input className="search-input" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Company name or CIN"/>
          <button className="primary-button" onClick={search} disabled={searchLoading}>Search</button>
        </div><span style={{fontSize:11,color:'#87918e'}}>Weighted graph</span></div>
        {searchMessage && <div style={{fontSize:11, color: searchLoading ? '#87918e' : '#c00', marginTop:4}}>{searchMessage}</div>}
        <div className="graph-layout">
          <div className="graph-canvas">
            <ReactFlow nodes={nodes} edges={edges} fitView proOptions={{hideAttribution:true}}>
              <Background/>
              <Controls/>
            </ReactFlow>
          </div>
          <aside className="evidence-panel">
            <h3>{selectedCompany?.name || 'Selected entity'}</h3>
            <div className="label">CIN</div>
            <div className="value" style={{fontSize:12,marginBottom:12}}>{selectedCompany?.cin || 'Not available'}</div>
            <div className="notice">{selectedCompany?.explanation || 'Corporate associations are investigative leads, not proof of wrongdoing.'}</div>
            <div className="node-key">
              <div className="node-key-row"><span className="dot"/><span>Company</span></div>
              <div className="node-key-row"><span className="dot director"/><span>Director</span></div>
              <div className="node-key-row"><span className="dot facility"/><span>Facility</span></div>
              <div className="node-key-row"><span className="dot brand"/><span>Brand</span></div>
            </div>
            <h3 style={{marginTop:18}}>Explainable paths</h3>
            <div className="path-box">Company → OPERATES_FACILITY → Manufacturing facility</div>
            <div className="path-box">Company → MARKETS → Brand</div>
          </aside>
        </div>
      </section>
    </>
  )
}
function Community() {
  const [priorities,setPriorities] = useState<any[]>([])
  const [petitions,setPetitions] = useState<any[]>([])
  const [complaint,setComplaint] = useState('')
  const batch = 'batch-D650842'
  const [message,setMessage] = useState('')
  useEffect(() => { fetch(`${API}/api/testing/priorities`).then(r=>r.json()).then(setPriorities).catch(()=>{}) },[])
  useEffect(() => { fetch(`${API}/api/petitions`).then(r=>r.json()).then(setPetitions).catch(()=>{}) },[])
  const support = async (id:string) => {
    const response = await fetch(`${API}/api/petitions/${id}/sign`, {method:'POST'})
    if (response.ok) {
      const updated = await response.json()
      setPetitions(items => items.map(item => item.id === id ? updated : item))
    }
  }
  const submitComplaint = async () => {
    if (!complaint.trim()) return
    const response = await fetch(`${API}/api/complaints`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({batch_id:batch,text:complaint})})
    if (response.ok) {
      setComplaint('')
      setMessage('Complaint submitted. It remains a community report, not a confirmed finding.')
    }
  }
  return (
    <>
      <div className="page-heading"><div><h1>Community</h1><p>Batch-specific petitions, complaints and testing allocation.</p></div><span className="status-pill">No confirmed findings</span></div>
      <div className="community-grid">
        <section className="card"><div className="card-header"><h2>Testing petitions</h2><Users size={15}/></div><div className="card-body">
          {petitions.map((petition:any) => <div className="petition" key={petition.id}><h3>{petition.title}</h3><p>{petition.description}</p><div className="metric-row"><span style={{fontSize:12,color:'#87918e'}}>{petition.signatures} supporters</span><button className="secondary-button" onClick={()=>support(petition.id)}>Support</button></div></div>)}
          <div style={{marginTop:12}}><input className="search-input" value={complaint} onChange={e=>setComplaint(e.target.value)} placeholder="Describe a packaging or quality concern"/><button className="primary-button" style={{marginTop:8}} onClick={submitComplaint}>Submit complaint</button>{message && <div className="notice" style={{marginTop:8}}>{message}</div>}</div>
        </div></section>
        <section className="card"><div className="card-header"><h2>Testing priorities</h2><span className="status-pill">Synthetic</span></div><div className="card-body">
          {priorities.map((item:any) => <div className="priority-row" key={item.batch_id}><div><strong style={{fontSize:12}}>{item.batch_id}</strong><div className="priority-bar" style={{marginTop:7}}><div style={{width:`${item.priority*100}%`}}/></div></div><strong style={{fontSize:12,textAlign:'right'}}>{Math.round(item.priority*100)}%</strong></div>)}
        </div></section>
      </div>
    </>
  )
}

function Cabinet() {
  const [items,setItems] = useState<any[]>([])
  useEffect(() => { fetch(`${API}/api/cabinet`).then(r=>r.json()).then(setItems).catch(()=>{}) },[])
  const remove = async (id:string) => {
    const response = await fetch(`${API}/api/cabinet/${id}`, {method:'DELETE'})
    if (response.ok) setItems(items.filter(item=>item.id !== id))
  }
  const addDemo = async () => {
    const response = await fetch(`${API}/api/cabinet`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({batch_id:'batch-D650842'})})
    if (response.ok) {
      const record = await response.json()
      setItems(items => [...items, record])
    }
  }
  return (
    <>
      <div className="page-heading"><div><h1>Medicine cabinet</h1><p>Saved batches and monitoring notices.</p></div><button className="secondary-button" onClick={addDemo}>Add demo batch</button></div>
      <section className="card"><div className="card-header"><h2>Saved medicines</h2><Pill size={15}/></div><div className="card-body">
        {items.length === 0 ? <div className="notice">No saved batches. Add a demo batch to test persistence.</div> :
        <table className="table"><thead><tr><th>Medicine</th><th>Batch</th><th>Status</th><th></th></tr></thead><tbody>
          {items.map((item:any)=><tr key={item.id}><td>{item.medicine_name || 'Dolo-650'}</td><td>{item.batch_number}</td><td><span className="status-pill">Demo alert</span></td><td><button className="secondary-button" onClick={()=>remove(item.id)}>Remove</button></td></tr>)}
        </tbody></table>}
      </div></section>
    </>
  )
}

function Pharmacies() {
  const [items,setItems] = useState<any[]>([])
  useEffect(() => { fetch(`${API}/api/pharmacies`).then(r=>r.json()).then(setItems).catch(()=>{}) },[])
  return (
    <>
      <div className="page-heading"><div><h1>Pharmacy directory</h1><p>Public listings for local verification.</p></div><span className="status-pill">Listing data</span></div>
      <section className="card"><div className="card-header"><h2>Registered locations</h2><Building2 size={15}/></div><div className="card-body">
        {items.map((item:any)=><div className="alert-row" key={item.id}><strong style={{fontSize:13}}>{item.name}</strong><div style={{fontSize:12,color:'#7c8783',marginTop:3}}>{item.city}</div><div style={{fontSize:11,color:'#a08b65',marginTop:4}}>{item.credential}</div></div>)}
      </div></section>
    </>
  )
}

function DoctorPortal() {
  const [query,setQuery] = useState('')
  const [company,setCompany] = useState<any>(null)
  const [error,setError] = useState('')
  const search = async () => {
    setError('')
    const response = await fetch(`${API}/api/companies/search?q=${encodeURIComponent(query)}`)
    const data = await response.json()
    const id = data.exact?.[0] || data.fuzzy?.[0]?.id
    if (!id) { setCompany(null); setError('No verified entity record matched.'); return }
    const detail = await fetch(`${API}/api/companies/${id}`).then(r=>r.json())
    setCompany(detail)
  }
  return (
    <>
      <div className="page-heading"><div><h1>Doctor portal</h1><p>Manufacturer and regulatory evidence lookup.</p></div><span className="status-pill">No prescribing advice</span></div>
      <section className="card"><div className="card-header"><h2>Manufacturer search</h2><Search size={15}/></div><div className="card-body">
        <div className="search-row"><input className="search-input" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Manufacturer or CIN"/><button className="primary-button" onClick={search}>Search</button></div>
        {error && <div className="notice" style={{marginTop:12}}>{error}</div>}
        {company && <div style={{marginTop:16}}><strong>{company.name}</strong><div className="label" style={{marginTop:8}}>CIN</div><div className="value">{company.cin || 'Not available'}</div><div className="notice" style={{marginTop:12}}>{company.explanation}</div></div>}
      </div></section>
    </>
  )
}

function PharmacistPortal() {
  const [results,setResults] = useState<any[]>([])
  const [message,setMessage] = useState('')
  const screen = async (file: File) => {
    const form = new FormData()
    form.append('file', file)
    const response = await fetch(`${API}/api/inventory/screen`, {method:'POST',body:form})
    if (!response.ok) { setMessage('Inventory could not be screened.'); return }
    const data = await response.json()
    setResults(data.results)
  }
  const downloadSample = () => {
    const csv = 'batch_number\nD650842\nCRX2501\n'
    const url = URL.createObjectURL(new Blob([csv], {type:'text/csv'}))
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = 'medtrace-inventory.csv'
    anchor.click()
    URL.revokeObjectURL(url)
  }
  return (
    <>
      <div className="page-heading"><div><h1>Pharmacist portal</h1><p>CSV inventory screening and recall inbox.</p></div><button className="secondary-button" onClick={downloadSample}>Download sample CSV</button></div>
      <section className="card"><div className="card-header"><h2>Screen inventory</h2><PackageSearch size={15}/></div><div className="card-body">
        <input type="file" accept=".csv,text/csv" onChange={e=>e.target.files?.[0] && screen(e.target.files[0])}/>
        {message && <div className="notice" style={{marginTop:12}}>{message}</div>}
        {results.length > 0 && <table className="table" style={{marginTop:12}}><thead><tr><th>Batch</th><th>Matched alerts</th></tr></thead><tbody>{results.map((item:any)=><tr key={item.batch}><td>{item.batch}</td><td>{item.alert.length ? item.alert.length : 'No demo alert match'}</td></tr>)}</tbody></table>}
        <div className="notice" style={{marginTop:12}}>Synthetic alert matches are workflow indicators only and are not official recalls.</div>
      </div></section>
    </>
  )
}

function ScanModal({close}: any) {
  const [medicine,setMedicine] = useState('')
  const [batch,setBatch] = useState('')
  const [result,setResult] = useState<any>(null)
  const [scanError,setScanError] = useState('')
  const verify = async () => {
    const response = await fetch(`${API}/api/medicines/verify`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({medicine,batch})})
    if (!response.ok) {
      setScanError('The verification request could not be completed.')
      return
    }
    setResult(await response.json())
  }
  const readImage = async (file: File) => {
    setScanError('')
    try {
      const reader = new BrowserQRCodeReader()
      const decoded = await reader.decodeFromImageUrl(URL.createObjectURL(file))
      setBatch(decoded.getText())
    } catch {
      setScanError('No readable QR code was found in the image.')
    }
  }
  return (
    <div className="qr-modal" role="dialog">
      <div className="qr-panel">
        <div className="qr-tabs"><button className="qr-tab active">Manual entry</button><label className="qr-tab" style={{display:'grid',placeItems:'center',cursor:'pointer'}}>QR image<input type="file" accept="image/*" style={{display:'none'}} onChange={e=>e.target.files?.[0] && readImage(e.target.files[0])}/></label><button className="qr-tab" style={{flex:'0 0 48px'}} onClick={close}><X size={16}/></button></div>
        <div className="qr-content">
          <input className="search-input" value={medicine} onChange={e=>setMedicine(e.target.value)} placeholder="Medicine name"/>
          <input className="search-input" value={batch} onChange={e=>setBatch(e.target.value)} placeholder="Batch number"/>
          <div className="notice">QR codes do not independently establish authenticity. Absence of an alert does not establish safety.</div>
          <button className="primary-button" onClick={verify}>Verify record</button>
          {scanError && <div className="notice">{scanError}</div>}
          {result && <div className="notice"><strong>{result.match ? 'Record match found' : 'No matching record'}</strong><br/>This is a data lookup, not proof of medicine authenticity.</div>}
        </div>
      </div>
    </div>
  )
}

export default App
