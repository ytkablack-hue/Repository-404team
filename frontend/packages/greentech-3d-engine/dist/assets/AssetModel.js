import { useEffect, useState } from 'react';
export function useAssetBundle(engine, assetId) {
    const [bundle, setBundle] = useState(null);
    useEffect(() => { let active = true; let instance = null; setBundle(null); if (!assetId || !engine.assets.has(assetId))
        return () => { active = false; }; engine.assetLoader.loadModel(assetId).then(gltf => { instance = engine.assetLoader.cloneScene(gltf.scene); instance.traverse(object => { const mesh = object; if (!mesh.isMesh || !mesh.material)
        return; mesh.material = Array.isArray(mesh.material) ? mesh.material.map((material) => material.clone()) : mesh.material.clone(); }); if (active)
        setBundle({ scene: instance, animations: gltf.animations }); }).catch(error => { engine.events.emit('asset-error', { assetId, error }); if (active)
        setBundle(null); }); return () => { active = false; instance?.traverse(object => { const mesh = object; for (const material of Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : [])
        material.dispose?.(); }); }; }, [assetId, engine]);
    return bundle;
}
export function useAssetModel(engine, assetId) { return useAssetBundle(engine, assetId)?.scene ?? null; }
//# sourceMappingURL=AssetModel.js.map