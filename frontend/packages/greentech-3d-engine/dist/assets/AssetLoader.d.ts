import { type Material, type Texture, type Object3D } from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { AssetRegistry } from './AssetRegistry';
export type LoadProgress = (loaded: number, total: number) => void;
export declare class AssetLoader {
    private registry;
    private gltfLoader;
    private textureLoader;
    private models;
    private textures;
    private materials;
    constructor(registry: AssetRegistry);
    loadModel(id: string, onProgress?: LoadProgress): Promise<GLTF>;
    loadTexture(id: string, onProgress?: LoadProgress): Promise<Texture>;
    loadMaterial(id: string): Promise<Material>;
    private makeMaterial;
    cloneScene(source: Object3D): Object3D;
    dispose(): Promise<void>;
    get cacheSize(): number;
}
//# sourceMappingURL=AssetLoader.d.ts.map