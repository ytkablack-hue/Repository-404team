export type WindowId='overview'|'routes'|'containers'|'transport'|'events'|'tools'|'demo'
export type WindowRect={x:number;y:number;width:number;height:number}
export type WindowDefinition={id:WindowId;title:string;initial:WindowRect;minWidth:number;minHeight:number;maxWidth?:number;maxHeight?:number;initiallyOpen?:boolean}

export class WindowRegistry{
  private readonly definitions=new Map<WindowId,WindowDefinition>()
  constructor(definitions:WindowDefinition[]){for(const definition of definitions)this.register(definition)}
  register(definition:WindowDefinition):void{if(this.definitions.has(definition.id))throw new Error(`Window already registered: ${definition.id}`);this.definitions.set(definition.id,definition)}
  get(id:WindowId):WindowDefinition{const definition=this.definitions.get(id);if(!definition)throw new Error(`Unknown window: ${id}`);return definition}
  list():WindowDefinition[]{return [...this.definitions.values()]}
}

export const windowRegistry=new WindowRegistry([
  {id:'overview',title:'Обзор предприятия',initial:{x:264,y:98,width:360,height:330},minWidth:310,minHeight:240,initiallyOpen:true},
  {id:'routes',title:'Маршруты и назначения',initial:{x:288,y:115,width:560,height:440},minWidth:370,minHeight:290},
  {id:'containers',title:'Контейнеры',initial:{x:306,y:125,width:650,height:490},minWidth:420,minHeight:320},
  {id:'transport',title:'Транспорт',initial:{x:330,y:110,width:610,height:480},minWidth:400,minHeight:310},
  {id:'events',title:'События предприятия',initial:{x:350,y:132,width:500,height:430},minWidth:340,minHeight:260},
  {id:'demo',title:'Демонстрация',initial:{x:280,y:100,width:650,height:540},minWidth:430,minHeight:340},
  {id:'tools',title:'Операции и аналитика',initial:{x:370,y:142,width:570,height:470},minWidth:370,minHeight:300}
])
