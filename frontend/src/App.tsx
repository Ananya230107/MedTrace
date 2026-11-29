import { useCallback, useEffect, useState } from 'react'
import { ReactFlow, Background, Controls, type Node, type Edge } from '@xyflow/react'
import { BrowserQRCodeReader } from '@zxing/browser'
import '@xyflow/react/dist/style.css'
import {
  Bell, Building2, ChevronRight, FileCheck2, FileText, LayoutDashboard, PackageSearch,
  Pill, Search, ShieldCheck, Users, X, ScanLine, Menu, LogOut
} from 'lucide-react'

type Page = 'Overview' | 'Scan medicine' | 'Medicine passport' | 'Corporate explorer' | 'Cabinet' | 'Citizen portal' | 'Pharmacies' | 'Doctor portal' | 'Pharmacist portal' | 'Investigator portal' | 'Administrator portal'

const rolePages: Record<string, Page> = {
  administrator: 'Administrator portal',
  investigator: 'Investigator portal',
  doctor: 'Doctor portal',
  pharmacist: 'Pharmacist portal',
  citizen: 'Citizen portal',
}

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const LOCAL_SESSION_KEY = 'medtrace_local_session'

const routePages: Record<string, Page> = {
  '/citizen/dashboard': 'Citizen portal',
  '/doctor/dashboard': 'Doctor portal',
  '/pharmacist/dashboard': 'Pharmacist portal',
  '/investigator/dashboard': 'Investigator portal',
  '/admin/dashboard': 'Administrator portal',
  '/cabinet': 'Cabinet',
  '/corporate': 'Corporate explorer',
}

const pageRoutes: Partial<Record<Page, string>> = {
  'Citizen portal': '/citizen/dashboard',
  'Doctor portal': '/doctor/dashboard',
  'Pharmacist portal': '/pharmacist/dashboard',
  'Investigator portal': '/investigator/dashboard',
  'Administrator portal': '/admin/dashboard',
  'Cabinet': '/cabinet',
  'Corporate explorer': '/corporate',
}

