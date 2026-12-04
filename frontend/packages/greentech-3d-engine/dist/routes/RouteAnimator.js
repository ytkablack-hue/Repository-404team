import { CatmullRomCurve3, Vector3 } from 'three';
export class RouteAnimator {
    constructor(route) {
        this.route = null;
        this.curve = null;
        this.progress = 0;
        this.running = true;
        this.speedMultiplier = 1;
        this.speedFactor = 0;
        this.previousPosition = null;
        this.blendLeft = 0;
        this.blendDuration = .45;
        if (route)
            this.setRoute(route);
    }
    setRoute(route) { this.previousPosition = this.sample()?.position.clone() ?? null; this.route = route; this.curve = route && route.points.length >= 2 ? new CatmullRomCurve3(route.points.map(p => new Vector3(p.x, p.y, p.z)), route.loop ?? false, 'centripetal') : null; this.progress = route?.progress ?? 0; this.blendLeft = this.previousPosition && this.curve ? this.blendDuration : 0; }
    setRunning(running) { this.running = running; }
    setSpeedMultiplier(speed) { if (!Number.isFinite(speed) || speed < 0)
        throw new RangeError('Speed multiplier must be non-negative'); this.speedMultiplier = speed; }
    tick(deltaSeconds) { if (!this.curve || !this.route)
        return null; const dt = Math.max(0, deltaSeconds), targetSpeed = this.running ? 1 : 0, rate = targetSpeed > this.speedFactor ? 2.8 : 4.2; this.speedFactor = moveToward(this.speedFactor, targetSpeed, dt * rate); if (this.speedFactor > 0) {
        const speed = this.route.speedMps ?? 0;
        this.progress += dt * speed * this.speedMultiplier * this.speedFactor / Math.max(this.curve.getLength(), .001);
        if (this.route.loop)
            this.progress %= 1;
        else
            this.progress = Math.min(1, this.progress);
    } const target = this.curve.getPointAt(this.progress); if (this.blendLeft > 0 && this.previousPosition) {
        this.blendLeft = Math.max(0, this.blendLeft - dt);
        const eased = 1 - this.blendLeft / this.blendDuration;
        target.lerpVectors(this.previousPosition, target, eased);
        if (!this.blendLeft)
            this.previousPosition = null;
    } return { position: target, tangent: this.curve.getTangentAt(this.progress), progress: this.progress }; }
    sample() { if (!this.curve)
        return null; return { position: this.curve.getPointAt(this.progress), tangent: this.curve.getTangentAt(this.progress), progress: this.progress }; }
}
function moveToward(value, target, delta) { return value < target ? Math.min(target, value + delta) : Math.max(target, value - delta); }
//# sourceMappingURL=RouteAnimator.js.map