import { useEffect, useState } from 'react'
import * as api from './api'

type Operations = {busy:boolean; run:(action:()=>Promise<void>)=>Promise<void>; changed:()=>Promise<void>}

export function ModeControls({mode,busy,run,changed}:Operations & {mode:'single'|'fleet'}) {
  const [pending,setPending]=useState<'single'|'fleet'|null>(null)
  return <section className="panel mode-controls">
    <label>Режим смены <select aria-label="Режим смены" disabled={busy} value={mode}
      onChange={e=>setPending(e.target.value as 'single'|'fleet')}>
      <option value="single">Одна машина</option><option value="fleet">Две машины</option>
    </select></label>
    <button className="small-button" disabled={busy} onClick={()=>setPending(mode)}>Сбросить смену</button>
    {pending&&<div role="alertdialog" aria-label="Подтверждение сброса" className="confirmation">
      <h3>Сбросить текущую смену?</h3><p>Будут загружены исходные A–D для режима «{pending==='single'?'Одна машина':'Две машины'}». История текущей смены будет удалена.</p>
      <button disabled={busy} className="small-button" onClick={()=>setPending(null)}>Отмена сброса</button>
      <button disabled={busy} className="danger" onClick={()=>void run(async()=>{await api.reset(pending);setPending(null);await changed()})}>Подтвердить сброс</button>
    </div>}
  </section>
}

export function PointEditor({points,completed,busy,run,changed}:Operations & {points:any[];completed:Set<unknown>}) {
  const [draft,setDraft]=useState<any[]>(()=>points.map(p=>({...p,_completed:completed.has(p.id)})))
  const [limit,setLimit]=useState<number|null>(null)
  useEffect(()=>{setDraft(points.map(p=>({...p,_completed:completed.has(p.id)})))},[points])
  useEffect(()=>{void api.capabilities().then(x=>setLimit(x.max_free_points??null)).catch(()=>{})},[])
  const free=draft.filter(p=>!p._completed).length
  const field=(i:number,key:string,value:unknown)=>setDraft(xs=>xs.map((p,j)=>j===i?{...p,[key]:value}:p))
  const number=(s:string)=>s===''?'':Number(s)
  return <section className="panel edit-points">
    <h2>Исходные данные точек</h2><p>Изменения сохраняются вместе с пересчётом. Выполненные точки защищены.</p>
    <p>{limit===null?'Лимит точного расчёта будет указан API.':`Не более ${limit} необслуженных точек. Сейчас: ${free}.`} Масса — кг, время полного заезда — минуты.</p>
    {draft.map((p,i)=><fieldset key={i} className="point-editor-row" disabled={busy||p._completed}>
      <legend>{p.id||'Новая точка'} {p._completed?'· выполнено, снимок сохранён':''}</legend>
      <label>ID <input aria-label={`Точка ${i+1} ID`} value={p.id} onChange={e=>field(i,'id',e.target.value)}/></label>
      <label>Название <input aria-label={`Точка ${i+1} название`} value={p.name} onChange={e=>field(i,'name',e.target.value)}/></label>
      <label>Материал <input aria-label={`Точка ${i+1} материал`} value={p.material} onChange={e=>field(i,'material',e.target.value)}/></label>
      <label>Заполнение % <input type="number" step="any" min="0" max="100" aria-label={`Точка ${i+1} заполнение`} value={p.fill_percent} onChange={e=>field(i,'fill_percent',number(e.target.value))}/></label>
      <label>Масса кг <input type="number" step="any" min="0" aria-label={`Точка ${i+1} масса`} value={p.mass_kg} onChange={e=>field(i,'mass_kg',number(e.target.value))}/></label>
      <label>Заезд мин <input type="number" step="any" min="0" aria-label={`Точка ${i+1} время`} value={p.trip_minutes} onChange={e=>field(i,'trip_minutes',number(e.target.value))}/></label>
      <button className="danger" disabled={busy||p._completed} onClick={()=>setDraft(xs=>xs.filter((_,j)=>j!==i))}>Удалить {p.id}</button>
    </fieldset>)}
    <div className="simulation-actions">
      <button className="small-button" disabled={busy||(limit!==null&&free>=limit)} onClick={()=>{
        let i=1;while(draft.some(p=>p.id===`P${i}`))i++
        setDraft(xs=>[...xs,{id:`P${i}`,name:'Новая точка',material:'Бумага',fill_percent:0,mass_kg:1,trip_minutes:1}])
      }}>Добавить точку</button>
      <button className="primary" disabled={busy} onClick={()=>void run(async()=>{await api.savePoints(draft);await changed()})}>Сохранить точки и пересчитать</button>
      <button className="small-button" disabled={busy} onClick={()=>setDraft(points.map(p=>({...p,_completed:completed.has(p.id)})))}>Отменить правки точек</button>
    </div>
  </section>
}

export function RecoveryPanel({version,busy,run,changed}:Operations & {version:number}) {
  const [result,setResult]=useState<any>(null),[selected,setSelected]=useState<any>(null)
  useEffect(()=>{setResult(null);setSelected(null)},[version])
  return <section className="panel recovery-panel">
    <h2>Counterfactual Dispatcher</h2><p>Прогноз по последним сохранённым данным. Ни расчёт, ни выбор прогноза не меняют смену.</p>
    <button className="primary" disabled={busy} onClick={()=>void run(async()=>{setResult(await api.recovery());setSelected(null)})}>{busy?'Вычисление…':'Рассчитать восстановление'}</button>
    {result&&<>
      <p>Необслуженные срочные: {result.deferred_urgent.join(', ')||'нет'}. Сейчас срочных обслуживается: {result.current_urgent}.</p>
      <div className="simulation-grid">{(['time_limit','mass_limit'] as const).map(dimension=><div key={dimension}>
        <h3>{dimension==='time_limit'?'Время · минуты':'Грузоподъёмность · кг'}</h3>
        {result.recommendations[dimension].length===0&&<p>Одного увеличения этого типа недостаточно либо дополнительных срочных точек нет.</p>}
        {result.recommendations[dimension].map((option:any)=><article className="recovery-option" key={option.truck_id}>
          <b>{option.truck_id}: +{option.increase} {option.unit}, новый лимит {option.new_limit}</b>
          <p>Прогноз: {option.plan.urgent} срочных, {option.plan.mass} кг, {option.plan.time} мин.</p>
          {option.plan.trucks.map((row:any)=><p key={row.truck_id}>{row.truck_id}: выполнено {row.completed.map((v:any)=>v.point_id).join(', ')||'—'}; план {row.planned.join(', ')||'—'}</p>)}
          <button className="small-button" disabled={busy} onClick={()=>setSelected(option)}>Выбрать {option.truck_id} +{option.increase} {option.unit}</button>
        </article>)}
      </div>)}</div>
    </>}
    {selected&&<div className="confirmation" role="alertdialog" aria-label="Подтверждение восстановления">
      <h3>Применить прогноз?</h3><p>Изменится только {selected.truck_id}: {selected.dimension==='time_limit'?'время':'грузоподъёмность'} до {selected.new_limit} {selected.unit}. Выполненная история сохранится.</p>
      <button className="small-button" disabled={busy} onClick={()=>setSelected(null)}>Отмена применения</button>
      <button className="primary" disabled={busy} onClick={()=>void run(async()=>{await api.applyRecovery(selected,result.version);await changed()})}>Подтвердить применение</button>
    </div>}
  </section>
}
