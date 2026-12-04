import { forwardRef,useEffect,useImperativeHandle,useRef,useState,type PointerEvent as ReactPointerEvent,type ReactNode } from 'react'
import { Minus,X } from 'lucide-react'
import { windowRegistry,type WindowDefinition,type WindowId,type WindowRect } from './WindowRegistry'

type WindowState=WindowRect&{open:boolean;minimized:boolean;zIndex:number}
type States=Record<WindowId,WindowState>
const STORAGE_KEY='greentech.window-layout.v1'
export type WindowManagerHandle={open:(id:WindowId)=>void;close:(id:WindowId)=>void;minimize:(id:WindowId)=>void;restore:(id:WindowId)=>void;isOpen:(id:WindowId)=>boolean}
type WindowManagerProps={renderContent:(id:WindowId)=>ReactNode}
const createInitialState=():States=>{const viewportWidth=typeof window==='undefined'?1280:window.innerWidth,viewportHeight=typeof window==='undefined'?900:window.innerHeight,narrow=viewportWidth<=560,leftBound=narrow?54:8;let saved:Partial<Record<WindowId,WindowRect>>={};try{if(typeof localStorage!=='undefined')saved=JSON.parse(localStorage.getItem(STORAGE_KEY)||'{}')}catch{}return Object.fromEntries(windowRegistry.list().map((definition,index)=>{const prior=saved[definition.id],width=Math.min(prior?.width??definition.initial.width,Math.max(240,viewportWidth-leftBound-8)),height=Math.min(prior?.height??definition.initial.height,Math.max(220,viewportHeight-76)),x=clamp(prior?.x??definition.initial.x,leftBound,Math.max(leftBound,viewportWidth-width-8)),y=clamp(prior?.y??definition.initial.y,8,Math.max(8,viewportHeight-height-54));return[definition.id,{x,y,width,height,open:definition.initiallyOpen??false,minimized:false,zIndex:index+1}]})) as States}

export const WindowManager=forwardRef<WindowManagerHandle,WindowManagerProps>(function WindowManager({renderContent},ref){
  const[states,setStates]=useState<States>(createInitialState),nextZ=useRef(windowRegistry.list().length+1)
  useEffect(()=>{try{const layout=Object.fromEntries(Object.entries(states).map(([id,state])=>[id,{x:state.x,y:state.y,width:state.width,height:state.height}]));localStorage.setItem(STORAGE_KEY,JSON.stringify(layout))}catch{}},[states])
  useEffect(()=>{const fitToViewport=()=>setStates(current=>Object.fromEntries(windowRegistry.list().map(definition=>{const state=current[definition.id],left=window.innerWidth<=560?54:8,width=Math.max(240,Math.min(state.width,window.innerWidth-left-8)),height=Math.max(220,Math.min(state.height,window.innerHeight-76));return[definition.id,{...state,width,height,x:clamp(state.x,left,Math.max(left,window.innerWidth-width-8)),y:clamp(state.y,8,Math.max(8,window.innerHeight-height-54))}]})) as States);window.addEventListener('resize',fitToViewport);return()=>window.removeEventListener('resize',fitToViewport)},[])
  const focus=(id:WindowId)=>setStates(current=>({...current,[id]:{...current[id],zIndex:nextZ.current++}}))
  const open=(id:WindowId)=>setStates(current=>{const prior=current[id],definition=windowRegistry.get(id);return{...current,[id]:{...(prior??definition.initial),open:true,minimized:false,zIndex:nextZ.current++}}})
  const close=(id:WindowId)=>setStates(current=>({...current,[id]:{...current[id],open:false,minimized:false}}))
  const minimize=(id:WindowId)=>setStates(current=>({...current,[id]:{...current[id],minimized:true}}))
  const restore=(id:WindowId)=>setStates(current=>({...current,[id]:{...current[id],open:true,minimized:false,zIndex:nextZ.current++}}))
  useImperativeHandle(ref,()=>({open,close,minimize,restore,isOpen:id=>states[id]?.open===true&&!states[id]?.minimized}),[states])
  const move=(id:WindowId,x:number,y:number)=>setStates(current=>{const state=current[id],left=window.innerWidth<=560?54:8,maxX=Math.max(left,window.innerWidth-state.width-8),maxY=Math.max(8,window.innerHeight-state.height-54);return{...current,[id]:{...state,x:clamp(x,left,maxX),y:clamp(y,8,maxY)}}})
  const resize=(id:WindowId,rect:WindowRect,edge:string)=>setStates(current=>{const definition=windowRegistry.get(id),state=current[id],left=window.innerWidth<=560?54:8,minWidth=Math.min(definition.minWidth,Math.max(220,window.innerWidth-left-8)),minHeight=Math.min(definition.minHeight,Math.max(180,window.innerHeight-76)),maxWidth=Math.min(definition.maxWidth??window.innerWidth-left-8,window.innerWidth-left-8),maxHeight=Math.min(definition.maxHeight??window.innerHeight-70,window.innerHeight-76),width=clamp(rect.width,minWidth,Math.max(minWidth,maxWidth)),height=clamp(rect.height,minHeight,Math.max(minHeight,maxHeight)),anchoredX=edge.includes('w')?rect.x+rect.width-width:rect.x,anchoredY=edge.includes('n')?rect.y+rect.height-height:rect.y,x=clamp(anchoredX,left,Math.max(left,window.innerWidth-width-8)),y=clamp(anchoredY,8,Math.max(8,window.innerHeight-height-54));return{...current,[id]:{...state,x,y,width,height}}})
  const visible=windowRegistry.list().filter(definition=>states[definition.id]?.open&&!states[definition.id]?.minimized).sort((a,b)=>states[a.id].zIndex-states[b.id].zIndex)
  const minimized=windowRegistry.list().filter(definition=>states[definition.id]?.open&&states[definition.id]?.minimized)
  return <div className="window-layer" aria-label="Плавающие окна">
    {visible.map(definition=><FloatingWindow key={definition.id} definition={definition} state={states[definition.id]} content={renderContent(definition.id)} onFocus={()=>focus(definition.id)} onClose={()=>close(definition.id)} onMinimize={()=>minimize(definition.id)} onMove={(x,y)=>move(definition.id,x,y)} onResize={(rect,edge)=>resize(definition.id,rect,edge)}/>)}
    {minimized.length>0&&<div className="window-dock">{minimized.map(definition=><button key={definition.id} onClick={()=>restore(definition.id)}>{definition.title}</button>)}</div>}
  </div>
})