function App() {
  const [page, setPage] = useState<Page>(routePages[window.location.pathname] || 'Overview')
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
  const [localUser,setLocalUser] = useState<any>(null)
  const [authLoading,setAuthLoading] = useState(()=>Boolean(localStorage.getItem(LOCAL_SESSION_KEY)))

  useEffect(() => {
    const token = localStorage.getItem(LOCAL_SESSION_KEY)
    if (!token) {
      return
    }
    fetch(`${API}/api/auth/me`, {headers:{'X-MedTrace-Session':token}})
      .then(response => response.ok ? response.json() : null)
      .then(user => {
        if (!user) {
          localStorage.removeItem(LOCAL_SESSION_KEY)
          setLocalUser(null)
          setAuthLoading(false)
          return
        }
        setLocalUser(user)
        setAuthLoading(false)
      })
      .catch(() => setAuthLoading(false))
  }, [])

  const navigate = (nextPage: Page) => {
    setPage(nextPage)
    const path = pageRoutes[nextPage]
    if (path) window.history.pushState({}, '', path)
  }

  const logoutLocal = async () => {
    const token = localStorage.getItem(LOCAL_SESSION_KEY)
    await fetch(`${API}/api/auth/logout`, {
      method:'POST',
      headers: token ? {'X-MedTrace-Session':token} : {},
    }).catch(()=>{})
    localStorage.removeItem(LOCAL_SESSION_KEY)
    setLocalUser(null)
    window.history.pushState({}, '', '/')
    setPage('Overview')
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
    const [company, graph] = await Promise.all([
      fetch(`${API}/api/companies/${companyId}`).then(r => r.json()),
      fetch(`${API}/api/companies/${companyId}/graph`).then(r => r.json()),
    ])
    setSelectedCompany(company)
    setNodes(graph.nodes)
    setEdges(graph.edges)
    setPage('Corporate explorer')
  }

  const navItems: {label: Page, icon: typeof LayoutDashboard}[] = [
    { label: 'Overview', icon: LayoutDashboard },
    { label: 'Scan medicine', icon: ScanLine },
    { label: 'Medicine passport', icon: Pill },
    { label: 'Corporate explorer', icon: Building2 },
    { label: 'Cabinet', icon: ShieldCheck },
    { label: 'Citizen portal', icon: Users },
    { label: 'Pharmacies', icon: Building2 },
    { label: 'Doctor portal', icon: FileCheck2 },
    { label: 'Pharmacist portal', icon: PackageSearch },
    { label: 'Investigator portal', icon: FileText },
    { label: 'Administrator portal', icon: ShieldCheck },
  ]

  if (authLoading) return <div className="login-screen"><div className="login-card"><div className="brand"><div className="brand-mark"><ShieldCheck size={17}/></div> MedTrace</div><p>Starting secure local session…</p></div></div>
  if (!localUser) return <LocalLogin onAuthenticated={(user: any, token: string) => {
    localStorage.setItem(LOCAL_SESSION_KEY, token)
    setLocalUser(user)
    const destination = rolePages[user.role]
    if (destination) navigate(destination)
  }} />

  const roleNav = navItems.filter(item => {
    if (item.label === 'Overview') return true
    if (localUser.role === 'administrator') return true
    if (localUser.role === 'investigator') return ['Investigator portal','Corporate explorer','Medicine passport','Scan medicine','Cabinet','Community','Pharmacies'].includes(item.label)
    if (localUser.role === 'doctor') return ['Doctor portal','Medicine passport','Corporate explorer','Cabinet','Scan medicine'].includes(item.label)
    if (localUser.role === 'pharmacist') return ['Pharmacist portal','Medicine passport','Cabinet','Pharmacies','Scan medicine'].includes(item.label)
    if (localUser.role === 'citizen') return ['Citizen portal','Medicine passport','Cabinet','Corporate explorer','Scan medicine','Pharmacies'].includes(item.label)
    return false
  })

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><ShieldCheck size={17}/></div> MedTrace</div>
        <nav className="nav">
          {roleNav.map(item => (
            <button key={item.label} className={`nav-button ${page === item.label ? 'active' : ''}`} onClick={() => item.label === 'Corporate explorer' ? openCompany() : navigate(item.label)}>
              <item.icon size={16}/> {item.label}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          Pharmaceutical intelligence<br/>
          <strong>Trace the evidence. Understand the record.</strong>
        </div>
      </aside>
      <main className="main">
        <header className="topbar">
          <div className="topbar-actions"><button className="icon-button mobile-menu"><Menu size={17}/></button><div className="topbar-title">MedTrace / {page}</div></div>
          <div className="topbar-actions">
            <button className="icon-button" aria-label="Notifications"><Bell size={17}/></button>
            <button className="secondary-button" onClick={() => setScanOpen(true)}><span style={{display:'flex',alignItems:'center',gap:7}}><ScanLine size={15}/> Verify medicine</span></button>
            <button className="secondary-button" onClick={logoutLocal}><LogOut size={14}/> Sign out</button>
          </div>
        </header>
        <div className="content">
          {page === 'Overview' && <Overview stats={stats} alerts={alerts} medicines={medicines} setPage={setPage} setScanOpen={setScanOpen} openCompany={openCompany} selectMedicine={(item: any) => { setSelectedMedicine(item); setPage('Medicine passport') }} />}
          {page === 'Scan medicine' && <MedicinePassport/>}
          {page === 'Medicine passport' && <MedicinePassport medicine={selectedMedicine}/>}
          {page === 'Corporate explorer' && <CorporateExplorer query={query} setQuery={setQuery} nodes={nodes} edges={edges} selectedCompany={selectedCompany} companies={companies} openCompany={openCompany}/>}
          {page === 'Citizen portal' && <RoleGate requiredRole="citizen" localUser={localUser}><Community setPage={setPage}/></RoleGate>}
          {page === 'Cabinet' && <Cabinet/>}
          {page === 'Pharmacies' && <Pharmacies/>}
          {page === 'Doctor portal' && <RoleGate requiredRole="doctor" localUser={localUser}><DoctorPortal/></RoleGate>}
          {page === 'Pharmacist portal' && <RoleGate requiredRole="pharmacist" localUser={localUser}><PharmacistPortal/></RoleGate>}
          {page === 'Investigator portal' && <RoleGate requiredRole="investigator" localUser={localUser}><InvestigationWorkspace portal="investigator"/></RoleGate>}
          {page === 'Administrator portal' && <RoleGate requiredRole="administrator" localUser={localUser}><InvestigationWorkspace portal="administrator"/></RoleGate>}
        </div>
      </main>
      {scanOpen && <ScanModal close={() => setScanOpen(false)} setPage={setPage}/>}
    </div>
  )
}

<<<<<<< HEAD
function LocalLogin({onAuthenticated}: any) {
  const [accounts,setAccounts] = useState<any[]>([])
  const [username,setUsername] = useState('')
  const [password,setPassword] = useState('')
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)

  useEffect(() => {
    fetch(`${API}/api/auth/demo-accounts`).then(response=>response.json()).then(setAccounts).catch(()=>setAccounts([]))
  }, [])

  const login = async (accountUsername=username, accountPassword=password) => {
    setBusy(true)
    setError('')
    try {
      const response = await fetch(`${API}/api/auth/login`, {
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({username:accountUsername,password:accountPassword}),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Login failed.')
      onAuthenticated(data.user, data.session_token)
    } catch (loginError) {
      setError(loginError instanceof Error ? loginError.message : 'Login failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-screen">
      <section className="login-card">
        <div className="brand"><div className="brand-mark"><ShieldCheck size={17}/></div> MedTrace</div>
        <h1>Evidence intelligence workspace</h1>
        <p className="login-tagline">Trace the evidence. Understand the record.</p>
        <div className="login-form">
          <label>Username<input className="search-input" value={username} onChange={event=>setUsername(event.target.value)} autoComplete="username"/></label>
          <label>Demonstration password<input className="search-input" type="password" value={password} onChange={event=>setPassword(event.target.value)} autoComplete="current-password"/></label>
          {error && <div className="notice">{error}</div>}
          <button className="primary-button" disabled={busy || !username || !password} onClick={()=>login()}>Sign in</button>
        </div>
        <div className="demo-accounts">
          <h2>Local demonstration accounts</h2>
          {accounts.map(account=><button className="demo-account" key={account.username} onClick={()=>{setUsername(account.username);setPassword(account.password);void login(account.username,account.password)}} disabled={busy}>
            <span><strong>{account.display_name}</strong><small>{account.username} · {account.role}</small></span><ChevronRight size={15}/>
          </button>)}
        </div>
      </section>
    </div>
  )
}

function RoleGate({requiredRole,localUser,children}: any) {
  if (!localUser) return <div className="notice">Sign in to continue.</div>
  if (localUser.role !== requiredRole) return <div className="notice">This portal requires the {requiredRole} role.</div>
  return children
}

function Overview({stats, alerts, medicines, setPage, setScanOpen, openCompany}: any) {
=======
function Overview({stats, alerts, medicines, setPage, setScanOpen, openCompany, selectMedicine}: any) {
>>>>>>> 7e03283 (Add dynamic medicine passport batch lookup)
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
<<<<<<< HEAD
{alerts.length === 0 ? (
=======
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
>>>>>>> 7e03283 (Add dynamic medicine passport batch lookup)
              <div className="notice">
                No linked alert records were found. Absence of an alert does not establish safety.
              </div>
            ) : (
              alerts.map((alert: any) => (
                <div className="alert-row" key={alert.id}>
                  <strong style={{ fontSize: 12 }}>
<<<<<<< HEAD
                    {alert.data_type === 'synthetic' ? 'Synthetic / Demo' : alert.data_type === 'source_metadata' ? 'Source index only' : 'Record requiring review'}
=======
                    {alert.data_type === 'synthetic' ? 'Synthetic record' : 'Record requiring review'}
>>>>>>> 7e03283 (Add dynamic medicine passport batch lookup)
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
<<<<<<< HEAD
                  </div>
                ))
=======
                    </a>
                  )}
                </div>
>>>>>>> 7e03283 (Add dynamic medicine passport batch lookup)
              ))
            )}
          </div>
        </section>
      </div>
    </>
  )
}


function CorporateExplorer({query,setQuery,nodes,edges,selectedCompany,openCompany}: any) {
  const search = async () => {
    const result = await fetch(`${API}/api/companies/search?q=${encodeURIComponent(query)}`).then(r => r.json())
    const id = result.exact?.[0] || result.fuzzy?.[0]?.id
    if (id) openCompany(id)
  }
  return (
    <>
      <div className="page-heading"><div><h1>Corporate explorer</h1><p>Investigate relationships and preserving evidence across lineage.</p></div><span className="status-pill">Synthetic associations</span></div>
      <section className="card">
        <div className="card-header"><div className="search-row" style={{width:'58%'}}><input className="search-input" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Company name or CIN"/><button className="primary-button" onClick={search}>Search</button></div><span style={{fontSize:11,color:'#87918e'}}>Weighted graph</span></div>
        <div className="graph-layout">
          <div className="graph-canvas">
            <ReactFlow nodes={nodes} edges={edges} fitView proOptions={{hideAttribution:true}}>
              <Background/><Controls/>
            </ReactFlow>
          </div>
          <aside className="evidence-panel">
            <h3>{selectedCompany?.name || 'Selected entity'}</h3>
            <div className="label">CIN</div><div className="value" style={{fontSize:12,marginBottom:12}}>{selectedCompany?.cin || 'Not available'}</div>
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

function Community({setPage}: any) {
  const [priorities,setPriorities] = useState<any[]>([])
  const [complaint,setComplaint] = useState('')
  const batch = 'batch-D650842'
  const [message,setMessage] = useState('')
  useEffect(() => { fetch(`${API}/api/testing/priorities`).then(r=>r.json()).then(setPriorities).catch(()=>{}) },[])
  const submitComplaint = async () => {
    if (!complaint.trim()) return
    const token = localStorage.getItem(LOCAL_SESSION_KEY)
    if (!token) { setMessage('Sign in with a citizen account to submit a report.'); return }
    const response = await fetch(`${API}/api/reports`, {method:'POST',headers:{'Content-Type':'application/json','X-MedTrace-Session':token},body:JSON.stringify({batch_id:batch,text:complaint})})
    if (response.ok) {
      setComplaint('')
      setMessage('Report saved as evidence. It remains unverified source material.')
    } else {
      const error = await response.json()
      setMessage(error.detail || 'Report could not be submitted.')
    }
  }
  return (
    <>
      <div className="page-heading"><div><h1>Citizen portal</h1><p>Submit a batch-specific report for evidence-led review.</p></div><span className="status-pill">Reports are unverified</span></div>
      <div className="community-grid">
        <section className="card"><div className="card-header"><h2>Batch citizen report</h2><Users size={15}/></div><div className="card-body">
          <div style={{marginTop:12}}><input className="search-input" value={complaint} onChange={e=>setComplaint(e.target.value)} placeholder="Describe a packaging or quality concern"/><button className="primary-button" style={{marginTop:8}} onClick={submitComplaint}>Submit complaint</button>{message && <div className="notice" style={{marginTop:8}}>{message}</div>}</div>
          <div className="notice" style={{marginTop:12}}>Reports are community observations, not confirmed laboratory or regulatory findings.</div>
        </div></section>
        <section className="card"><div className="card-header"><h2>Testing priorities</h2><span className="status-pill">Synthetic</span></div><div className="card-body">
          {priorities.map((item:any) => <div className="priority-row" key={item.batch_id}><div><strong style={{fontSize:12}}>{item.batch_id}</strong><div className="priority-bar" style={{marginTop:7}}><div style={{width:`${item.priority*100}%`}}/></div></div><strong style={{fontSize:12,textAlign:'right'}}>{Math.round(item.priority*100)}%</strong></div>)}
          <button className="secondary-button" style={{marginTop:14}} onClick={()=>setPage('Investigator portal')}>Open evidence workspace</button>
        </div></section>
      </div>
    </>
  )
}

function InvestigationWorkspace({portal}: any) {
  const [token] = useState(()=>localStorage.getItem(LOCAL_SESSION_KEY) || '')
  const role = portal === 'administrator' ? 'administrator' : portal === 'citizen' ? 'citizen' : 'investigator'
  const roles = [role]
  const [batchId,setBatchId] = useState('batch-D650842')
  const [sourceType,setSourceType] = useState('official_record')
  const [snapshot,setSnapshot] = useState<any>(null)
  const [regulatorySources,setRegulatorySources] = useState<any[]>([])
  const [message,setMessage] = useState('')
  const [busy,setBusy] = useState(false)

  const isInvestigator = roles.includes('investigator') || roles.includes('administrator')
  const isAdministrator = roles.includes('administrator')
  const canSubmitReport = roles.includes('citizen') || isInvestigator
  const canViewWorkspace = isInvestigator && (portal !== 'administrator' || isAdministrator)

  const loadWorkspace = useCallback(async () => {
    if (!token || !isInvestigator) return
    try {
      const response = await fetch(`${API}/api/investigations/${encodeURIComponent(batchId)}`, {
        headers: { 'X-MedTrace-Session': token },
      })
      if (!response.ok) throw new Error((await response.json()).detail || 'Investigation could not be loaded.')
      setSnapshot(await response.json())
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Investigation could not be loaded.')
    }
  }, [token, isInvestigator, batchId])

  const submitEvidence = async (file: File) => {
    if (!token) return
    setBusy(true)
    setMessage('')
    const body = new FormData()
    body.append('batch_id', batchId)
    body.append('source_type', roles.includes('citizen') && !isInvestigator ? 'citizen_report' : sourceType)
    body.append('file', file)
    try {
      const response = await fetch(`${API}/api/evidence`, {
        method: 'POST',
        headers: { 'X-MedTrace-Session': token },
        body,
      })
      if (!response.ok) throw new Error((await response.json()).detail || 'Evidence upload failed.')
      setMessage('Evidence stored and extracted. The source remains unverified until reviewed.')
      if (canViewWorkspace) await loadWorkspace()
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Evidence upload failed.')
    } finally {
      setBusy(false)
    }
  }

  const downloadBrief = async () => {
    if (!token) return
    setBusy(true)
    setMessage('')
    try {
      const response = await fetch(`${API}/api/investigations/${encodeURIComponent(batchId)}/brief.pdf`, {
        headers: { 'X-MedTrace-Session': token },
      })
      if (!response.ok) throw new Error((await response.json()).detail || 'Brief generation failed.')
      const url = URL.createObjectURL(await response.blob())
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `medtrace-investigation-${batchId}.pdf`
      anchor.click()
      URL.revokeObjectURL(url)
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Brief generation failed.')
    } finally {
      setBusy(false)
    }
  }

  const refreshRegulatorySources = async () => {
    if (!token || !isAdministrator) return
    setBusy(true)
    setMessage('')
    try {
      const response = await fetch(`${API}/api/regulatory/refresh`, {
        method: 'POST',
        headers: { 'X-MedTrace-Session': token },
      })
      if (!response.ok) throw new Error((await response.json()).detail || 'Source check failed.')
      const result = await response.json()
      setRegulatorySources(result.checks)
      setMessage(result.note)
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Source check failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="page-heading">
        <div><h1>{portal === 'administrator' ? 'Administrator portal' : 'Investigator portal'}</h1><p>Evidence-linked investigation workspace and auditable source records.</p></div>
        {token ? <span className="status-pill">Local demonstration session</span> : <span className="status-pill">Sign-in required</span>}
      </div>
      {portal === 'administrator' && !isAdministrator && token && <div className="notice">This portal requires the administrator role.</div>}
      {portal === 'investigator' && !isInvestigator && token && <div className="notice">This portal requires the investigator or administrator role.</div>}
      {portal === 'citizen' && !canSubmitReport && <div className="notice">Sign in with a citizen account to submit an evidence document as a report.</div>}
      {canSubmitReport && <section className="card" style={{marginBottom:16}}>
        <div className="card-header"><h2>Submit evidence</h2><FileText size={15}/></div>
        <div className="card-body">
          <div className="search-row">
            <select className="search-input" value={batchId} onChange={event=>setBatchId(event.target.value)} aria-label="Batch">
              <option value="batch-D650842">D650842</option><option value="batch-CRX2501">CRX2501</option>
            </select>
            {isInvestigator && <select className="search-input" value={sourceType} onChange={event=>setSourceType(event.target.value)} aria-label="Evidence type">
              <option value="official_record">Official record</option><option value="laboratory_result">Laboratory result</option><option value="regulatory_notice">Regulatory notice</option><option value="other">Other source</option>
            </select>}
            <input type="file" accept=".pdf,.txt,.csv,.json,application/pdf,text/plain,text/csv,application/json" onChange={event=>event.target.files?.[0] && submitEvidence(event.target.files[0])}/>
          </div>
          <p className="notice" style={{marginTop:12}}>Supported formats: text PDF, TXT, CSV, and JSON (10 MiB maximum). Scanned-PDF OCR is not available. Uploaded documents are unverified source material.</p>
        </div>
      </section>}
      {canViewWorkspace && <section className="card">
        <div className="card-header"><div><h2>Batch investigation</h2><p>{snapshot?.batch?.batch_number || batchId} · {snapshot?.batch?.manufacturer || ''}</p></div><div style={{display:'flex',gap:8}}><button className="secondary-button" disabled={busy} onClick={loadWorkspace}>Refresh</button><button className="primary-button" disabled={busy} onClick={downloadBrief}>Generate investigation brief</button></div></div>
        <div className="card-body">
          <div className="grid-2">
            <div><h3>Evidence and source coverage</h3>{snapshot?.evidence?.length ? snapshot.evidence.map((item:any)=><div className="alert-row" key={item.id}><strong>{item.file_name}</strong><div>{item.source_type} · SHA-256 {item.sha256.slice(0,16)}…</div></div>) : <div className="notice">No documents linked yet.</div>}<div className="notice" style={{marginTop:10}}>Coverage gaps: {snapshot?.coverage?.gaps?.join(', ') || 'loading'}</div></div>
            <div><h3>Conflict candidates and reports</h3>{snapshot?.conflicts?.length ? snapshot.conflicts.map((item:any)=><div className="notice" key={item.type}>{item.type}: {item.note}</div>) : <div className="notice">No keyword conflict candidate detected. This is not a finding of consistency.</div>}<div className="alert-row">Citizen reports: {snapshot?.citizen_reports?.length ?? 0} · Regulatory records: {snapshot?.alerts?.length ?? 0}</div><div className="notice">Company name candidates are leads only; verify them against source documents.</div></div>
          </div>
          {snapshot?.evidence_graph && <div className="notice" style={{marginTop:14}}>Evidence graph: {snapshot.evidence_graph.nodes.length} nodes, {snapshot.evidence_graph.edges.length} evidence-to-batch links.</div>}
        </div>
      </section>}
      {portal === 'administrator' && isAdministrator && <section className="card" style={{marginTop:16}}>
        <div className="card-header"><div><h2>Regulatory source monitoring</h2><p>On-demand availability checks only; notices are not ingested.</p></div><button className="secondary-button" disabled={busy} onClick={refreshRegulatorySources}>Check CDSCO source</button></div>
        <div className="card-body">{regulatorySources.length ? regulatorySources.map((source:any)=><div className="alert-row" key={source.id}><strong>{source.name}</strong><div>{source.access_status} · HTTP {source.http_status || '—'} · checked {source.checked_at}</div><a href={source.url} target="_blank" rel="noreferrer">Open official source</a></div>) : <div className="notice">No source check has been run in this session.</div>}</div>
      </section>}
      {message && <div className="notice" role="status" style={{marginTop:14}}>{message}</div>}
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
