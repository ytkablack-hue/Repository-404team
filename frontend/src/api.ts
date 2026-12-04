// Integration boundary: team UI fields ↔ the single versioned Shift API.
const API = '/api'
let snapshot: any = null
let loading: Promise<ReturnType<typeof view>> | null = null

function currentShift() {
  if (!snapshot?.shift) throw new Error('Смена ещё не загружена. Нажмите «Обновить смену».')
  return snapshot.shift
}

async function request(path: string, method='GET', body?: unknown) {
  const controller = new AbortController()
  const timer = setTimeout(()=>controller.abort(),15000)
  try {
  const response = await fetch(API+path, {method, headers:{'Content-Type':'application/json'},
    signal:controller.signal,...(body === undefined ? {} : {body:JSON.stringify(body)})})
  const result = await response.json().catch(()=>{throw new Error(`API ${response.status}: ответ не JSON. Проверьте запуск backend и обновите смену.`)})
  if (!response.ok) {
    const detail = Array.isArray(result.detail)
      ? result.detail.map((x:any)=>`${x.loc.join('.')}: ${x.msg}`).join('; ') : result.detail
    throw Object.assign(new Error(detail || response.statusText), {status:response.status})
  }
  return result
  } catch(error) {
    if (controller.signal.aborted) throw new Error('Ответ не получен за 15 секунд. Обновите смену перед повтором запроса.')
    if (error instanceof TypeError) throw new Error('Не удалось связаться с API. Проверьте запуск backend и обновите смену.')
    throw error
  } finally { clearTimeout(timer) }
}

function view(s: any) {
  const rows = s.plan.trucks
  const points = s.shift.points.map((p:any)=>({id:p.id,name:p.name,material:p.material,
    fill_percent:p.fill,mass_kg:p.mass,trip_minutes:p.time}))
  const vehicles = s.shift.trucks.map((v:any)=>({id:v.id,max_mass_kg:v.mass_limit,max_minutes:v.time_limit}))
  const assignments = Object.fromEntries(rows.map((r:any)=>[r.truck_id,[...r.completed.map((v:any)=>v.point_id),...r.planned]]))
  const urgent = new Set([...s.shift.completed.filter((v:any)=>v.fill>=85).map((v:any)=>v.point_id),
    ...s.shift.points.filter((p:any)=>p.fill>=85 && rows.some((r:any)=>r.planned.includes(p.id))).map((p:any)=>p.id)])
  const state = rows.some((r:any)=>r.excess_mass||r.excess_time) ? 'LIMIT_EXCEEDED' : s.shift.completed.length ? 'IN_PROGRESS' : 'PLANNED'
  return {points,vehicles,shift:{...s.shift,state},
    history:[...s.shift.completed].reverse().map((v:any)=>({id:v.sequence,kind:'trip_completed',data:v})),
    plan:{assignments,urgent_served:[...urgent],total_mass_kg:s.plan.mass,
      vehicle_minutes:Object.fromEntries(rows.map((r:any)=>[r.truck_id,r.time])),
      vehicle_loads:Object.fromEntries(rows.map((r:any)=>[r.truck_id,r])),
      deferred:s.plan.deferred.map((p:any)=>p.point_id),
      rejection_reasons:Object.fromEntries(s.plan.deferred.map((p:any)=>[p.point_id,
        Object.entries(p.reasons).map(([id,reasons])=>`${id}: ${(reasons as string[]).join(' + ') || 'no blocking limit'}`)])),
      objective:{urgent_count:s.plan.urgent,total_mass_kg:s.plan.mass,total_minutes:s.plan.time}}}
}

async function loadSnapshot() {
  try { snapshot = await request('/shift') }
  catch (error) {
    if ((error as {status?:number}).status !== 404) throw error
    try { snapshot = await request('/shift/reset','POST',{version:0,mode:'fleet'}) }
    catch (error) {
      if ((error as {status?:number}).status !== 409) throw error
      snapshot = await request('/shift') // another first-load request initialized the same DB
    }
  }
  return view(snapshot)
}

export async function load() {
  if (!loading) loading = loadSnapshot().finally(()=>{loading=null})
  return loading
}

export async function optimize() {
  snapshot = await request('/shift','PUT',currentShift())
  return view(snapshot).plan
}

export async function savePoints(points: any[]) {
  const shift = {...currentShift(),points:points.map(p=>({id:p.id,name:p.name,material:p.material,
    fill:p.fill_percent,mass:p.mass_kg,time:p.trip_minutes}))}
  snapshot = await request('/shift','PUT',shift)
}

export async function reset(mode: 'single'|'fleet') {
  snapshot = await request('/shift/reset','POST',{version:currentShift().version,mode})
}

export async function capabilities() { return request('/health') }

export async function recovery() {
  return request('/recovery','POST',{version:currentShift().version})
}

export async function applyRecovery(option: any, version: number) {
  const shift = {...currentShift(),version,trucks:currentShift().trucks.map((t:any)=>
    t.id===option.truck_id ? {...t,[option.dimension]:option.new_limit} : t)}
  snapshot = await request('/shift','PUT',shift)
}

export async function post(path: string, data: any) {
  if (path === '/trips/complete') {
    snapshot = await request('/shift/complete','POST',{version:currentShift().version,
      point_id:data.point_id,truck_id:data.vehicle_id,actual_mass:data.actual_mass_kg,actual_time:data.actual_minutes})
  } else if (path === '/limits' || path === '/breakdown') {
    const shift = {...currentShift(),trucks:currentShift().trucks.map((t:any)=>t.id===data.vehicle_id
      ? {...t,mass_limit:data.max_mass_kg ?? t.mass_limit,time_limit:data.max_minutes ?? data.new_max_minutes} : t)}
    snapshot = await request('/shift','PUT',shift)
  } else throw new Error('Unsupported shift operation')
  return view(snapshot).plan
}

export async function analytics() {
  const rows = await request('/experiments')
  const names = [...new Set<string>(rows.map((r:any)=>r.scenario))]
  const scenarios = names.map((name,i)=>{
    const rs = rows.filter((r:any)=>r.scenario===name)
    const number = (m:any)=>({urgent:m?.[0],mass_kg:m?.[1],minutes:m?.[2]})
    return {shift:Math.floor(i/3)+1,scenario:name,oracle:number(rs[0].expected),
      algorithms:Object.fromEntries(rs.map((r:any)=>[r.mode,number(r.actual)]))}
  })
  const summary = Object.fromEntries(['A','B','C'].map(mode=>{
    const rs = rows.filter((r:any)=>r.mode===mode)
    return [mode,{optimal_scenarios:rs.filter((r:any)=>r.optimal).length,
      limit_violations:rs.reduce((s:number,r:any)=>s+r.violations,0),
      errors:rs.reduce((s:number,r:any)=>s+r.errors,0),
      reference_difference:{urgent:rs.reduce((s:number,r:any)=>s+(r.actual?.[0]??r.expected[0])-r.expected[0],0),
        mass_kg:rs.reduce((s:number,r:any)=>s+(r.actual?.[1]??r.expected[1])-r.expected[1],0),
        minutes:rs.reduce((s:number,r:any)=>s+(r.actual?.[2]??r.expected[2])-r.expected[2],0)}}]
  }))
  return {available:true,scenarios,summary}
}