function FloatingWindow({definition,state,content,onFocus,onClose,onMinimize,onMove,onResize}:{definition:WindowDefinition;state:WindowState;content:ReactNode;onFocus:()=>void;onClose:()=>void;onMinimize:()=>void;onMove:(x:number,y:number)=>void;onResize:(rect:WindowRect,edge:string)=>void}){
  const drag=useRef<{pointerX:number;pointerY:number;left:number;top:number}|null>(null),sizing=useRef<{pointerX:number;pointerY:number;rect:WindowRect;edge:string}|null>(null)
  const beginDrag=(event:ReactPointerEvent<HTMLDivElement>)=>{if(event.button!==0)return;event.preventDefault();event.stopPropagation();onFocus();drag.current={pointerX:event.clientX,pointerY:event.clientY,left:state.x,top:state.y};event.currentTarget.setPointerCapture(event.pointerId)}
  const moveDrag=(event:ReactPointerEvent<HTMLDivElement>)=>{if(!drag.current)return;event.preventDefault();event.stopPropagation();onMove(drag.current.left+event.clientX-drag.current.pointerX,drag.current.top+event.clientY-drag.current.pointerY)}
  const endDrag=(event:ReactPointerEvent<HTMLDivElement>)=>{drag.current=null;if(event.currentTarget.hasPointerCapture(event.pointerId))event.currentTarget.releasePointerCapture(event.pointerId)}
  const beginResize=(event:ReactPointerEvent<HTMLDivElement>)=>{event.preventDefault();event.stopPropagation();onFocus();sizing.current={pointerX:event.clientX,pointerY:event.clientY,rect:{x:state.x,y:state.y,width:state.width,height:state.height},edge:event.currentTarget.dataset.edge||'se'};event.currentTarget.setPointerCapture(event.pointerId)}
  const moveResize=(event:ReactPointerEvent<HTMLDivElement>)=>{const sizingState=sizing.current;if(!sizingState)return;event.preventDefault();event.stopPropagation();const dx=event.clientX-sizingState.pointerX,dy=event.clientY-sizingState.pointerY,{x,y,width,height}=sizingState.rect,west=sizingState.edge.includes('w'),north=sizingState.edge.includes('n');onResize({x:west?x+dx:x,y:north?y+dy:y,width:width+(west?-dx:sizingState.edge.includes('e')?dx:0),height:height+(north?-dy:sizingState.edge.includes('s')?dy:0)},sizingState.edge)}
  const endResize=(event:ReactPointerEvent<HTMLDivElement>)=>{sizing.current=null;if(event.currentTarget.hasPointerCapture(event.pointerId))event.currentTarget.releasePointerCapture(event.pointerId)}
  return <section className="floating-window" style={{left:state.x,top:state.y,width:state.width,height:state.height,zIndex:state.zIndex}} onPointerDown={onFocus} aria-label={definition.title}>
    <div className="window-header" onPointerDown={beginDrag} onPointerMove={moveDrag} onPointerUp={endDrag} onPointerCancel={endDrag}><span className="window-grip"/><b>{definition.title}</b><div className="window-actions"><button onPointerDown={event=>event.stopPropagation()} onClick={event=>{event.stopPropagation();onMinimize()}} aria-label="Свернуть окно"><Minus size={14}/></button><button onPointerDown={event=>event.stopPropagation()} onClick={event=>{event.stopPropagation();onClose()}} aria-label="Закрыть окно"><X size={14}/></button></div></div>
    <div className="window-content">{content}</div>
    {['n','s','e','w','ne','nw','se','sw'].map(edge=><div key={edge} data-edge={edge} className={`window-resize-handle resize-${edge}`} onPointerDown={beginResize} onPointerMove={moveResize} onPointerUp={endResize} onPointerCancel={endResize} aria-label={`Изменить размер окна ${edge}`}/>) }
  </section>
}

function clamp(value:number,min:number,max:number){return Math.min(max,Math.max(min,value))}
