import type { AssetDefinition } from '../types/EngineTypes';
export type MaterialDefinition = {
    id: string;
    kind: 'material';
    color?: string;
    roughness?: number;
    metalness?: number;
    mapAssetId?: string;
    normalMapAssetId?: string;
    replaceable?: boolean;
};
export type RegisteredAsset = AssetDefinition | MaterialDefinition;
export declare class AssetRegistry {
    private values;
    register(asset: RegisteredAsset, replace?: boolean): void;
    get(id: string): RegisteredAsset;
    has(id: string): boolean;
    remove(id: string): boolean;
    list(): RegisteredAsset[];
    clear(): void;
}
//# sourceMappingURL=AssetRegistry.d.ts.map