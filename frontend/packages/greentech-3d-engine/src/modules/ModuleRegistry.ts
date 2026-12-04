import type { EngineModule } from '../types/EngineTypes'
import type { Engine } from '../core/Engine'
export class ModuleRegistry {
  private modules=new Map<string,EngineModule>()
  async register(module:EngineModule,engine:Engine):Promise<void>{if(this.modules.has(module.id))throw new Error(`Engine module already registered: ${module.id}`);await module.initialize(engine);this.modules.set(module.id,module)}
  async unregister(id:string):Promise<boolean>{const module=this.modules.get(id);if(!module)return false;await module.dispose?.();this.modules.delete(id);return true}
  list():Array<Pick<EngineModule,'id'|'version'>>{return [...this.modules.values()].map(({id,version})=>({id,version}))}
  async dispose():Promise<void>{for(const id of [...this.modules.keys()].reverse())await this.unregister(id)}
}
