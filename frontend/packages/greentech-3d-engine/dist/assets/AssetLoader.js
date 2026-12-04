import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { TextureLoader, MeshStandardMaterial } from 'three';
import { clone as cloneSkeleton } from 'three/addons/utils/SkeletonUtils.js';
import { AssetRegistry } from './AssetRegistry';
export class AssetLoader {
    constructor(registry) {
        this.registry = registry;
        this.gltfLoader = new GLTFLoader();
        this.textureLoader = new TextureLoader();
        this.models = new Map();
        this.textures = new Map();
        this.materials = new Map();
    }
    async loadModel(id, onProgress) { const asset = this.registry.get(id); if (asset.kind !== 'gltf')
        throw new Error(`Asset ${id} is not a GLTF/GLB model`); let request = this.models.get(asset.url); if (!request) {
        request = this.gltfLoader.loadAsync(asset.url, (event) => onProgress?.(event.loaded, event.total));
        this.models.set(asset.url, request);
        request.catch(() => this.models.delete(asset.url));
    } try {
        return await request;
    }
    catch (error) {
        throw Object.assign(new Error(`Failed to load 3D model ${id} (${asset.url})`), { cause: error });
    } }
    async loadTexture(id, onProgress) { const asset = this.registry.get(id); if (asset.kind !== 'texture')
        throw new Error(`Asset ${id} is not a texture`); let request = this.textures.get(asset.url); if (!request) {
        request = new Promise((resolve, reject) => this.textureLoader.load(asset.url, resolve, onProgress ? e => onProgress(e.loaded, e.total) : undefined, reject));
        this.textures.set(asset.url, request);
        request.catch(() => this.textures.delete(asset.url));
    } try {
        return await request;
    }
    catch (error) {
        throw Object.assign(new Error(`Failed to load texture ${id} (${asset.url})`), { cause: error });
    } }
    async loadMaterial(id) { const asset = this.registry.get(id); if (asset.kind !== 'material')
        throw new Error(`Asset ${id} is not a material`); let request = this.materials.get(id); if (!request) {
        request = this.makeMaterial(asset);
        this.materials.set(id, request);
        request.catch(() => this.materials.delete(id));
    } return request; }
    async makeMaterial(def) { const [map, normalMap] = await Promise.all([def.mapAssetId ? this.loadTexture(def.mapAssetId) : undefined, def.normalMapAssetId ? this.loadTexture(def.normalMapAssetId) : undefined]); return new MeshStandardMaterial({ color: def.color ?? '#ffffff', roughness: def.roughness ?? .75, metalness: def.metalness ?? 0, map, normalMap }); }
    cloneScene(source) { return cloneSkeleton(source); }
    async dispose() { const geometries = new Set(), materials = new Set(), textures = new Set(); const inspect = (root) => root.traverse(obj => { const mesh = obj; if (mesh.geometry)
        geometries.add(mesh.geometry); const list = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : []; for (const mat of list) {
        materials.add(mat);
        for (const value of Object.values(mat))
            if (value?.isTexture)
                textures.add(value);
    } }); const loaded = await Promise.allSettled([...this.models.values()]); for (const result of loaded)
        if (result.status === 'fulfilled')
            for (const scene of [result.value.scene, ...result.value.scenes])
                inspect(scene); for (const result of await Promise.allSettled([...this.materials.values()]))
        if (result.status === 'fulfilled')
            materials.add(result.value); for (const result of await Promise.allSettled([...this.textures.values()]))
        if (result.status === 'fulfilled')
            textures.add(result.value); for (const material of materials)
        for (const value of Object.values(material))
            if (value?.isTexture)
                textures.add(value); for (const geometry of geometries)
        geometry.dispose(); for (const material of materials)
        material.dispose(); for (const texture of textures)
        texture.dispose(); this.models.clear(); this.materials.clear(); this.textures.clear(); }
    get cacheSize() { return this.models.size + this.textures.size + this.materials.size; }
}
//# sourceMappingURL=AssetLoader.js.map