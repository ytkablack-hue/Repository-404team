import type { AssetDefinition } from '../types/EngineTypes'
export type MaterialDefinition={id:string;kind:'material';color?:string;roughness?:number;metalness?:number;mapAssetId?:string;normalMapAssetId?:string;replaceable?:boolean}
export type RegisteredAsset=AssetDefinition|MaterialDefinition
export class AssetRegistry {
  private values=new Map<string,RegisteredAsset>()
  register(asset:RegisteredAsset,replace=false):void{if(this.values.has(asset.id)&&!replace)throw new Error(`Asset already registered: ${asset.id}`);this.values.set(asset.id,asset)}
  get(id:string):RegisteredAsset{const value=this.values.get(id);if(!value)throw new Error(`Unknown asset: ${id}`);return value}
  has(id:string):boolean{return this.values.has(id)}
  remove(id:string):boolean{return this.values.delete(id)}
  list():RegisteredAsset[]{return [...this.values.values()]}
  clear():void{this.values.clear()}
}
