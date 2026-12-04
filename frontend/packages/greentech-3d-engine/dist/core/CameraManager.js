import { Vector3 } from 'three';
export class CameraManager {
    constructor(camera, controls) {
        this.camera = camera;
        this.controls = controls;
        this.initialTarget = new Vector3();
        this.initialPosition = camera.position.clone();
        if (controls)
            this.initialTarget.copy(controls.target);
    }
    focus(position, distance = 18) { const target = new Vector3(position.x, position.y, position.z); this.camera.position.set(target.x + distance * .7, target.y + distance * .65, target.z + distance * .7); if (this.controls) {
        this.controls.target.copy(target);
        this.controls.update();
    }
    else
        this.camera.lookAt(target); }
    reset() { this.camera.position.copy(this.initialPosition); if (this.controls) {
        this.controls.target.copy(this.initialTarget);
        this.controls.update();
    }
    else
        this.camera.lookAt(0, 0, 0); }
    setPosition(position) { this.camera.position.set(position.x, position.y, position.z); this.controls?.update(); }
    get position() { return { x: this.camera.position.x, y: this.camera.position.y, z: this.camera.position.z }; }
}
//# sourceMappingURL=CameraManager.js.map