import { createContext,useContext,useEffect,useRef,type ReactNode } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import { MOUSE } from 'three'
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib'
import { Engine } from './Engine'
import { CameraManager } from './CameraManager'
import type { EnterpriseSceneData, ObjectSelection } from '../types/EngineTypes'
import { EnterpriseScene } from '../world/EnterpriseScene'
import { useEngineState } from '../state/useEngineState'
const Context=createContext<Engine|null>(null)
export function EngineProvider({engine,children}:{engine:Engine;children:ReactNode}){return <Context.Provider value={engine}>{children}</Context.Provider>}
export function useEngine():Engine{const engine=useContext(Context);if(!engine)throw new Error('3D engine context is missing; wrap scene in EngineProvider or EngineCanvas');return engine}
export function useOptionalEngine():Engine|null{return useContext(Context)}
export function EngineCanvas({engine,data,className,style,onObjectSelect}:{engine:Engine;data:EnterpriseSceneData;className?:string;style?:React.CSSProperties;onObjectSelect?:(object:ObjectSelection|null)=>void}){
  useEffect(()=>{const unsubscribe=engine.on('object-select',object=>onObjectSelect?.(object));return unsubscribe},[engine,onObjectSelect])
  return <div className={className} style={{width:'100%',height:'100%',minHeight:320,...style}}><Canvas shadows dpr={[1,1.5]} camera={{position:[72,64,84],fov:45,near:.1,far:1200}}><EngineProvider engine={engine}><EngineScene data={data}/><CameraControls/></EngineProvider></Canvas></div>
}
function CameraControls(){const engine=useEngine(),{camera}=useThree(),controls=useRef<OrbitControlsImpl>(null),radius=useEngineState(engine,state=>state.enterprise?.mapBounds?.radius??230);useEffect(()=>{const current=controls.current;if(!current)return;engine.attachCamera(new CameraManager(camera,current));return()=>engine.attachCamera(null)},[camera,engine]);useFrame(()=>{const current=controls.current;if(!current)return;const target=current.target,distance=Math.hypot(target.x,target.z),limit=radius*.72;if(distance>limit){const scale=limit/distance;target.x*=scale;target.z*=scale}});return <OrbitControls ref={controls} makeDefault enableDamping dampingFactor={.08} minDistance={4} maxDistance={Math.max(35,radius*.88)} maxPolarAngle={Math.PI*.48} screenSpacePanning mouseButtons={{LEFT:MOUSE.PAN,MIDDLE:MOUSE.DOLLY,RIGHT:MOUSE.ROTATE}}/>
}
function EngineScene({data}:{data:EnterpriseSceneData}){const engine=useEngine();useEffect(()=>{engine.setEnterprise(data)},[data,engine]);return <EnterpriseScene data={data}/>}
