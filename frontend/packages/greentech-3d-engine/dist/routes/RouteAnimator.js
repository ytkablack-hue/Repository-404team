import { MathUtils, Vector3 } from 'three';
import { createRouteCurve } from './RouteGeometry';
/** Delta-time vehicle motion with braking, scheduled service dwell, and route hot-swapping. */
export class RouteAnimator {
    constructor(route) {
        this.route = null;
        this.curve = null;
        this.progress = 0;
        this.running = true;
        this.speedMultiplier = 1;
        this.speedMps = 0;
        this.stopIndex = 0;
        this.stopProgressValues = [];
        this.dwellLeft = 0;
        this.ended = false;
        this.waitingForApproval = false;
        this.previousPosition = null;
        this.blendLeft = 0;
        this.blendDuration = .3;
        this.lastYaw = null;
        this.steeringAngle = 0;
        if (route)
            this.setRoute(route);
    }
    setRoute(route) {
        const oldPosition = this.sample()?.position.clone() ?? null;
        if (route && this.route?.id === route.id && samePath(this.route, route)) {
            if (this.route.status === 'waiting' && route.status === 'running')
                this.waitingForApproval = false;
            if (route.status === 'completed') {
                this.progress = 1;
                this.speedMps = 0;
                this.ended = true;
            }
            this.route = route;
            return;
        }
        this.route = route;
        this.curve = route ? createRouteCurve(route.points, route.stops?.map(stop => stop.position)) : null;
        this.stopProgressValues = (route?.stops ?? []).map(stop => stop.position && this.curve ? nearestProgress(this.curve, new Vector3(stop.position.x, stop.position.y, stop.position.z)) : stop.progress);
        this.ended = false;
        this.dwellLeft = 0;
        this.waitingForApproval = false;
        this.previousPosition = oldPosition;
        this.progress = this.curve && oldPosition ? nearestProgress(this.curve, oldPosition) : (route?.progress ?? 0);
        if (route?.status === 'completed')
            this.progress = 1;
        this.blendLeft = oldPosition && this.curve ? this.blendDuration : 0;
        this.stopIndex = this.stopProgressValues.findIndex(progress => progress > this.progress + .002);
        if (this.stopIndex < 0)
            this.stopIndex = this.stopProgressValues.length;
        this.speedMps = 0;
        this.lastYaw = null;
        this.steeringAngle = 0;
    }
    setRunning(running) { this.running = running; }
    setSpeedMultiplier(speed) { if (!Number.isFinite(speed) || speed < 0)
        throw new RangeError('Speed multiplier must be non-negative'); this.speedMultiplier = speed; }
    tick(deltaSeconds, speedLimit = Infinity) {
        const route = this.route, curve = this.curve;
        if (!curve || !route)
            return null;
        const dt = Math.min(Math.max(0, deltaSeconds), .1), length = Math.max(curve.getLength(), .001), status = route.status ?? 'running';
        if (status === 'completed') {
            this.progress = 1;
            this.speedMps = 0;
            this.ended = true;
        }
        const driving = this.running && status === 'running' && !this.ended && !this.waitingForApproval;
        if (this.dwellLeft > 0) {
            this.dwellLeft = Math.max(0, this.dwellLeft - dt);
        }
        let targetSpeed = driving && this.dwellLeft <= 0 ? Math.min((route.speedMps ?? 0) * this.speedMultiplier, Math.max(0, speedLimit)) : 0;
        const stop = route.stops?.[this.stopIndex], stopProgress = stop ? this.stopProgressValues[this.stopIndex] : 1;
        if (driving && this.dwellLeft <= 0 && stop) {
            const gap = Math.max(0, (stopProgress - this.progress) * length);
            targetSpeed = Math.min(targetSpeed, Math.sqrt(2 * 4.5 * gap));
        }
        this.speedMps = moveToward(this.speedMps, targetSpeed, dt * (targetSpeed < this.speedMps ? 4.5 : 2.2));
        let stopReached;
        if (this.speedMps > 0) {
            const next = this.progress + this.speedMps * dt / length;
            if (stop && driving && next >= stopProgress) {
                this.progress = stopProgress;
                this.speedMps = 0;
                this.dwellLeft = Math.max(0, stop.dwellSeconds ?? 0);
                this.waitingForApproval = stop.requiresApproval === true;
                stopReached = stop.id;
                this.stopIndex++;
            }
            else
                this.progress = Math.min(1, next);
        }
        if (!route.loop && this.progress >= 1) {
            this.progress = 1;
            this.speedMps = 0;
            this.ended = true;
        }
        if (route.loop && this.progress >= 1)
            this.progress %= 1;
        const position = curve.getPointAt(this.progress), tangent = curve.getTangentAt(this.progress).normalize();
        if (this.blendLeft > 0 && this.previousPosition) {
            this.blendLeft = Math.max(0, this.blendLeft - dt);
            position.lerpVectors(this.previousPosition, position, 1 - this.blendLeft / this.blendDuration);
            if (this.blendLeft === 0)
                this.previousPosition = null;
        }
        const yaw = Math.atan2(tangent.x, tangent.z), yawDelta = this.lastYaw === null ? 0 : MathUtils.euclideanModulo(yaw - this.lastYaw + Math.PI, Math.PI * 2) - Math.PI;
        this.steeringAngle = clamp(Math.atan(2.8 * yawDelta / Math.max(this.speedMps * dt, .15)), -.58, .58);
        this.lastYaw = yaw;
        const signedSpeed = route.reverse ? -this.speedMps : this.speedMps;
        return { position, tangent, progress: this.progress, speedMps: signedSpeed, steeringAngle: route.reverse ? -this.steeringAngle : this.steeringAngle, completed: this.ended, stopReached };
    }
    sample() { if (!this.curve)
        return null; return { position: this.curve.getPointAt(this.progress), tangent: this.curve.getTangentAt(this.progress), progress: this.progress, speedMps: this.speedMps, steeringAngle: this.steeringAngle, completed: this.ended }; }
}
function nearestProgress(curve, point) { let progress = 0, best = Infinity; for (let index = 0; index <= 2048; index++) {
    const candidate = index / 2048, distance = curve.getPointAt(candidate).distanceToSquared(point);
    if (distance < best) {
        best = distance;
        progress = candidate;
    }
} return progress; }
function samePath(a, b) { return a.points.length === b.points.length && a.points.every((point, index) => point.x === b.points[index].x && point.y === b.points[index].y && point.z === b.points[index].z) && (a.stops?.length ?? 0) === (b.stops?.length ?? 0) && (a.stops ?? []).every((stop, index) => { const next = b.stops[index]; return stop.id === next.id && stop.position.x === next.position.x && stop.position.y === next.position.y && stop.position.z === next.position.z && stop.dwellSeconds === next.dwellSeconds && stop.requiresApproval === next.requiresApproval; }); }
function moveToward(value, target, delta) { return value < target ? Math.min(target, value + delta) : Math.max(target, value - delta); }
function clamp(value, min, max) { return Math.min(max, Math.max(min, value)); }
//# sourceMappingURL=RouteAnimator.js.map