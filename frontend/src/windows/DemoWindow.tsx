import { useState } from 'react'
import { api, getWorkspace, setWorkspace } from '../api'

export function ModelStatus({plan}:{plan:any}){
  if(!plan)return null
  if(plan.model==='unknown')return <span>Сохранённый план · пересчитайте для сведений о модели</span>
  const label=plan.model==='nn_v2'?'Нейросеть v2':plan.model==='heuristic'?'Резервная эвристика':'Точный план'
  return <span title={plan.model_reason}>{label} · {plan.calc_ms??0} мс{plan.optimal_guaranteed===false?' · Оптимальность не гарантируется':''}</span>
}

export function DemoWindow({plan,busy,setBusy,reload,setNotice}:{plan:any;busy:boolean;setBusy:(v:boolean)=>void;reload:()=>Promise<void>;setNotice:(s:string)=>void}){
  const[selected,setSelected]=useState('1'),[comparison,setComparison]=useState<any>(null),[recovery,setRecovery]=useState<any>(null),[choice,setChoice]=useState<any>(null),[risk,setRisk]=useState<any>(null)
  const[input,setInput]=useState('')
  const perform=async(action:()=>Promise<void>)=>{setBusy(true);setNotice('');try{await action()}catch(error){setNotice(String(error))}finally{setBusy(false)}}
  const load=(id:string)=>void perform(async()=>{
    await api(`/demo/load/${id}`,{method:'POST'});setWorkspace('demo');setSelected(id);setRecovery(null);setChoice(null);setRisk(null);setInput('')
    await reload();setComparison(id==='100'?null:await api('/core/compare_modes',{method:'POST',body:'{}'}));setNotice('Демонстрация загружена отдельно от рабочей смены')
  })
  const compare=()=>void perform(async()=>{setComparison(await api('/core/compare_modes',{method:'POST',body:'{}'}))})
  const demo=getWorkspace()==='demo'&&plan?.demo?.demo_id
  const next=Object.entries(plan?.assignments||{}).flatMap(([vehicle,ids])=>(ids as string[]).map(id=>({vehicle,id})))[0]
  return <div className="window-list-page">
    <p className="window-data-note">Отдельная учебная смена. Рабочие данные сохраняются. Параметры меняются в окнах «Контейнеры» и «Транспорт».</p>
    <div className="window-actions-row">{[['1','1 · Одна машина'],['2','2 · Две машины'],['3','3 · Поломка'],['4','4 · A/B/C'],['100','100 точек · нейросеть']].map(([id,title])=><button className="window-secondary" disabled={busy} key={id} onClick={()=>load(id)}>{title}</button>)}</div>
    {demo?<>
      <div className="window-section-heading"><div><small>ДЕМОНСТРАЦИЯ {plan.demo.demo_id}</small><b>{plan.demo.title}</b></div><button className="window-secondary" disabled={busy} onClick={()=>load(String(plan.demo.demo_id||selected))}>Сбросить сценарий</button></div>
      <p>Стартовые условия: {plan.demo.description}</p><p className="window-data-note">{plan.demo.spatial_note}</p>
      <details><summary>Изменить исходные данные демонстрации</summary><p className="window-data-note">Точки: fill (%), mass (кг), time (полный заезд, мин). Машины: mass_limit / time_limit. Можно добавлять и удалять необслуженные точки. completed и version сохраняйте без изменений.</p><button className="window-secondary" disabled={busy} onClick={()=>void perform(async()=>setInput(JSON.stringify((await api('/snapshot')).shift,null,2)))}>Загрузить текущие исходные данные</button>{input&&<><textarea className="window-search" aria-label="JSON исходных данных демонстрации" rows={12} style={{width:'100%',boxSizing:'border-box'}} value={input} onChange={e=>setInput(e.target.value)}/><button className="window-primary" disabled={busy} onClick={()=>void perform(async()=>{await api('/demo/input',{method:'PUT',body:JSON.stringify(JSON.parse(input))});setComparison(null);setRecovery(null);setRisk(null);setInput('');await reload()})}>Применить исходные данные и пересчитать</button></>}</details>
      <div className="plan-inline"><span>{plan.urgent_served.length} срочных</span><span>{plan.total_mass_kg} кг</span><span>{plan.objective.total_minutes} мин</span></div>
      <p className="window-data-note"><ModelStatus plan={plan}/></p>
      <div className="window-actions-row">
        {next&&<button className="window-secondary" disabled={busy} onClick={()=>void perform(async()=>{await api('/trips/complete',{method:'POST',body:JSON.stringify({point_id:next.id,vehicle_id:next.vehicle})});setComparison(null);setRecovery(null);setRisk(null);await reload()})}>Выполнить {next.id} по сохранённым данным</button>}
        <button className="window-secondary" disabled={busy||plan.demo.demo_id==='100'} onClick={compare}>Сравнить текущие A/B/C</button>
        <button className="window-primary" disabled={busy||plan.demo.demo_id==='100'} onClick={()=>void perform(async()=>{setRecovery(await api('/recovery',{method:'POST',body:JSON.stringify({version:plan.version})}));setChoice(null)})}>Как вернуть срочную точку?</button>
        <button className="window-secondary" disabled={busy} onClick={()=>void perform(async()=>setRisk(await api('/core/risk',{method:'POST',body:'{}'})))}>Оценить риск</button>
      </div>
      {comparison&&comparison.source_version===plan.version&&<section><div className="window-section-label">Сравнение на текущих исходных данных</div><div className="analytics-window-grid">{['A','B','C'].map(k=>{const r=comparison.modes[k];return <article key={k}><small>РЕЖИМ {k}</small><b>{r.urgent} срочных</b><span>{r.mass_kg} кг · {r.time_min} мин</span><span>{r.vehicles.map((v:any)=>`${v.id}: ${v.selected.join('+')||'—'}`).join('; ')}</span></article>})}</div></section>}
      {recovery&&<section><div className="window-section-label">Необслуженные срочные: {recovery.deferred_urgent.join(', ')||'нет'}</div>{[['time_limit','Время · минуты'],['mass_limit','Грузоподъёмность · кг']].map(([dimension,title])=><div key={dimension}><b>{title}</b>{recovery.recommendations[dimension].length?recovery.recommendations[dimension].map((r:any)=><div className="route-window-card" key={r.truck_id}><p>{r.truck_id}: +{r.increase} {r.unit} → {r.new_limit} {r.unit}</p><p>Прогноз: {r.plan.urgent} срочных · {r.plan.mass} кг · {r.plan.time} мин</p><p>{r.plan.trucks.map((t:any)=>`${t.truck_id}: выполнено ${t.completed.map((v:any)=>v.point_id).join('+')||'—'}; план ${t.planned.join('+')||'—'}`).join('; ')}</p><button className="window-secondary" disabled={busy} onClick={()=>setChoice(r)}>Выбрать {r.truck_id} +{r.increase} {r.unit}</button></div>):<p className="window-muted">Одного увеличения этого ограничения недостаточно или дополнительных срочных нет.</p>}</div>)}</section>}
      {choice&&recovery.version===plan.version&&<div className="alert-inline" role="alertdialog" aria-label="Подтвердить восстановление"><div><p>Изменить только {choice.truck_id}: +{choice.increase} {choice.unit}? Выполненные заезды сохраняются.</p><button className="window-primary" disabled={busy} onClick={()=>void perform(async()=>{await api('/recovery/apply',{method:'POST',body:JSON.stringify({version:recovery.version,truck_id:choice.truck_id,dimension:choice.dimension})});setChoice(null);setRecovery(null);setComparison(null);setRisk(null);await reload()})}>Подтвердить восстановление</button><button className="window-secondary" disabled={busy} onClick={()=>setChoice(null)}>Отмена восстановления</button></div></div>}
      {risk&&risk.source_version===plan.version&&<p className="window-data-note">Учебная Monte Carlo модель: вероятность уложиться {(100*risk.p_all_ok).toFixed(1)}%; 95% интервал {risk.ci95.map((v:number)=>(100*v).toFixed(1)).join('–')}%. {risk.model.scenarios} сценариев; seed {risk.model.seed}. Это вероятностный прогноз, не гарантия.</p>}
    </>:<p className="window-muted">Выберите сценарий одним нажатием. Сейчас открыта основная рабочая смена.</p>}
    <button className="window-secondary" disabled={busy} onClick={()=>void perform(async()=>{setWorkspace('main');await reload();setComparison(null);setRecovery(null);setChoice(null);setRisk(null);setNotice('Возврат к рабочей смене; её данные не менялись')})}>Вернуться к рабочей смене</button>
  </div>
}
