export type ModelRole='truck_default'|'container_plastic'|'container_paper'|'container_glass'|'factory_main'|'warehouse_default'|string
export class ModelRegistry {
  private roles=new Map<ModelRole,string>([
    ['truck_default','truck.medium'],['truck_compact','truck.compact'],['truck_medium','truck.medium'],['truck_large','truck.large'],
    ['container_plastic','container.plastic'],['container_paper','container.paper'],['container_glass','container.glass'],['container_metal','container.metal'],['container_mixed','container.mixed'],['container_large_industrial','container.large-industrial'],['container_mobile','container.mobile'],
    ['factory_main','building.factory'],['warehouse_default','building.warehouse']
  ])
  register(role:ModelRole,assetId:string,replace=true):void{if(!replace&&this.roles.has(role))throw new Error(`Model role already registered: ${role}`);this.roles.set(role,assetId)}
  resolve(role:ModelRole):string|undefined{return this.roles.get(role)}
  unregister(role:ModelRole):boolean{return this.roles.delete(role)}
  entries():Array<[ModelRole,string]>{return [...this.roles.entries()]}
}
