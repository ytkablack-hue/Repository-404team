import type { AnimationClip, Object3D } from 'three';
import type { Engine } from '../core/Engine';
export type LoadedAssetModel = {
    scene: Object3D;
    animations: AnimationClip[];
};
export declare function useAssetBundle(engine: Engine, assetId?: string): LoadedAssetModel | null;
export declare function useAssetModel(engine: Engine, assetId?: string): Object3D | null;
//# sourceMappingURL=AssetModel.d.ts.map