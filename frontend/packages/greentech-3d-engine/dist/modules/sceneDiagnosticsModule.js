export function createSceneDiagnosticsModule(onSnapshot) {
    let unsubscribe;
    return { id: 'scene-diagnostics', version: '1.0.0', initialize(engine) { const report = () => { const scene = engine.getEnterprise(); if (scene)
            onSnapshot({ containers: scene.containers.length, vehicles: scene.trucks.length, routes: scene.routes.length }); }; unsubscribe = engine.on('scene-update', report); report(); }, dispose() { unsubscribe?.(); unsubscribe = undefined; } };
}
//# sourceMappingURL=sceneDiagnosticsModule.js.map