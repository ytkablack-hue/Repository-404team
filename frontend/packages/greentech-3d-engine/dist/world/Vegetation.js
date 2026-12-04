import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useLayoutEffect, useMemo, useRef } from 'react';
import { Color, ConeGeometry, CylinderGeometry, MeshStandardMaterial, Object3D } from 'three';
export function Vegetation({ items = [] }) {
    const trunks = useRef(null), crowns = useRef(null);
    const trunkGeometry = useMemo(() => new CylinderGeometry(.16, .22, 1.8, 6), []);
    const crownGeometry = useMemo(() => new ConeGeometry(.9, 2.1, 7), []);
    const trunkMaterial = useMemo(() => new MeshStandardMaterial({ color: '#725e45' }), []);
    const crownMaterial = useMemo(() => new MeshStandardMaterial({ color: '#4c8057' }), []);
    useLayoutEffect(() => { const object = new Object3D(); items.forEach((item, index) => { const size = item.scale ?? 1; object.position.set(item.position.x, item.position.y + .9 * size, item.position.z); object.scale.setScalar(size); object.updateMatrix(); trunks.current?.setMatrixAt(index, object.matrix); object.position.y += 1.5 * size; object.updateMatrix(); crowns.current?.setMatrixAt(index, object.matrix); crowns.current?.setColorAt(index, new Color(index % 3 === 0 ? '#3e7451' : '#5a9061')); }); if (trunks.current)
        trunks.current.instanceMatrix.needsUpdate = true; if (crowns.current) {
        crowns.current.instanceMatrix.needsUpdate = true;
        if (crowns.current.instanceColor)
            crowns.current.instanceColor.needsUpdate = true;
    } }, [items]);
    if (!items.length)
        return null;
    return _jsxs("group", { children: [_jsx("instancedMesh", { ref: trunks, args: [trunkGeometry, trunkMaterial, items.length], castShadow: true }), _jsx("instancedMesh", { ref: crowns, args: [crownGeometry, crownMaterial, items.length], castShadow: true })] });
}
//# sourceMappingURL=Vegetation.js.map